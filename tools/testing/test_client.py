"""Quick tests of the client's pure Python (no Anvil, no browser): the Quebec rent sum, notice times, bill splitting, reminders, receipts,
bank deposits, keep/sell/refinance. Run: python -I tools/testing/test_client.py (tools/check.py runs it too)."""
import datetime as dt
import importlib
import sys
import types
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
pkg = types.ModuleType("cc")
pkg.__path__ = [str(ROOT / "client_code")]
sys.modules["cc"] = pkg
tal, splitter, nudge, receipt_read, statement, whatif = [importlib.import_module("cc." + n) for n in ("tal", "splitter", "nudge", "receipt_read", "statement", "whatif")]
bad = []


def eq(what, got, want):
    if got != want:
        bad.append("%s: got %r, wanted %r" % (what, got, want))


D = dt.date
# ---- the Tribunal's own tool gave these totals for the same invented numbers (compared line by line on 2026-12-26)
A = {"rent": 1200, "base": 3.1, "homes": 4, "homes_rent": 4695, "other_income": 600, "tax": 6830, "tax_was": 6245, "school": 512, "school_was": 498, "ins": 4120, "ins_was": 3485,
     "works": [{"cost": 14500, "help": 1500, "homes": 4, "mine": True}]}
B = {"rent": 985, "base": 3.1, "homes": 3, "homes_rent": 3310, "tax": 4210, "tax_was": 4350, "school": 401, "school_was": 372, "ins": 2310, "ins_was": 2290,
     "works": [{"cost": 6200, "help": 0, "homes": 1, "mine": True}]}
r = tal.calc(A)
eq("TAL example A", (r["total"], r["new"], round(r["pct"], 2)), (70.49, 1270, 5.83))
r = tal.calc(B)
eq("TAL example B", (r["total"], r["new"], round(r["pct"], 2)), (53.33, 1038, 5.38))
eq("one bill missing is a problem", tal.calc({"rent": 1000, "base": 3.1, "tax": 100})["problems"], ["tax"])
eq("no rent, no result", tal.calc({"rent": 0, "base": 3})["new"], 0.0)
eq("another home's work doesn't count", tal.calc({"rent": 1000, "base": 3.1, "homes": 3, "homes_rent": 3000, "works": [{"cost": 9000, "homes": 1, "mine": False}]})["total"], 31.0)
# ---- percentages and times
eq("2026 figure", tal.rate(D(2026, 7, 1)), {"base": 3.1, "known": True, "year": 2026})
eq("last day of the 2026 figure", tal.rate(D(2027, 4, 1))["base"], 3.1)
eq("2027 not published", tal.rate(D(2027, 7, 1)), {"base": None, "known": False, "year": 2027})
eq("12 months, 1 July", tal.window("long", D(2027, 7, 1)), (D(2027, 1, 1), D(2027, 3, 31)))
eq("short lease", tal.window("short", D(2027, 7, 1)), (D(2027, 5, 1), D(2027, 5, 31)))
eq("a room", tal.window("room", D(2027, 7, 1)), (D(2027, 6, 11), D(2027, 6, 20)))
eq("early / open / late", [tal.window_state("long", D(2027, 7, 1), d)["state"] for d in (D(2026, 12, 31), D(2027, 1, 1), D(2027, 3, 31), D(2027, 4, 1))], ["early", "open", "open", "late"])
eq("a year is long, six months are short, none is open", [tal.lease_kind(D(2026, 7, 1), e) for e in (D(2027, 6, 30), D(2026, 12, 31), None)], ["long", "short", "open"])
eq("one month to answer from 31 January", tal.reply_by(D(2027, 1, 31)), D(2027, 2, 28))
n = {"tenants": "A", "address": "B", "landlord": "C", "landlord_address": "D", "phone": "", "rent": 1200, "new": 1270, "start": D(2026, 7, 1), "until": D(2027, 6, 30), "other": ""}
fr, en = tal.notice_text(tal.notice(n, "fr")), tal.notice_text(tal.notice(n, "en"))
for bit in ("1\u00a0200,00\u00a0$", "1\u00a0270,00\u00a0$", "1er\u00a0juillet\u00a02026", "30\u00a0juin\u00a02027", "trois r\u00e9ponses", "cinq ans ou moins", "dans le mois"):
    eq("French notice has " + bit, bit in fr, True)
