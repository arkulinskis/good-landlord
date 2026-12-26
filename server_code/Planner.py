"""The landlord's own workings around leases, rent, repairs and dates (New Dawn round 2).

Table `workings`: one row per (owner, kind, ref), everything in its `data`. Kinds:
  increase  ref = tenancy   the yearly calculation, the notice that was given, the tenant's answer
  nudge     ref = tenancy   {month: {log: [{at, tone, how}], promise: {date, amount, note, at}}}
  job       ref = task      {items: [{id, kind, name, phone, amount, date, note, at}]}: plumber, quote, visit, note
  rule      ref = property  how a shared cost is split there        split  ref = ledger entry   the shares of one bill
  payer     ref = the words on a bank line     {tenancy_id}: whose rent that is, learned from the import
  whatif    ref = property  the assumptions of "keep, sell or refinance"
Table `key_dates`: insurance, inspections and other dates the owner adds to the lease timeline.
Only the owner ever reads any of this. What the tenant should know goes into the sealed record (a notice that was given).
Nothing is sent and nothing runs by itself: reminders show when the owner opens the app, or from their calendar file.
"""
import datetime as dt
import secrets

import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Books, Ledger, Record

TABLES = ["workings", "key_dates", "accountant_links"]
NOT_READY = "This part isn't switched on yet: the app's new database tables are missing."
KINDS = ["increase", "nudge", "job", "rule", "split", "payer", "whatif"]
DATE_KINDS = ["insurance", "inspection", "safety", "permit", "other"]
EVERY = [0, 1, 3, 6, 12, 24, 36, 60]
HOWS = {"hand": "in person, signed for", "mail": "registered mail", "bailiff": "bailiff", "email": "email, with an acknowledgment", "other": "another way"}
ANSWERS = ["accepted", "refused", "leaving", "none"]
NUDGE_HOW = ["copied", "shared", "posted"]
JOB_KINDS = ["plumber", "quote", "visit", "note"]
INPUTS = ["rent", "base", "homes_rent", "shops_rent", "other_income", "homes", "tax", "tax_was", "school", "school_was", "ins", "ins_was"]
MAX_ROWS = 4000


class Refuse(Exception):
    """An expected problem inside a change: its text goes to the page."""


def ready():
    try:
        return all(getattr(app_tables, t) is not None for t in TABLES)
    except AttributeError:
        return False


def _need_ready():
    if not ready():
        raise anvil.server.PermissionDenied(NOT_READY)


def _owned(table, row_id, me):
    r = C.row_by_id(table, row_id)
    return r if (r is not None and r["owner"] == me) else None


# ------------------------------------------------------------------------------------------------ one row per (kind, ref)
def _row(me, kind, ref):
    for r in app_tables.workings.search(owner=me, kind=kind, ref=ref):
        return r
    return None


def data_of(me, kind, ref):
    r = _row(me, kind, ref) if ready() else None
    return (r["data"] or {}) if r is not None else {}


@C.in_one_step
def change(me, kind, ref, fn, prop=None, tenancy=None, task=None, is_demo=False):
    """Read, change and save in one step, so two open tabs (or a double click) can't lose each other's change.
    fn(data) returns the new data; None deletes the row."""
    r = _row(me, kind, ref)
    new = fn(dict(r["data"] or {}) if r is not None else {})
    if new is None:
        if r is not None:
            r.delete()
        return {}
    if r is None:
        if len(app_tables.workings.search(owner=me)) >= MAX_ROWS:
            raise Refuse("Your workings are full.")
        app_tables.workings.add_row(owner=me, kind=kind, ref=ref, data=new, property=prop, tenancy=tenancy, task=task, created=C.now(),
                                    updated=C.now(), is_demo=bool(is_demo))
    else:
        r.update(data=new, updated=C.now())
    return new


def _try(*args, **kw):
    try:
        return change(*args, **kw), None
    except Refuse as e:
        return None, C.fail(str(e))


