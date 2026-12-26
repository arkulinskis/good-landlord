"""Shared server helpers: time, permissions, input cleaning, rate limits, app settings.

Every other server module imports this as `from . import common as C`.
Rules every callable follows:
  - check who is calling (C.me() / C.require_user() / C.require_admin()) before touching data
  - return JSON-friendly values only (dicts, lists, str, numbers, bools, None); dates via C.iso()
  - expected problems return C.fail("Message the user can read"); the page shows it
"""
import datetime as dt
import functools
import re
import threading

import anvil.server
import anvil.users
import anvil.tables as tables
from anvil.tables import TransactionConflict, app_tables


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(v):
    """date/datetime -> ISO string (datetimes in UTC), anything else unchanged."""
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=dt.timezone.utc)
        return v.astimezone(dt.timezone.utc).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def fail(message):
    return {"ok": False, "error": message}


def ok(**data):
    data["ok"] = True
    return data


def text(value, limit=200, multiline=False):
    """Clean user text: str, trimmed, length-capped; single-line unless multiline."""
    s = "" if value is None else str(value)
    s = s.replace("\r\n", "\n").strip()
    if not multiline:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"\n{3,}", "\n\n", s)
    return s[:limit]


def me():
    return anvil.users.get_user()


def require_user():
    u = anvil.users.get_user()
    if u is None:
        raise anvil.server.PermissionDenied("Please sign in first.")
    return u


def is_admin(user):
    return bool(user is not None and user["is_admin"])


def require_admin():
    u = require_user()
    if not is_admin(u):
        raise anvil.server.PermissionDenied("Only admins can do that.")
    return u


def name_of(user):
    if user is None:
        return "Someone"
    return user["display_name"] or (user["email"] or "Someone").split("@")[0].capitalize()


def shown_name(user, fallback="Your landlord"):
    """The name other people see (tenant's page, sealed record, accountant's page): never taken from the email address."""
    return (user["display_name"] if user is not None else None) or fallback


def row_by_id(table, row_id):
    """get_by_id that returns None for a missing or malformed id (ids come from the browser)."""
    if not isinstance(row_id, str) or not row_id:
        return None
    try:
        return table.get_by_id(row_id)
    except TransactionConflict:
        raise  # inside a transaction Anvil has to see it, so it can try the whole step again
    except Exception:
        return None


def rate_limited(key, limit, seconds):
    """True if this browser session already did `key` `limit` times in the last `seconds`."""
    stamp = now()
    store = "rate_" + key
    recent = [t for t in (anvil.server.session.get(store) or [])
              if (stamp - dt.datetime.fromisoformat(t)).total_seconds() < seconds]
    if len(recent) >= limit:
        return True
    getattr(anvil.server, "session")[store] = recent + [stamp.isoformat()]
    return False


def get_setting(key, default=None):
    row = app_tables.app_settings.get(key=key)
    return default if row is None else row["value"]


def set_setting(key, value):
    row = app_tables.app_settings.get(key=key)
    if row is None:
        app_tables.app_settings.add_row(key=key, value=value)
    else:
        row["value"] = value


def num(value, lo=None, hi=None, default=None):
    """A number from the browser (number or numeric text, commas and $ allowed), clamped; default if empty/bad."""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, str):
        value = "".join(value.replace("$", "").replace("%", "").split())  # "1 200" (space as thousands separator, also no-break spaces)
        if re.match(r"^-?[\d.]*\d,\d{1,2}$", value):
            value = value.replace(".", "").replace(",", ".")  # "163,81" and "1.234,56": the French decimal comma
        value = value.replace(",", "")
        if not value:
            return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if v != v or v in (float("inf"), float("-inf")):
        return default
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return v


def bad_num(d, fields):
    """The message for the first field that was typed but isn't a number, else "". num() turns those into its
    default (often 0), so check first: a typo must not be stored as a rent of 0."""
    for key, label in fields:
        v = d.get(key)
        if v not in (None, "") and not isinstance(v, bool) and num(v) is None:
            return "%s should be a number, for example 1200." % label
    return ""


def date(value, default=None):
    """'YYYY-MM-DD' (or a date) -> date; default if empty or malformed."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    s = text(value, 10)
    if not s:
        return default
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return default


def choice(value, options, default):
    return value if value in options else default


# ---------------------------------------------------------------- one step
_step = threading.local()


def in_one_step(fn):
    """Like tables.in_transaction, but it may be used inside another one: Anvil refuses a second open transaction, so an inner step
    simply belongs to the outer one (a conflict then repeats the whole outer step)."""
    alone = tables.in_transaction(fn)

    @functools.wraps(fn)
    def run(*args, **kw):
        if getattr(_step, "open", False):
            return fn(*args, **kw)
        _step.open = True
        try:
            return alone(*args, **kw)
        finally:
            _step.open = False
    return run
