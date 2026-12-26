"""Book-keeping helpers around the ledger: receipts, regular costs, bank statement import, the year-end pack.

- Receipts: a photo or PDF kept on a ledger entry (media column `receipts.file`, never public: only its owner can ask).
- Regular costs: "Condo fees, $410, every month". Nothing is written by itself: the page proposes each one when it is
  due and the landlord confirms it (or skips it), because an amount that changed must not slip in unseen.
- Statement import: the browser reads and sorts the bank's file (client_code/statement.py). The file itself is never sent
  here; only the lines the landlord ticked arrive, as ordinary ledger entries, checked like typed ones.
- import_rules: what the landlord decided for a shop or payee, so next month's file sorts itself.
"""
import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Ledger, Lifetime

TABLES = ["receipts", "regular_costs", "import_rules"]
NOT_READY = "This part isn't switched on yet: the app's new database tables are missing."
MAX_FILE = 4 * 1024 * 1024
PER_ENTRY = 4
MAX_RECEIPTS = 3000      # per account: about 1 GB, far more than ten rentals need
RECEIPT_TYPES = ["image/jpeg", "image/png", "image/webp", "application/pdf"]
EVERY = [1, 2, 3, 6, 12]
IMPORT_CHUNK = 40
PACK_CHUNK = 6


def ready():
    """New tables (New Dawn, 2026-12-25): missing until the schema change is accepted in Anvil. The page then says so."""
    try:
        return all(getattr(app_tables, t) is not None for t in TABLES)
    except AttributeError:
        return False


# ------------------------------------------------------------------------------------------------ loading
def receipt_map(owner):
    """{ledger entry id: [{id, name}]} for one landlord, in one search."""
    out = {}
    if ready():
        for r in app_tables.receipts.search(tables.order_by("created"), owner=owner):
            if r["entry"] is not None:
                out.setdefault(r["entry"].get_id(), []).append({"id": r.get_id(), "name": r["name"] or "Receipt"})
    return out


def receipts_of(entry):
    if not ready():
        return []
    return [{"id": r.get_id(), "name": r["name"] or "Receipt"}
            for r in app_tables.receipts.search(tables.order_by("created"), entry=entry)]


def drop_receipts(entry):
    if ready():
        for r in app_tables.receipts.search(entry=entry):
            r.delete()


def drop_property(prop):
    if ready():
        for r in app_tables.regular_costs.search(property=prop):
            r.delete()
        for r in app_tables.import_rules.search(property=prop):
            r["property"] = None


def overview(me):
    if not ready():
        return {"ready": False, "regular": [], "rules": []}
    return {"ready": True, "regular": [regular_dict(r) for r in app_tables.regular_costs.search(tables.order_by("next_due"), owner=me)],
            "rules": [{"id": r.get_id(), "needle": r["needle"], "category": r["category"],
                       "property_id": r["property"].get_id() if r["property"] is not None else None}
                      for r in app_tables.import_rules.search(owner=me)]}


def _need_ready():
    if not ready():
        raise anvil.server.PermissionDenied(NOT_READY)


def _owned(table, row_id, me):
    r = C.row_by_id(table, row_id)
    return r if (r is not None and r["owner"] == me) else None


# ------------------------------------------------------------------------------------------------ receipts
@anvil.server.callable(require_user=True)
def add_receipt(entry_id, file):
    me = C.require_user()
    _need_ready()
    e = _owned(app_tables.ledger, entry_id, me)
    if e is None:
        return C.fail("That entry isn't yours, or it was deleted.")
    problem = check_file(file)
    if problem:
        return C.fail(problem)
    if C.rate_limited("add_receipt", 120, 3600):
        return C.fail("That's a lot of receipts in one hour. Please try again later.")
    r = attach(me, e, file)
    if isinstance(r, str):
        return C.fail(r)
    return C.ok(receipt={"id": r.get_id(), "name": r["name"]})


def check_file(file):
    """The message for a file that can't be a receipt, else ""."""
    if str(getattr(file, "content_type", "") or "").lower() not in RECEIPT_TYPES:
        return "A receipt can be a photo (JPEG, PNG, WebP) or a PDF."
    size = len(file.get_bytes())
    return "" if size and size <= MAX_FILE else "That file is too big. Up to 4 MB, please."


def attach(me, e, file):
    """The new receipt row on a checked file, or the message that says why not."""
    if not ready():
        return NOT_READY
    if len(app_tables.receipts.search(entry=e)) >= PER_ENTRY:
        return "Up to %d receipts on one entry." % PER_ENTRY
    if len(app_tables.receipts.search(owner=me)) >= MAX_RECEIPTS:
        return "Your receipt box is full (%d files)." % MAX_RECEIPTS
    return app_tables.receipts.add_row(owner=me, entry=e, file=file, name=C.text(getattr(file, "name", ""), 80) or "Receipt",
                                       size=len(file.get_bytes()), created=C.now(), is_demo=bool(e["is_demo"]))