def overview(me):
    """Part of get_portfolio: every working of this landlord, by kind and ref."""
    out: dict = {"ready": ready(), "dates": [], "links": []}
    out.update((k, {}) for k in KINDS)
    if not out["ready"]:
        return out
    for r in app_tables.workings.search(owner=me):
        if r["kind"] in KINDS:
            out[r["kind"]][r["ref"]] = r["data"] or {}
    out["dates"] = [date_dict(r) for r in app_tables.key_dates.search(tables.order_by("day"), owner=me)]
    from . import Accountant
    out["links"] = Accountant.links(me)
    return out


def drop(owner, prop=None, tenancy=None, entry_id=None):
    """The thing itself was deleted: its workings go too."""
    if not ready():
        return
    if entry_id:
        r = _row(owner, "split", entry_id)
        if r is not None:
            r.delete()
    for col, row in (("property", prop), ("tenancy", tenancy)):
        if row is not None:
            for name in ("workings", "key_dates"):
                for r in getattr(app_tables, name).search(**{col: row}):
                    r.delete()


def _limit(key, n=240):
    return C.fail("That's a lot of changes in one hour. Please try again later.") if C.rate_limited(key, n, 3600) else None


# ------------------------------------------------------------------------------------------------ rent increase
def _clean_inputs(d):
    src: dict = d if isinstance(d, dict) else {}
    out: dict = {k: C.num(src.get(k), 0, 1e8, 0) or 0 for k in INPUTS}
    out["works"] = []
    for w in (src.get("works") or [])[:12] if isinstance(src.get("works"), list) else []:
        if isinstance(w, dict):
            out["works"].append({"what": C.text(w.get("what"), 80), "cost": C.num(w.get("cost"), 0, 1e8, 0), "help": C.num(w.get("help"), 0, 1e8, 0),
                                 "homes": int(C.num(w.get("homes"), 1, 500, 1)), "mine": bool(w.get("mine"))})
    for k, n in (("landlord", 80), ("landlord_address", 160), ("phone", 40), ("address", 160), ("tenants", 120), ("other", 400)):
        out[k] = C.text(src.get(k), n)
    out["trial"] = bool(src.get("trial"))
    return out


@anvil.server.callable(require_user=True)
def save_increase(tenancy_id, inputs, new_rent, start, until=None, lease="long"):
    """Keep the calculation for one tenancy (a draft: the tenant sees nothing)."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    if t is None:
        return C.fail("That tenancy isn't yours.")
    bad = _limit("save_increase")
    if bad:
        return bad
    day = C.date(start)
    if day is None:
        return C.fail("Choose the date the new rent starts.")
    vals = {"inputs": _clean_inputs(inputs), "new": round(C.num(new_rent, 0, 1e7, 0), 2), "start": day.isoformat(), "until": C.iso(C.date(until)) or "",
            "lease": C.choice(lease, ["long", "short", "open", "room"], "long"), "saved": C.iso(C.now())}

    def fn(d):
        d.update(vals)
        return d
    new, err = _try(me, "increase", t.get_id(), fn, prop=t["property"], tenancy=t, is_demo=t["is_demo"])
    return err or C.ok(increase=new)


@anvil.server.callable(require_user=True)
def log_notice(tenancy_id, given, how, new_rent, start, until=None):
    """The owner gave the notice themselves: write down when and how. It goes into the sealed record both sides read."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    if t is None:
        return C.fail("That tenancy isn't yours.")
    if t["status"] == "ended":
        return C.fail("This tenancy has ended.")
    day, begins, ends = C.date(given), C.date(start), C.date(until)
    if day is None or day > C.now().date():
        return C.fail("Enter the day your tenant received it (today or earlier).")
    if begins is None or begins <= day:
        return C.fail("The new rent has to start after the notice was received.")
    if ends is not None and ends <= begins:
        return C.fail("The new lease must end after it starts.")
    if C.bad_num({"r": new_rent}, [("r", "The new rent")]) or not C.num(new_rent, 0, 1e7, 0):
        return C.fail("Enter the new monthly rent.")
    if how not in HOWS:
        return C.fail("Say how you gave it.")
    n = {"given": day.isoformat(), "how": how, "rent": t["rent"] or 0, "new": round(C.num(new_rent, 0, 1e7, 0), 2), "start": begins.isoformat(),
         "until": C.iso(ends) or "", "logged": C.iso(C.now())}

    def fn(d):
        old = d.get("notice")
        if old and not d.get("applied") and (old["given"], old["new"], old["start"]) == (n["given"], n["new"], n["start"]):
            raise Refuse("That notice is already written down.")
        if old:
            d["past"] = (d.get("past") or [])[-9:] + [{"notice": old, "answer": d.get("answer"), "applied": d.get("applied")}]
        d.update(notice=n, start=n["start"], until=n["until"], new=n["new"])
        d.pop("answer", None)
        d.pop("applied", None)
        return d
    new, err = _try(me, "increase", t.get_id(), fn, prop=t["property"], tenancy=t, is_demo=t["is_demo"])
    if err:
        return err
    from . import Portfolio
    cur = Portfolio.prefs_of(me)["currency"]
    Record.append(t, "event", "landlord", C.shown_name(me), "Notice of a rent change received by the tenant on %s (%s): %s to %s a month from %s." % (
        n["given"], HOWS[how], Ledger.money(n["rent"], cur), Ledger.money(n["new"], cur), n["start"]), event="notice_given", is_demo=t["is_demo"])
    return C.ok(increase=new)