eq("English copy", "$1,270.00" in en and "1 July 2026" in en, True)
eq("same number of parts in both languages", len(tal.notice(n, "fr")), len(tal.notice(n, "en")))
# ---- splitting a bill
for amount, ws in ((100, [1, 1, 1]), (0.01, [1, 1]), (1240.17, [1425, 1250, 1180]), (99.99, [62.5, 0, 37.5]), (333.33, [3, 3, 1, 9])):
    eq("shares of %s add up" % amount, sum(splitter.shares(amount, ws)), int(round(amount * 100)))
eq("nobody pays for a zero share", splitter.shares(99.99, [62.5, 0, 37.5])[1], 0)
eq("no weights, no shares", splitter.shares(50, [0, 0]), [0, 0])
eq("the working shows the extra cent", splitter.maths(100, [1, 1, 1], lambda v: "%.2f" % v)[0], "100.00 \u00d7 1 / 3 = 33.33 + 1\u00a2 of rounding")


# ---- reminders
def between(a, b):
    return (D.fromisoformat(b) - D.fromisoformat(a)).days


late = {"state": "late", "left": 900, "got": 0, "due": 900, "days": 4}
eq("late: offer one", nudge.state_of(late, {}, "2026-12-05", between)["show"], True)
eq("one day late: wait", nudge.state_of(dict(late, days=1), {}, "2026-12-02", between)["show"], False)
eq("an agreed day is respected", nudge.state_of(late, {"promise": {"date": "2026-12-10"}}, "2026-12-05", between)["say"], "agreed")
eq("the agreed day passed", nudge.state_of(late, {"promise": {"date": "2026-12-04"}}, "2026-12-05", between)["tone"], "promise")
eq("not twice in three days", nudge.state_of(late, {"log": [{"at": "2026-12-04T10:00"}]}, "2026-12-05", between)["show"], False)
eq("again after that", nudge.state_of(late, {"log": [{"at": "2026-12-01T10:00"}]}, "2026-12-05", between)["show"], True)
eq("paid: nothing", nudge.state_of({"state": "paid", "left": 0, "got": 900, "due": 900, "days": 9}, {}, "2026-12-09", between)["show"], False)
HARSH = ("evict", "legal", "tribunal", "lawyer", "avocat", "court", "fee", "frais", "penalt", "deadline", "must ", "immediately", "expuls", "r\u00e9sili", "mise en demeure", "imm\u00e9diat", "interest", "int\u00e9r\u00eat")
for lang in ("fr", "en"):
    for tone in ("first", "part", "promise"):
        t = nudge.text(tone, lang, "Rosa", "14 Maple", "m", "d", "L", "G", "P", "Sam").lower()
        eq("%s %s has no threat" % (lang, tone), [w for w in HARSH if w in t], [])
