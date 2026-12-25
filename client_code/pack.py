"""The year-end pack (Money -> Taxes): what an accountant asks a landlord for, as one .zip built in the browser.

    checks(year)      -> [{ok, t, s, go}]: what is still missing or unclear for that year (free for everyone)
    files(year)       -> [(path in the zip, text)]
    receipts(year)    -> [(receipt id, path in the zip)]
All numbers come from gl.data() and the engine's mortgage maths, the same ones the Taxes tab shows. A summary of what
was recorded, not tax advice: the texts say so.
"""
import re

from . import gl, state

BIG = 100  # an expense from this amount up is listed when it has no receipt


def _in(year):
    return [e for e in gl.data()["ledger"] if e["date"][:4] == year]


def _pname(pid):
    return (gl.prop(pid) or {}).get("name") or "No property"


def _q(v):
    """One CSV cell. Text that a spreadsheet would run as a formula gets a leading apostrophe."""
    if isinstance(v, (int, float)):
        return "%.2f" % v
    s = "" if v is None else str(v)
    if s[:1] in ("=", "+", "-", "@"):
        s = "'" + s
    return '"' + s.replace('"', '""') + '"' if any(c in s for c in '",\n') else s


def _csv(rows):
    return "\ufeff" + "\r\n".join([",".join([_q(c) for c in r]) for r in rows]) + "\r\n"  # the mark makes Excel read accents


def _slug(s, n=40):
    return re.sub(r"[^A-Za-z0-9]+", "-", s or "").strip("-")[:n] or "item"


def _months(year):
    last = 12 if year < gl.today()[:4] else int(gl.today()[5:7])
    return ["%s-%02d" % (year, m) for m in range(1, last + 1)]


def _rent_gaps(year):
    out = []
    for t in gl.data()["tenancies"]:
        first = (t.get("start_date") or "")[:7]
        since = min([e["rent_month"] for e in gl.data()["ledger"] if e.get("tenancy_id") == t["id"] and e.get("rent_month")] or [gl.today()[:7]])
        for ym in _months(year):
            if ym < max(first, since):
                continue  # before they moved in, or before this landlord started recording
            s = gl.rent_state(t, ym)
            if s["state"] in ("late", "part"):
                out.append((t, ym, s))
    return out


def checks(year):
    es = _in(year)
    costs = [e for e in es if e["kind"] == "expense"]
    bare = [e for e in costs if e["amount"] >= BIG and not e.get("receipts") and e["category"] not in ("interest_other", "personal")]
    vague = [e for e in costs if e["category"] in ("repairs", "capital") and len((e.get("memo") or "").strip()) < 8]
    big = [e for e in costs if e["category"] == "repairs" and e["amount"] >= 2500]
    gaps = _rent_gaps(year)
    buy = [p for p in gl.active_props() if not p.get("purchase_date") or not p.get("purchase_price")]
    due = [r for r in gl.regular_due() if r["date"][:4] == year]

    def line(bad, good, todo, detail, go):
        return {"ok": not bad, "t": todo if bad else good, "s": detail if bad else "", "go": go}
    return [
        line(gaps, "Every month of rent is recorded", state.plural(len(gaps), "month") + " of rent missing or part paid",
             ", ".join("%s (%s)" % (gl.first_name(t["tenant_name"]), gl.month_name(ym, True)) for t, ym, s in gaps[:4]), "#money/rent"),
        line(bare, "Every larger cost has its receipt", state.plural(len(bare), "cost") + " of " + gl.money(BIG) + " or more without a receipt",
             ", ".join(e.get("memo") or gl.category(e["category"])["label"] for e in bare[:3]), "#money/ledger"),
        line(vague, "Repairs say what was done", state.plural(len(vague), "repair") + " without a clear description", "Say what was fixed, where and why.", "#money/ledger"),
        line(big, "No repair that looks like an improvement", state.plural(len(big), "large repair") + " to look at again",
             "Improvements are claimed over years: " + ", ".join(e.get("memo") or "" for e in big[:3]), "#money/ledger"),
        line(buy, "Purchase date and price are in", "Purchase details missing", ", ".join(p["name"] for p in buy[:3]), "#home"),
        line(due, "No regular cost is waiting", state.plural(len(due), "regular cost") + " to confirm", ", ".join(r["memo"] for r in due[:3]), "#money/regular"),
    ]