@anvil.server.callable(require_user=True)
def get_receipt(receipt_id):
    """The file itself (only for its owner), or None when it's gone."""
    r = _owned(app_tables.receipts, receipt_id, C.require_user())
    return r["file"] if r is not None else None


@anvil.server.callable(require_user=True)
def delete_receipt(receipt_id):
    r = _owned(app_tables.receipts, receipt_id, C.require_user())
    if r is not None:
        r.delete()
    return C.ok()


# ------------------------------------------------------------------------------------------------ regular costs
def regular_dict(r):
    p = r["property"]
    return {"id": r.get_id(), "property_id": p.get_id() if p is not None else None, "category": r["category"],
            "amount": r["amount"] or 0, "memo": r["memo"] or "", "every": int(r["every"] or 1),
            "next_due": C.iso(r["next_due"])}


def add_months(day, n, anchor=None):
    """day plus n months; anchor (the usual day of the month) keeps the 31st from sliding to the 28th for good."""
    import calendar
    m = day.year * 12 + day.month - 1 + n
    y, m = m // 12, m % 12 + 1
    return day.replace(year=y, month=m, day=min(anchor or day.day, calendar.monthrange(y, m)[1]))


@anvil.server.callable(require_user=True)
def save_regular(data):
    me = C.require_user()
    _need_ready()
    if not isinstance(data, dict):
        return C.fail("Something was missing. Please try again.")
    bad = C.bad_num(data, [("amount", "The amount")])
    if bad:
        return C.fail(bad)
    cat = Ledger.BY_ID.get(data.get("category"))
    if cat is None or cat["kind"] != "expense":
        return C.fail("Choose a category.")
    prop = _owned(app_tables.properties, data.get("property_id"), me)
    if prop is None:
        return C.fail("Choose which property this is for.")
    amount = C.num(data.get("amount"), 0, 1e8, 0)
    if amount <= 0:
        return C.fail("Enter an amount above zero.")
    due = C.date(data.get("next_due"))
    if due is None:
        return C.fail("Pick the next date it's due.")
    every = C.num(data.get("every"), 1, 12, 1)
    f = {"property": prop, "category": cat["id"], "amount": round(amount, 2), "memo": C.text(data.get("memo"), 120) or cat["label"],
         "every": int(every) if every in EVERY else 1, "next_due": due, "day": due.day}
    if data.get("id"):
        r = _owned(app_tables.regular_costs, data["id"], me)
        if r is None:
            return C.fail("That regular cost isn't yours, or it was deleted.")
        r.update(**f)
    else:
        if len(app_tables.regular_costs.search(owner=me)) >= 200:
            return C.fail("That's 200 regular costs already. Remove one first.")
        r = app_tables.regular_costs.add_row(owner=me, created=C.now(), is_demo=bool(prop["is_demo"]), **f)
    return C.ok(regular=regular_dict(r))


@anvil.server.callable(require_user=True)
def delete_regular(regular_id):
    r = _owned(app_tables.regular_costs, regular_id, C.require_user())
    if r is not None:
        r.delete()
    return C.ok()


def _advance(r):
    r["next_due"] = add_months(r["next_due"], int(r["every"] or 1), int(r["day"] or r["next_due"].day))


@anvil.server.callable(require_user=True)
def settle_regular(items):
    """Confirm or skip due costs: [{id, date, amount, skip}]. `date` must be the cost's next due date, so a double click
    or a second open tab can't write the same month twice."""
    me = C.require_user()
    _need_ready()
    if not isinstance(items, list) or not items or len(items) > 100:
        return C.fail("Pick at least one cost.")
    added = 0
    today = C.now().date()
    for it in items:
        it = it if isinstance(it, dict) else {}
        r = _owned(app_tables.regular_costs, it.get("id"), me)
        day = C.date(it.get("date"))
        if r is None or day is None or r["next_due"] != day:
            continue  # already settled elsewhere: the page reloads and shows what is left
        if day > today:
            return C.fail("%s isn't due yet." % (r["memo"] or "That cost"))
        if not it.get("skip"):
            if C.bad_num(it, [("amount", "The amount")]):
                return C.fail(C.bad_num(it, [("amount", "The amount")]))
            amount = C.num(it.get("amount"), 0, 1e8, r["amount"])
            if amount <= 0:
                return C.fail("Enter an amount above zero, or skip it.")
            app_tables.ledger.add_row(owner=me, property=r["property"], kind="expense", category=r["category"],
                                      amount=round(amount, 2), date=day, memo=r["memo"], created=C.now(),
                                      is_demo=bool(r["is_demo"]))
            added += 1
        _advance(r)
    return C.ok(added=added)