# ---- receipts, as clean text (the photo test is tools/ui/receipts.js)
q = receipt_read.read("QUINCAILLERIE ROSEMONT\n1234 rue Masson\n26-11-2026 14:22\nRobinet cuisine 142,50\nSOUS-TOTAL 142,50\nTPS 7,13\nTVQ 14,21\nTOTAL 163,84 $\nMERCI", "2026-12-26")
eq("French receipt", (q["shop"], q["total"], q["sure"], q["date"], q["category"], q["currency"]), ("QUINCAILLERIE ROSEMONT", 163.84, True, "2026-11-26", "repairs", "CAD"))
q = receipt_read.read("Corner Paint\nDate 03/04/2026\nTotal 1,084.20", "2026-12-26")
eq("two readings of a date", (q["total"], sorted(q["dates"])), (1084.2, ["2026-03-04", "2026-04-03"]))
eq("a receipt in euros says so", receipt_read.read("Baustoff\n12.11.2026\nTotal 48,90 \u20ac", "2026-12-26")["currency"], "EUR")
eq("a month cut short", receipt_read.read("X\n05-AUGU-2026", "2026-12-26")["date"], "2026-08-05")
eq("no space after the month", receipt_read.read("X\nJune5, 2026", "2026-12-26")["date"], "2026-06-05")
eq("jui is June or July: no guess", receipt_read.read("X\n5 jui 2026", "2026-12-26")["date"], "")
eq("a day half read is no day", receipt_read.read("X\nDate: 2026-08-1\u00a2", "2026-12-26")["date"], "")
q = receipt_read.read("Shop\nSOUS-TOTAL 259,60\nTPS 12,08\nTVQ 25,90\nTOTAL 208,48\nDEBIT 208,48", "2026-12-26")
eq("a total below the subtotal is never sure", q["sure"], False)
eq("specks around the shop's name", receipt_read.read("EE ce\n3 Serrurerie Mont-Royal 20", "2026-12-26")["shop"], "Serrurerie Mont-Royal")
eq("nothing readable", receipt_read.read("~~ ##", "2026-12-26")["total"], None)
# ---- bank deposits
T = [{"id": "t1", "tenant_name": "Rosa Okafor", "rent": 1000, "status": "active", "property_id": "p", "start_date": "2026-01-01", "property_name": "P", "unit": "", "due_day": 1},
     {"id": "t2", "tenant_name": "Mats Lind", "rent": 900, "status": "active", "property_id": "p", "start_date": "2026-01-01", "property_name": "P", "unit": "", "due_day": 1}]


def pf(ledger=(), payer=None):
    return {"properties": [{"id": "p", "name": "P", "address": "", "archived": False}], "tenancies": T, "ledger": list(ledger), "books": {}, "plan": {"payer": payer or {}}}


def dep(text, amount, date="2026-12-03"):
    return {"date": date, "text": text, "amount": amount}


x = statement.sort([dep("E-TRANSFER R OKAFOR", 2000, "2026-11-02")], pf())[0]
eq("one deposit, two months", (x["group"], x["tenancy_id"], x["parts"]), ("ready", "t1", [("2026-11", 1000.0), ("2026-12", 1000.0)]))
x = statement.sort([dep("DEPOT HELENE BELAND", 400)], pf(payer={statement.needle_of("DEPOT HELENE BELAND"): {"tenancy_id": "t2"}}))[0]
eq("a sender matched before", (x["group"], x["tenancy_id"], x["parts"]), ("ready", "t2", None))
eq("an unknown sender is asked about", statement.sort([dep("DEPOT HELENE BELAND", 400)], pf())[0]["group"], "ask")
led = [{"id": str(i), "kind": "income", "category": "rent", "amount": 1000, "date": "2026-11-02", "tenancy_id": "t1", "rent_month": m, "property_id": "p"} for i, m in enumerate(("2026-11", "2026-12"))]
eq("the same file twice adds nothing", statement.sort([dep("E-TRANSFER R OKAFOR", 2000, "2026-11-02")], pf(led))[0]["group"], "have")
eq("seven months at once is asked about", statement.sort([dep("E-TRANSFER R OKAFOR", 7000)], pf())[0]["group"], "ask")
# ---- keep, sell, refinance
i = {"value": 500000, "balance": 300000, "pay": 1700, "rate": 4.0, "rent": 2600, "costs": 700, "sell_pct": 5, "growth": 0, "rent_growth": 0, "cost_growth": 0, "invest": 0, "years": 5,
     "compounding": "semiannual", "loan_pct": 70, "new_rate": 4.0, "new_years": 25, "refi_costs": 2000, "penalty": 1000}
w = whatif.compare(i)
eq("selling leaves value - costs - loan - penalty", round(w["sell"]["total"]), 174000)
eq("refinance cash today", round(w["refi"]["now"]), 47000)
eq("keep: 60 months of cash", round(w["keep"]["cash"]), 60 * 200)
eq("points for every year", [len(w[k]["points"]) for k in ("keep", "sell", "refi")], [6, 6, 6])
eq("no loan left never goes below zero", whatif.compare(dict(i, balance=5000, years=20))["keep"]["balance"], 0.0)

print("\n".join("BAD " + b for b in bad) if bad else "ALL OK (client maths and wording)")
sys.exit(1 if bad else 0)