def summary(year, pid=None):
    """{income: [(label, amount)], costs, interest, capital, other, total_in, total_out, net} for one property or all."""
    es = [e for e in _in(year) if not pid or e.get("property_id") == pid]
    by = {}
    for e in es:
        by[e["category"]] = by.get(e["category"], 0) + e["amount"]
    interest = gl.vm("taxInterestVM", year, pid)["rows"]
    cats = gl.data()["categories"]
    inc = [(c["label"], by[c["id"]]) for c in cats if c["kind"] == "income" and by.get(c["id"])]
    out = [(c["label"], by[c["id"]]) for c in cats if c.get("claim") == "yes" and by.get(c["id"])]
    ti = sum(x["v"] for x in interest)
    a, b = sum(v for _, v in inc), sum(v for _, v in out) + ti
    return {"income": inc, "costs": out, "interest": ti, "capital": by.get("capital", 0), "other": by.get("personal", 0), "total_in": a, "total_out": b, "net": a - b}


def _props(year):
    used = set(e.get("property_id") for e in _in(year))
    return [p for p in gl.data()["properties"] if p["id"] in used or not p.get("archived")]


def receipts(year):
    out, seen = [], {}
    for e in _in(year):
        for r in e.get("receipts") or []:
            ext = (r["name"].rsplit(".", 1)[-1] if "." in r["name"] else "jpg").lower()
            base = "receipts/%s/%s_%s_%.2f_%s" % (_slug(_pname(e.get("property_id"))), e["date"], _slug(gl.category(e["category"])["label"], 20), e["amount"], _slug(e.get("memo"), 30))
            seen[base] = seen.get(base, 0) + 1
            out.append((r["id"], base + ("_%d" % seen[base] if seen[base] > 1 else "") + "." + ext))
    return out