@anvil.server.callable(require_user=True)
def notice_answer(tenancy_id, answer, on=None):
    """What the tenant answered to the notice, as the owner notes it. Private to the owner; the tenant's own words belong in the record."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    if t is None:
        return C.fail("That tenancy isn't yours.")
    day = C.date(on, C.now().date())
    if answer not in ANSWERS + ["undo"]:
        return C.fail("Choose the answer.")

    def fn(d):
        n = d.get("notice")
        if not n or d.get("applied"):
            raise Refuse("There is no open notice for this lease.")
        if answer == "undo":
            d.pop("answer", None)
            return d
        given = C.date(n["given"])
        if day < given or day > C.now().date():
            raise Refuse("The answer can't be before the notice or in the future.")
        if answer == "none" and C.now().date() <= Books.add_months(given, 1):
            raise Refuse("Your tenant has one month to answer, until %s." % Books.add_months(given, 1).isoformat())
        d["answer"] = {"what": answer, "on": day.isoformat()}
        return d
    new, err = _try(me, "increase", t.get_id(), fn, tenancy=t)
    return err or C.ok(increase=new)


@anvil.server.callable(require_user=True)
@C.in_one_step
def apply_notice(tenancy_id):
    """The new rent starts: put it (and the new end date) on the tenancy. Not before its first day, or the rent roll would ask too much."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    if t is None:
        return C.fail("That tenancy isn't yours.")
    if t["status"] == "ended":
        return C.fail("This tenancy has ended.")
    seen = {}

    def fn(d):
        n = d.get("notice")
        if not n or d.get("applied"):
            raise Refuse("There is no open notice for this lease.")
        if (d.get("answer") or {}).get("what") not in ("accepted", "none"):
            raise Refuse("Note your tenant's answer first. If they refused, the rent changes only by agreement or by a decision of the Tribunal.")
        if C.now().date() < C.date(n["start"]):
            raise Refuse("The new rent starts on %s. Put it in place then." % n["start"])
        seen.update(n)
        d["applied"] = C.iso(C.now())
        return d
    new, err = _try(me, "increase", t.get_id(), fn, tenancy=t)
    if err:
        return err
    old = t["rent"] or 0
    t.update(rent=seen["new"], end_date=C.date(seen["until"]))
    from . import Portfolio
    cur = Portfolio.prefs_of(me)["currency"]
    Record.append(t, "event", "landlord", C.shown_name(me), "Rent changed from %s to %s a month, as in the notice received on %s." % (
        Ledger.money(old, cur), Ledger.money(seen["new"], cur), seen["given"]), event="rent_changed", is_demo=t["is_demo"])
    return C.ok(increase=new)