# ------------------------------------------------------------------------------------------------ statement import
@anvil.server.callable(require_user=True)
def import_lines(lines, rules=None):
    """Up to IMPORT_CHUNK sorted statement lines -> ledger entries. Every line is checked before any is written.
    A rent line goes through receive_rent, so the tenant's record gets its receipt too. regular_id: this line is that
    regular cost, so it stops being proposed for this period."""
    me = C.require_user()
    _need_ready()
    if not isinstance(lines, list) or not lines or len(lines) > IMPORT_CHUNK:
        return C.fail("Send between 1 and %d lines." % IMPORT_CHUNK)
    if C.rate_limited("import_lines", 120, 3600):
        return C.fail("That's a lot of statements in one hour. Please try again later.")
    checked = []
    for i, d in enumerate(lines):
        d = d if isinstance(d, dict) else {}
        if C.date(d.get("date")) is None:
            return C.fail("Line %d has no date." % (i + 1))
        fields, err = Ledger._fields(d, me)
        if err:
            return C.fail("%s: %s" % (C.text(d.get("memo"), 40) or "Line %d" % (i + 1), err))
        reg = _owned(app_tables.regular_costs, d.get("regular_id"), me) if d.get("regular_id") else None
        checked.append((fields, reg, C.text(d.get("payer"), 60)))
    from . import Planner
    for f, reg, payer in checked:
        if f["category"] == "rent" and f["tenancy"] is not None:
            Ledger.receive_rent(me, f["tenancy"], f["rent_month"], f["amount"], f["date"], f["memo"])
            if payer:
                Planner.learn_payer(me, payer, f["tenancy"])
        else:
            app_tables.ledger.add_row(owner=me, created=C.now(), is_demo=bool(f["property"]["is_demo"]), **f)
        if reg is not None and abs((reg["next_due"] - f["date"]).days) <= 20:
            _advance(reg)
    for r in (rules if isinstance(rules, list) else [])[:IMPORT_CHUNK]:
        _save_rule(me, r if isinstance(r, dict) else {})
    return C.ok(added=len(checked))


def _save_rule(me, d):
    needle = C.text(d.get("needle"), 60).upper()
    cat = d.get("category")
    if len(needle) < 3 or (cat != "skip" and cat not in Ledger.BY_ID):
        return
    prop = _owned(app_tables.properties, d.get("property_id"), me)
    r = app_tables.import_rules.get(owner=me, needle=needle)
    if r is not None:
        r.update(category=cat, property=prop)
    elif len(app_tables.import_rules.search(owner=me)) < 500:
        app_tables.import_rules.add_row(owner=me, needle=needle, category=cat, property=prop, created=C.now())


@anvil.server.callable(require_user=True)
def forget_rules():
    me = C.require_user()
    if ready():
        for r in app_tables.import_rules.search(owner=me):
            r.delete()
    from . import Planner
    Planner.forget_payers(me)
    return C.ok()


# ------------------------------------------------------------------------------------------------ the year-end pack
@anvil.server.callable(require_user=True)
def pack_files(receipt_ids):
    """The year-end pack is part of lifetime access. The page asks with [] first (may I?), then fetches the receipts a
    few at a time; everything else in the pack comes from numbers the page already has."""
    me = C.require_user()
    if not Lifetime.unlocked(me):
        return dict(C.fail(Lifetime.LOCKED_MESSAGE), locked=True)
    ids = receipt_ids if isinstance(receipt_ids, list) else []
    if len(ids) > PACK_CHUNK:
        return C.fail("Too many receipts at once.")
    if ids:
        _need_ready()
    out = []
    for i in ids:
        r = _owned(app_tables.receipts, i, me)
        if r is not None:
            out.append({"id": r.get_id(), "file": r["file"]})
    return C.ok(files=out)


# ------------------------------------------------------------------------------------------------ the sample
def demo(owner, props, today):
    """Three regular costs in the sample: two due now, one next month."""
    if not ready():
        return
    first = today.replace(day=1)
    for key, cat, amount, every, due, memo in [
            ("willow", "wages", 70, 1, first, "Garden and lawn care"), ("maple", "utilities", 38, 1, first, "Hallway power"),
            ("maple", "wages", 45, 1, add_months(first, 1), "Hallway cleaning")]:
        app_tables.regular_costs.add_row(owner=owner, property=props[key], category=cat, amount=float(amount), memo=memo,
                                         every=every, next_due=due, day=due.day, created=C.now(), is_demo=True)
