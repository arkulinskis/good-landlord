"""A read-only page for the owner's accountant: one year, by private link (#books/<token>), no account needed.

The link shows amounts, categories, receipts, the loan terms (for the interest) and what the property cost. It never shows
messages, repair requests, contact details, tenant links or another year's entries, and tenants' names are shortened on the
server ("Lucie T."), also inside descriptions copied from a bank line. The owner can end a link at any moment; it also
ends by itself after a year. Making links is part of lifetime access, like the accountant pack.
"""
import datetime as dt
import re
import secrets

import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Books, Ledger, Lifetime

BAD_LINK = "This link doesn't work any more. Ask the owner for a new one."
LIVES = dt.timedelta(days=366)
MAX_LINKS = 20
DEMO_TOKEN = "demo-books"


def _ready():
    from . import Planner
    return Planner.ready()


def alive(r):
    return r["ended_at"] is None and C.now() - r["created"] < LIVES


def link_dict(r):
    return {"id": r.get_id(), "year": r["year"], "who": r["who"] or "", "token": r["token"] if alive(r) else "", "created": C.iso(r["created"]), "ended": not alive(r),
            "last_opened": C.iso(r["last_opened"]), "opens": int(r["opens"] or 0)}


def links(me):
    return [link_dict(r) for r in app_tables.accountant_links.search(tables.order_by("created", ascending=False), owner=me)][:40]


@anvil.server.callable(require_user=True)
@C.in_one_step
def make_accountant_link(year, who=""):
    me = C.require_user()
    if not _ready():
        return C.fail(Books.NOT_READY)
    if not Lifetime.unlocked(me):
        return dict(C.fail(Lifetime.LOCKED_MESSAGE), locked=True)
    y = C.text(year, 4)
    if not re.match(r"^20\d\d$", y) or int(y) > C.now().year:
        return C.fail("Choose the year.")
    if len([r for r in app_tables.accountant_links.search(owner=me) if alive(r)]) >= MAX_LINKS:
        return C.fail("You have %d open links. End one first." % MAX_LINKS)
    if C.rate_limited("accountant_link", 20, 3600):
        return C.fail("That's a lot of links in one hour. Please try again later.")
    r = app_tables.accountant_links.add_row(owner=me, year=y, who=C.text(who, 60), token=secrets.token_urlsafe(24), created=C.now(), opens=0, is_demo=False)
    return C.ok(link=link_dict(r))


@anvil.server.callable(require_user=True)
def end_accountant_link(link_id):
    r = C.row_by_id(app_tables.accountant_links, link_id) if _ready() else None
    me = C.require_user()
    if r is not None and r["owner"] == me and r["ended_at"] is None:
        r["ended_at"] = C.now()
    return C.ok()


# ------------------------------------------------------------------------------------------------ the public side
def _link(token):
    token = C.text(token, 80)
    if len(token) < 8 or not _ready():
        return None
    for r in app_tables.accountant_links.search(token=token):
        return r if alive(r) else None
    return None


def short_name(name):
    """'Lucie Tremblay' -> 'Lucie T.', 'Jonah & Priya Patel' -> 'Jonah & Priya P.'"""
    words = (name or "").split()
    if len(words) < 2:
        return words[0] if words else "Tenant"
    return " ".join(words[:-1] + [words[-1][:1].upper() + "."])


def _masker(tens):
    """Replaces every tenant's family name (and email) in a text by its first letter."""
    pats = []
    for t in tens:
        words = (t["tenant_name"] or "").split()
        for w in words[1:]:
            if len(w) >= 2 and w[:1].isalpha() and w.lower() not in ("and", "the"):
                pats.append((re.compile(r"(?<!\w)" + re.escape(w) + r"(?!\w)", re.I), w[:1].upper() + "."))
        if t["tenant_email"]:
            pats.append((re.compile(re.escape(t["tenant_email"]), re.I), "(email)"))

    def fn(text):
        for p, to in pats:
            text = p.sub(to, text)
        text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "(email)", text)
        return re.sub(r"\+?\d?[\s.(-]*\d{3}[\s.)-]+\d{3}[\s.-]+\d{4}\b", "(phone)", text)
    return fn