def files(year):
    paths = dict(receipts(year))
    props = _props(year)
    cur = (gl.data().get("prefs") or {}).get("currency") or "CAD"
    rows = [["Date", "Property", "Unit", "Tenant", "In or out", "Category", "Claimable", "Amount " + cur, "Description", "Receipts"]]
    for e in sorted(_in(year), key=lambda e: e["date"]):
        t = gl.tenancy(e.get("tenancy_id")) or {}
        c = gl.category(e["category"])
        rows.append([e["date"], _pname(e.get("property_id")), t.get("unit"), t.get("tenant_name"), "in" if e["kind"] == "income" else "out", c["label"],
                     {"yes": "yes", "capital": "over years", "no": "no"}.get(c.get("claim"), ""), e["amount"], e.get("memo"),
                     " | ".join(paths.get(r["id"], "") for r in e.get("receipts") or [])])
    sums = [(p, summary(year, p["id"])) for p in props]
    lines = [["Line"] + [p["name"] for p, _ in sums] + ["All"]]

    def row(label, pick):
        vals = [pick(s) for _, s in sums]
        if any(vals):
            lines.append([label] + [float(v) for v in vals] + [float(sum(vals))])
    for c in gl.data()["categories"]:
        if c["kind"] == "income":
            row(c["label"], lambda s: dict(s["income"]).get(c["label"], 0))
    row("Total income", lambda s: s["total_in"])
    for c in gl.data()["categories"]:
        if c.get("claim") == "yes":
            row(c["label"], lambda s: dict(s["costs"]).get(c["label"], 0))
    row("Mortgage interest (worked out from the loan)", lambda s: s["interest"])
    row("Total claimable", lambda s: s["total_out"])
    row("Net before depreciation", lambda s: s["net"])
    row("Improvements (over years, not in the totals)", lambda s: s["capital"])
    loans = [["Property", "Lender", "Interest paid", "Principal repaid"]]
    for p in props:
        for x in gl.vm("taxInterestVM", year, p["id"])["rows"]:
            loans.append([p["name"], x["lender"], float(x["v"]), float(x["principal"])])
    basis = [["Property", "Date", "What", "Amount " + cur]]
    for p in props:
        basis += [[p["name"], p.get("purchase_date"), "Purchase price", float(p.get("purchase_price") or 0)],
                  [p["name"], p.get("purchase_date"), "Closing costs", float(p.get("closing_costs") or 0)],
                  [p["name"], "", "Improvements before using Good Landlord", float(p.get("improvements") or 0)]]
        basis += [[p["name"], e["date"], "Improvement: " + (e.get("memo") or ""), e["amount"]]
                  for e in sorted(gl.data()["ledger"], key=lambda e: e["date"]) if e["category"] == "capital" and e.get("property_id") == p["id"] and e["date"][:4] <= year]
    ms = ["%s-%02d" % (year, m) for m in range(1, 13)]
    rent = [["Property", "Unit", "Tenant", "Moved in", "Rent a month"] + ms + ["Total"]]
    for t in gl.data()["tenancies"]:
        got = [sum(e["amount"] for e in gl.data()["ledger"] if e.get("tenancy_id") == t["id"] and e["category"] == "rent" and e.get("rent_month") == ym) for ym in ms]
        if any(got):
            rent.append([t["property_name"], t["unit"], t["tenant_name"], (t.get("start_date") or "")[:10], float(t["rent"])] + [float(v) for v in got] + [float(sum(got))])
    todo = [c for c in checks(year) if not c["ok"]]
    note = ["Rental year " + year, "", "Made with Good Landlord on " + gl.fmt_date(gl.today()) + ". Amounts in " + cur + ".", "",
            "summary.html            Print this first: income and costs for each property", "by-property.csv         The same as a table",
            "transactions.csv        Every line, with the names of its receipts", "rent-by-tenant.csv      Rent received, month by month",
            "mortgage-interest.csv   Interest and principal, worked out from the loan details (check against the lender's statement)",
            "purchase-and-improvements.csv   For depreciation (capital cost allowance)", "receipts/               Photos and PDFs, by property", "",
            "Still to check:"] + (["- " + c["t"] + (": " + c["s"] if c["s"] else "") for c in todo] or ["- Nothing we could see."]) + \
        ["", "This is a summary of what was recorded, not tax advice. " + gl.TAX_FORM.get((gl.data().get("prefs") or {}).get("region") or "ca", "")]
    return [("READ ME.txt", "\r\n".join(note) + "\r\n"), ("summary.html", _html(year, sums, cur, todo)), ("by-property.csv", _csv(lines)), ("transactions.csv", _csv(rows)),
            ("rent-by-tenant.csv", _csv(rent)), ("mortgage-interest.csv", _csv(loans)), ("purchase-and-improvements.csv", _csv(basis))]


def _esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _html(year, sums, cur, todo):
    def tr(label, v, cls=""):
        return '<tr class="%s"><td>%s</td><td>%s</td></tr>' % (cls, _esc(label), _esc(gl.money(v, cents=True)))
    out = []
    for p, s in sums:
        out.append("<section><h2>%s</h2><p>%s</p><table>" % (_esc(p["name"]), _esc(p.get("address"))) + "".join(tr(a, v) for a, v in s["income"]) + tr("Total income", s["total_in"], "t") +
                   "".join(tr(a, v) for a, v in s["costs"]) + (tr("Mortgage interest", s["interest"]) if s["interest"] else "") + tr("Total claimable", s["total_out"], "t") +
                   tr("Net before depreciation", s["net"], "t") + (tr("Improvements (claimed over years)", s["capital"]) if s["capital"] else "") + "</table></section>")
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Rental year %s</title><style>body{font:15px/1.5 Georgia,serif;max-width:720px;margin:40px auto;padding:0 20px;color:#2d2018}'
            'h1,h2{font-weight:600}section{break-inside:avoid;margin-top:34px}p{color:#6b5746;margin:.2em 0 1em}table{width:100%%;border-collapse:collapse}td{padding:6px 0;border-bottom:1px solid #ddd}'
            'td:last-child{text-align:right;font-variant-numeric:tabular-nums}.t td{font-weight:700;border-bottom:2px solid #2d2018}</style><h1>Rental year %s</h1><p>Amounts in %s. '
            'A summary of what was recorded, not tax advice.</p>%s%s</html>') % (year, year, cur, "".join(out), ("<section><h2>Still to check</h2><ul>" + "".join(
                "<li>%s</li>" % _esc(c["t"] + (": " + c["s"] if c["s"] else "")) for c in todo) + "</ul></section>") if todo else "")