# ------------------------------------------------------------------------------------------------ late rent
@anvil.server.callable(require_user=True)
def log_nudge(tenancy_id, month, tone, how):
    """The owner copied, shared or posted a reminder: note it, so nobody is asked twice in two days."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    ym = Ledger.valid_month(month)
    if t is None or ym is None:
        return C.fail("That tenancy isn't yours.")
    bad = _limit("log_nudge", 120)
    if bad:
        return bad
    line = {"at": C.iso(C.now()), "tone": C.text(tone, 20), "how": C.choice(how, NUDGE_HOW, "copied")}

    def fn(d):
        m = dict(d.get(ym) or {})
        m["log"] = (m.get("log") or [])[-19:] + [line]
        d[ym] = m
        return _keep_months(d)
    new, err = _try(me, "nudge", t.get_id(), fn, prop=t["property"], tenancy=t, is_demo=t["is_demo"])
    return err or C.ok(nudge=new)


def _keep_months(d):
    return dict((k, d[k]) for k in sorted(d)[-24:])


@anvil.server.callable(require_user=True)
def save_promise(tenancy_id, month, date=None, amount=None, note=""):
    """The day the tenant said the rent (or the rest of it) will come. Until then the app doesn't suggest a reminder. date=None clears it."""
    me = C.require_user()
    _need_ready()
    t = _owned(app_tables.tenancies, tenancy_id, me)
    ym = Ledger.valid_month(month)
    if t is None or ym is None:
        return C.fail("That tenancy isn't yours.")
    day = C.date(date)
    if date and day is None:
        return C.fail("Pick the day you agreed on.")
    if day is not None and day > C.now().date() + dt.timedelta(days=120):
        return C.fail("Pick a day within the next four months.")
    if C.bad_num({"a": amount}, [("a", "The amount")]):
        return C.fail(C.bad_num({"a": amount}, [("a", "The amount")]))
    p = None if day is None else {"date": day.isoformat(), "amount": C.num(amount, 0, 1e7, 0) or 0, "note": C.text(note, 200), "at": C.iso(C.now())}

    def fn(d):
        m = dict(d.get(ym) or {})
        if p is None:
            m.pop("promise", None)
        else:
            m["promise"] = p
        d[ym] = m
        return _keep_months(d)
    new, err = _try(me, "nudge", t.get_id(), fn, prop=t["property"], tenancy=t, is_demo=t["is_demo"])
    return err or C.ok(nudge=new)


# ------------------------------------------------------------------------------------------------ one repair, from request to bill
@anvil.server.callable(require_user=True)
def get_job(task_id):
    """The owner's side of a repair: who comes, quotes, notes, the bills in the ledger. The tenant's page never gets this."""
    me = C.require_user()
    k = _owned(app_tables.tasks, task_id, me)
    if k is None:
        return C.fail("That task isn't yours.")
    people = {}
    if ready():
        for r in app_tables.workings.search(owner=me, kind="job"):
            for it in (r["data"] or {}).get("items") or []:
                if it.get("kind") == "plumber" and it.get("name"):
                    p = people.setdefault(it["name"].lower(), {"name": it["name"], "phone": "", "times": 0, "trade": ""})
                    p["times"] += 1
                    p["phone"] = it.get("phone") or p["phone"]
                    p["trade"] = (r["task"]["category"] if r["task"] is not None else "") or p["trade"]
    bills = [Ledger.entry_dict(e) for e in app_tables.ledger.search(tables.order_by("date"), task=k)]
    return C.ok(ready=ready(), items=data_of(me, "job", k.get_id()).get("items") or [], bills=bills, people=sorted(people.values(), key=lambda p: -p["times"])[:20])