@anvil.server.callable
def accountant_view(token):
    """Everything the page shows, shaped like the owner's own portfolio but cut down, so the same sums run on it."""
    from . import DemoData
    DemoData.ensure_loaded()
    r = _link(token)
    if r is None:
        return C.fail(BAD_LINK)
    if C.rate_limited("accountant_view", 120, 3600):
        return C.fail("Please try again a little later.")
    from . import Portfolio
    owner, year = r["owner"], r["year"]
    r.update(last_opened=C.now(), opens=int(r["opens"] or 0) + 1)
    tens = list(app_tables.tenancies.search(owner=owner))
    mask = _masker(tens)
    receipts = Books.receipt_map(owner)
    ledger, used = [], set()
    for e in app_tables.ledger.search(tables.order_by("date", ascending=False), owner=owner):
        y = C.iso(e["date"])[:4]
        if y != year and not (e["category"] == "capital" and y < year):
            continue
        d = Ledger.entry_dict(e, receipts)
        rent = d["category"] == "rent" and d["rent_month"]
        d.update(memo="Rent %s" % Ledger.month_label(d["rent_month"]) if rent else mask(d["memo"]), task_id=None,
                 receipts=[{"id": x["id"], "name": "Receipt %d%s" % (i + 1, _ext(x["name"]))} for i, x in enumerate(d["receipts"])] if y == year else [])
        ledger.append(d)
        used.add(d["property_id"])
    props = []
    for p in app_tables.properties.search(tables.order_by("created"), owner=owner):
        if p.get_id() in used or not p["archived"]:
            d = Portfolio.property_dict(p)
            props.append({k: d[k] for k in ("id", "name", "address", "kind", "units", "purchase_price", "purchase_date", "closing_costs", "improvements", "door", "archived")})
    ids = set(p["id"] for p in props)
    prefs = Portfolio.prefs_of(owner)
    return C.ok(year=year, who=r["who"] or "", owner=C.shown_name(owner), demo=bool(r["is_demo"]), portfolio={
        "prefs": prefs, "categories": Ledger.CATEGORIES, "properties": props,
        "mortgages": [m for m in (Portfolio.mortgage_dict(x) for x in app_tables.mortgages.search(owner=owner)) if m["property_id"] in ids],
        "tenancies": [{"id": t.get_id(), "property_id": t["property"].get_id(), "property_name": t["property"]["name"], "unit": t["unit"] or "",
                       "tenant_name": short_name(t["tenant_name"]), "rent": t["rent"] or 0, "due_day": int(t["due_day"] or 1), "status": t["status"],
                       "start_date": C.iso(t["start_date"]), "end_date": C.iso(t["end_date"])} for t in tens if t["property"].get_id() in ids],
        "ledger": ledger, "tasks": [], "stats": {}, "books": {"ready": True, "regular": [], "rules": []}, "today": C.iso(C.now().date())})


def _ext(name):
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in (name or "") else ""
    return ext if ext in (".jpg", ".jpeg", ".png", ".webp", ".pdf") else ""


@anvil.server.callable
def accountant_receipt(token, receipt_id):
    """One receipt, only when it belongs to this link's owner and year. The file name could carry a name, so it is replaced."""
    import anvil
    r = _link(token)
    x = C.row_by_id(app_tables.receipts, receipt_id) if r is not None else None
    if x is None or x["owner"] != r["owner"] or x["entry"] is None or C.iso(x["entry"]["date"])[:4] != r["year"]:
        return None
    if C.rate_limited("accountant_receipt", 400, 3600):
        return None
    f = x["file"]
    return anvil.BlobMedia(f.content_type, f.get_bytes(), name="receipt" + _ext(x["name"] or ""))


def demo(owner):
    if _ready() and not len(app_tables.accountant_links.search(token=DEMO_TOKEN)):
        year = C.now().year
        app_tables.accountant_links.add_row(owner=owner, year=str(year if C.now().month > 2 else year - 1), who="Example accountant", token=DEMO_TOKEN, created=C.now(), opens=0,
                                            is_demo=True)