@anvil.server.callable(require_user=True)
def job_add(task_id, item):
    me = C.require_user()
    _need_ready()
    k = _owned(app_tables.tasks, task_id, me)
    if k is None:
        return C.fail("That task isn't yours.")
    item = item if isinstance(item, dict) else {}
    kind = item.get("kind")
    if kind not in JOB_KINDS:
        return C.fail("Choose what to add.")
    if C.bad_num(item, [("amount", "The amount")]):
        return C.fail(C.bad_num(item, [("amount", "The amount")]))
    bad = _limit("job_add", 200)
    if bad:
        return bad
    it = {"id": secrets.token_hex(6), "kind": kind, "name": C.text(item.get("name"), 80), "phone": C.text(item.get("phone"), 40),
          "amount": round(C.num(item.get("amount"), 0, 1e8, 0) or 0, 2), "date": C.iso(C.date(item.get("date"))) or "",
          "note": C.text(item.get("note"), 600, multiline=True), "at": C.iso(C.now())}
    if kind in ("plumber", "quote") and not it["name"]:
        return C.fail("Enter a name.")
    if kind == "quote" and not it["amount"]:
        return C.fail("Enter the quoted amount.")
    if kind == "visit" and not it["date"]:
        return C.fail("Pick the day.")
    if kind == "note" and not it["note"]:
        return C.fail("Write the note first.")

    def fn(d):
        items = d.get("items") or []
        if len(items) >= 60:
            raise Refuse("That's 60 lines on one job already.")
        d["items"] = items + [it]
        return d
    new, err = _try(me, "job", k.get_id(), fn, prop=k["property"], tenancy=k["tenancy"], task=k, is_demo=k["is_demo"])
    return err or C.ok(items=new["items"])


@anvil.server.callable(require_user=True)
def job_remove(task_id, item_id):
    me = C.require_user()
    _need_ready()
    k = _owned(app_tables.tasks, task_id, me)
    if k is None:
        return C.fail("That task isn't yours.")

    def fn(d):
        d["items"] = [x for x in d.get("items") or [] if x.get("id") != item_id]
        return d
    new, err = _try(me, "job", k.get_id(), fn, prop=k["property"], tenancy=k["tenancy"], task=k, is_demo=k["is_demo"])
    return err or C.ok(items=new["items"])


@anvil.server.callable(require_user=True)
def job_bill(task_id, amount, date=None, who="", category="repairs", file=None):
    """The bill for a repair: a line in the expense list, tied to the job, with its picture. Several bills for one job are fine."""
    me = C.require_user()
    k = _owned(app_tables.tasks, task_id, me)
    if k is None:
        return C.fail("That task isn't yours.")
    if C.bad_num({"a": amount}, [("a", "The amount")]):
        return C.fail(C.bad_num({"a": amount}, [("a", "The amount")]))
    value = round(C.num(amount, 0, 1e8, 0) or 0, 2)
    if value <= 0:
        return C.fail("Enter the amount on the bill.")
    if file is not None:
        problem = Books.check_file(file)
        if problem:
            return C.fail(problem)
    bad = _limit("job_bill", 60)
    if bad:
        return bad
    who = C.text(who, 60)
    e = app_tables.ledger.add_row(owner=me, property=k["property"], tenancy=k["tenancy"], task=k, kind="expense", category=C.choice(category, ["repairs", "capital"], "repairs"),
                                  amount=value, date=C.date(date, C.now().date()), memo=("#%d %s%s" % (k["number"], k["title"], ", " + who if who else ""))[:200],
                                  created=C.now(), is_demo=bool(k["is_demo"]))
    Ledger.sync_cost(k)
    problem = Books.attach(me, e, file) if file is not None else None
    return C.ok(entry=Ledger.entry_dict(e), cost=k["cost"], problem=problem if isinstance(problem, str) else "")


# ------------------------------------------------------------------------------------------------ shared costs
MODES = ["equal", "rent", "size", "own"]


def _clean_parts(parts):
    out = []
    for p in (parts if isinstance(parts, list) else [])[:40]:
        if isinstance(p, dict) and C.text(p.get("label"), 60):
            out.append({"label": C.text(p.get("label"), 60), "weight": C.num(p.get("weight"), 0, 1e9, 0) or 0, "amount": round(C.num(p.get("amount"), 0, 1e9, 0) or 0, 2)})
    return out


@anvil.server.callable(require_user=True)
def save_split(entry_id, mode, parts, keep_rule=True):
    """The shares of one bill, as shown to the owner. They must add up to the bill to the cent, whatever the page sent."""
    me = C.require_user()
    _need_ready()
    e = _owned(app_tables.ledger, entry_id, me)
    if e is None:
        return C.fail("That entry isn't yours, or it was deleted.")
    rows = _clean_parts(parts)
    if len(rows) < 2 or mode not in MODES:
        return C.fail("Split it between at least two.")
    if sum(int(round(r["amount"] * 100)) for r in rows) != int(round((e["amount"] or 0) * 100)):
        return C.fail("The shares don't add up to the bill. Reload the page and try again.")
    data = {"mode": mode, "parts": rows, "amount": e["amount"], "at": C.iso(C.now())}
    new, err = _try(me, "split", e.get_id(), lambda d: data, prop=e["property"], is_demo=e["is_demo"])
    if err:
        return err
    if keep_rule:
        rule = {"mode": mode, "parts": [{"label": r["label"], "weight": r["weight"]} for r in rows]}
        change(me, "rule", e["property"].get_id(), lambda d: rule, prop=e["property"], is_demo=e["is_demo"])
    return C.ok(split=new)


@anvil.server.callable(require_user=True)
def drop_split(entry_id):
    me = C.require_user()
    _need_ready()
    e = _owned(app_tables.ledger, entry_id, me)
    if e is not None:
        change(me, "split", e.get_id(), lambda d: None)
    return C.ok()


# ------------------------------------------------------------------------------------------------ keep, sell or refinance
@anvil.server.callable(require_user=True)
def save_whatif(property_id, values):
    me = C.require_user()
    _need_ready()
    p = _owned(app_tables.properties, property_id, me)
    if p is None:
        return C.fail("That property isn't yours, or it was deleted.")
    values = values if isinstance(values, dict) else {}
    limits = {"years": (1, 30), "growth": (-10, 15), "rent_growth": (-5, 15), "loan_pct": (0, 95), "new_rate": (0, 25), "new_years": (5, 40), "costs": (0, 1e6),
              "invest": (-10, 20), "penalty": (0, 1e7)}
    clean = dict((k, C.num(values.get(k), lo, hi, None)) for k, (lo, hi) in limits.items())
    new, err = _try(me, "whatif", p.get_id(), lambda d: dict((k, v) for k, v in clean.items() if v is not None), prop=p, is_demo=p["is_demo"])
    return err or C.ok(whatif=new)


# ------------------------------------------------------------------------------------------------ dates
def date_dict(r):
    p, t = r["property"], r["tenancy"]
    return {"id": r.get_id(), "property_id": p.get_id() if p is not None else None, "tenancy_id": t.get_id() if t is not None else None, "kind": r["kind"] or "other",
            "title": r["title"] or "", "day": C.iso(r["day"]), "every": int(r["every"] or 0), "note": r["note"] or ""}


@anvil.server.callable(require_user=True)
def save_date(data):
    me = C.require_user()
    _need_ready()
    data = data if isinstance(data, dict) else {}
    title, day = C.text(data.get("title"), 80), C.date(data.get("day"))
    prop = _owned(app_tables.properties, data.get("property_id"), me)
    if prop is None:
        return C.fail("Choose which property this is for.")
    if len(title) < 2:
        return C.fail("Say what the date is for.")
    if day is None:
        return C.fail("Pick the date.")
    every = C.num(data.get("every"), 0, 60, 0)
    f = {"kind": C.choice(data.get("kind"), DATE_KINDS, "other"), "title": title, "day": day, "every": int(every) if every in EVERY else 0,
         "note": C.text(data.get("note"), 200)}
    if data.get("id"):
        r = _owned(app_tables.key_dates, data["id"], me)
        if r is None:
            return C.fail("That date isn't yours, or it was removed.")
        r.update(property=prop, **f)
    else:
        if len(app_tables.key_dates.search(owner=me)) >= 400:
            return C.fail("That's 400 dates already. Remove one first.")
        r = app_tables.key_dates.add_row(owner=me, property=prop, tenancy=None, created=C.now(), is_demo=bool(prop["is_demo"]), **f)
    return C.ok(date=date_dict(r))


@anvil.server.callable(require_user=True)
@C.in_one_step
def settle_date(date_id, day, remove=False):
    """Done: the next one is `every` months later, or the date goes away. `day` is what the page showed, so a double click can't skip a year."""
    me = C.require_user()
    _need_ready()
    r = _owned(app_tables.key_dates, date_id, me)
    if r is None or (not remove and C.iso(r["day"]) != C.text(day, 10)):
        return C.ok()
    if remove or not r["every"]:
        r.delete()
    else:
        nxt = Books.add_months(r["day"], int(r["every"]))
        while nxt <= C.now().date():
            nxt = Books.add_months(nxt, int(r["every"]))
        r["day"] = nxt
    return C.ok()


# ------------------------------------------------------------------------------------------------ whose rent is this bank line?
def learn_payer(me, needle, tenancy):
    """From the statement import: this payer's name on a bank line is this tenant."""
    needle = C.text(needle, 60).upper()
    if ready() and len(needle) >= 4 and tenancy is not None:
        change(me, "payer", needle, lambda d: {"tenancy_id": tenancy.get_id()}, prop=tenancy["property"], tenancy=tenancy, is_demo=tenancy["is_demo"])


def forget_payers(me):
    if ready():
        for r in app_tables.workings.search(owner=me, kind="payer"):
            r.delete()


# ------------------------------------------------------------------------------------------------ the sample
def demo(owner, props, tens, today):
    """Dates, a plumber and a split bill in the sample, so none of it starts empty."""
    if not ready():
        return
    now = C.now()
    for key, kind, title, days, every in [("maple", "insurance", "Landlord insurance renews", 52, 12), ("harbour", "insurance", "Condo unit insurance renews", 131, 12),
                                          ("maple", "safety", "Test smoke and CO alarms", 18, 6), ("willow", "inspection", "Chimney sweep and check", 88, 12),
                                          ("willow", "inspection", "Yearly walk-through", 210, 12)]:
        app_tables.key_dates.add_row(owner=owner, property=props[key], kind=kind, title=title, day=today + dt.timedelta(days=days), every=every, note="", created=now, is_demo=True)
    rule = {"mode": "own", "parts": [{"label": "Upstairs", "weight": 60}, {"label": "Garden level", "weight": 40}]}
    app_tables.workings.add_row(owner=owner, kind="rule", ref=props["maple"].get_id(), data=rule, property=props["maple"], created=now, updated=now, is_demo=True)
    for k in app_tables.tasks.search(owner=owner, is_demo=True):
        if k["title"] == "Kitchen tap drips":
            at = C.iso(k["requested_at"])
            items = [{"id": "demo1", "kind": "plumber", "name": "Flow Bros Plumbing", "phone": "555 0142", "amount": 0, "date": "", "note": "Came through a neighbour.", "at": at},
                     {"id": "demo2", "kind": "quote", "name": "Flow Bros Plumbing", "phone": "", "amount": 150.0, "date": "", "note": "New cartridge, one hour.", "at": at}]
            app_tables.workings.add_row(owner=owner, kind="job", ref=k.get_id(), data={"items": items}, property=k["property"], tenancy=k["tenancy"], task=k, created=now,
                                        updated=now, is_demo=True)
