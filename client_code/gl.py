"""Good Landlord's bridge to its engine (theme/assets/gl.js) and the landlord's portfolio cache.

    gl.load()                  get_portfolio (ONE call: properties, mortgages, tenancies, ledger, tasks, prefs, stats)
                               -> kept here (gl.data()) and handed to the engine (GL.setData) for the maths
    gl.metrics(pid, ...)       a property's numbers (cash flow, equity, profit if sold, verdict ...) as a dict
    gl.money(v, ...)           the landlord's currency, the browser's number format ("−$1,234", "+$612", "$1.2M")
    gl.fmt_date / ago / ...    dates in the browser's own format
    gl.house_svg(...)          the SVG house (Components/House uses it)
The maths and drawing stay JavaScript (moved unchanged from the JavaScript version); everything the Forms show is
built in Python from these plain values.
"""
import json

import anvil.js
import anvil.server
from anvil.js import window

from . import nudge as nudge_words
from . import state, tal

_d: dict = {"data": None}

DOORS = [("red", "#b4502a"), ("honey", "#e19a35"), ("sage", "#6f8f58"), ("blue", "#3f6f98"), ("plum", "#7d4a6a"),
         ("walnut", "#6b4a33")]
KINDS = [("house", "House"), ("duplex", "Duplex"), ("triplex", "Triplex"), ("condo", "Condo"),
         ("apartment", "Apartment building"), ("townhouse", "Townhouse"), ("cottage", "Cottage"), ("other", "Other")]
KIND_LABEL = dict(KINDS)
FREQ = [("monthly", "Monthly"), ("semi_monthly", "Twice a month"), ("biweekly", "Every 2 weeks"),
        ("accelerated_biweekly", "Every 2 weeks (accelerated)"), ("weekly", "Weekly")]
COMPOUNDING = [("semiannual", "Twice a year (Canadian fixed rate)"), ("monthly", "Monthly (US, variable rates)")]
STATUS = [("requested", "Requested"), ("acknowledged", "Seen"), ("scheduled", "Scheduled"), ("in_progress", "In progress"),
          ("done", "Done"), ("declined", "Declined")]
STATUS_LABEL = dict(STATUS)
TASK_CATS = [("plumbing", "Plumbing"), ("heating", "Heating & cooling"), ("electrical", "Electrical"),
             ("appliance", "Appliance"), ("doors_windows", "Doors & windows"), ("pests", "Pests"),
             ("outdoor", "Outdoor & yard"), ("safety", "Safety (alarms, locks)"), ("cleaning", "Cleaning"),
             ("other", "Something else")]
TASK_CAT_LABEL = dict(TASK_CATS)
PRIORITIES = [("low", "Whenever is convenient"), ("normal", "Soon"), ("urgent", "Urgent (safety, no heat, water leak)")]
REGIONS = [("ca", "Canada"), ("qc", "Québec"), ("us", "United States"), ("uk", "United Kingdom"), ("other", "Elsewhere")]
CURRENCIES = [("CAD", "Canadian dollar (CAD)"), ("USD", "US dollar (USD)"), ("EUR", "Euro (EUR)"),
              ("GBP", "Pound sterling (GBP)"), ("AUD", "Australian dollar (AUD)"), ("NZD", "New Zealand dollar (NZD)"),
              ("CHF", "Swiss franc (CHF)")]
TAX_FORM = {
    "ca": "These lines follow the CRA's Form T776 (Statement of Real Estate Rentals).",
    "qc": "These lines follow the CRA's Form T776; in Québec you also report rental income on form TP-128.",
    "us": "These lines follow the IRS Schedule E (Supplemental Income and Loss).",
    "uk": "These lines follow the SA105 UK property pages. Note: in the UK, mortgage interest gets a 20% tax credit "
          "instead of being deducted.",
    "other": "Most countries ask for the same lines: rents, then expenses by type.",
}
EV_ICON = {"opened": "seal", "requested": "wrench", "acknowledged": "check", "scheduled": "calendar",
           "in_progress": "wrench", "done": "check", "declined": "x", "confirmed": "heart", "reopened": "refresh",
           "rent_paid": "receipt", "rent_removed": "receipt", "rent_changed": "coins", "ended": "key",
           "reopened_tenancy": "key", "link_reset": "link", "photos": "camera",
           "report_move_in": "book", "report_move_out": "book", "report_agreed": "check", "report_disputed": "chat",
           "report_photos": "camera", "notice_given": "calendar",
           "renewal_offer": "calendar", "renewal_accepted": "heart", "renewal_talk": "chat", "renewal_applied": "key"}


def _js(value):
    """A Python value (dict/list) as a real JavaScript object for the engine."""
    return window.JSON.parse(json.dumps(value))


def plain(value):
    """An engine reply (a JavaScript object) as Python dicts and lists."""
    if value is None:
        return None
    return json.loads(window.JSON.stringify(value))


# ---------------------------------------------------------------- the portfolio
def load(quiet=False):
    """get_portfolio -> cache + engine. Returns the dict."""
    d = anvil.server.call_s("get_portfolio") if quiet else anvil.server.call("get_portfolio")
    _d["data"] = d
    window.GL.setData(_js(d))
    return d


def show_portfolio(d):
    """Another portfolio than your own on the page (Pages/Books: what an accountant's link sends). None = forget it."""
    _d["data"] = d
    if d:
        window.GL.setData(_js(d))
        set_currency((d.get("prefs") or {}).get("currency"))


def data():
    return _d["data"]


def set_currency(code):
    """Pages that don't load the portfolio (the tenant page, a tenancy record) still format money right."""
    window.GL.setCurrency(code or "CAD")


def prop(pid):
    d = _d["data"]
    if not d:
        return None
    for p in d["properties"]:
        if p["id"] == pid:
            return p
    return None


def active_props():
    d = _d["data"]
    return [p for p in d["properties"] if not p.get("archived")] if d else []


def category(cid):
    d = _d["data"]
    for c in (d["categories"] if d else []):
        if c["id"] == cid:
            return c
    return {"id": cid, "label": cid or "", "kind": "expense", "claim": ""}


def tenancy(tid):
    for t in (_d["data"] or {}).get("tenancies", []):
        if t["id"] == tid:
            return t
    return None


def today():
    """'YYYY-MM-DD' (the server's today from the portfolio, else the browser's)."""
    d = _d["data"]
    if d and d.get("today"):
        return d["today"][:10]
    return str(window.GL.todayIso())


def ym(iso):
    return iso[:7]


# ---------------------------------------------------------------- rent, regular costs
def rent_state(t, ym_text):
    """Where one tenancy's rent stands for a month: {state, got, due, left, days, paid_on}.
    state: paid | part | late | due (today) | soon | none (not renting that month, or no rent set)."""
    got, last, best = 0, None, 0
    by = {}
    for e in _d["data"]["ledger"]:
        if e.get("tenancy_id") == t["id"] and e["category"] == "rent" and e.get("rent_month"):
            by[e["rent_month"]] = by.get(e["rent_month"], 0) + e["amount"]
            if e["rent_month"] == ym_text:
                last = max(last or "", e["date"])
    got = by.get(ym_text, 0)
    due = t["rent"] or 0
    if ym_text < today()[:7] and by:
        # the rent may have gone up since: an old month is measured against the most that was ever paid up to then
        best = max([v for k, v in by.items() if k <= ym_text] or [0])
        due = min(due, best) if best else due
    day = "%s-%02d" % (ym_text, t["due_day"])
    start, end = (t.get("start_date") or "")[:10], (t.get("end_date") or "")[:10]
    if start and start[:7] == ym_text and start > day:
        day = start  # moved in after the due day: due when they moved in
    out = {"got": got, "due": due, "left": max(0, due - got), "paid_on": last, "days": days_between(day, today())}
    if got and out["left"] < 0.005:
        out["state"] = "paid"
    elif not due or (start and ym_text < start[:7]) or (t["status"] == "ended" and end and ym_text > end[:7]):
        out["state"] = "none" if not got else "paid"
    elif got:
        out["state"] = "part"
    else:
        out["state"] = "late" if out["days"] > 0 else "due" if out["days"] == 0 else "soon"
    return out


def rent_text(s):
    """The same in words: 'Paid 3 Dec', 'Late 4 days', '$900 of $1,425'."""
    if s["state"] == "paid":
        return "Paid " + fmt_date(s["paid_on"], "dm") if s["paid_on"] else "Paid"
    if s["state"] == "part":
        return money(s["got"]) + " of " + money(s["due"])
    if s["state"] == "late":
        return "Late " + state.plural(s["days"], "day")
    return {"due": "Due today", "none": "No rent this month"}.get(s["state"]) or "Due in " + state.plural(-s["days"], "day")


def unit_ok(new_property=True, property_id=None):
    """One rental unit is free, more need lifetime access (Portfolio.room_for_one_more decides on the server; this shows
    the offer before a form is filled in). Samples don't count; people from before payments keep what they had."""
    from . import lifetime
    d = _d["data"]
    if not new_property:
        p = prop(property_id) or {}
        first = not any(t["property_id"] == property_id and t["status"] == "active" for t in d["tenancies"])
        if p.get("demo") or first:
            return True
    return d.get("units_used", 0) < 1 or lifetime.gate("More than one rental unit", was_free=True)


def plan():
    """The landlord's own workings (server Planner.overview): increase, nudge, job, rule, split, payer, whatif by id, dates and links as lists."""
    p = (_d["data"] or {}).get("plan")
    return p if p else dict({"ready": False, "dates": [], "links": []}, **dict((k, {}) for k in ("increase", "nudge", "job", "rule", "split", "payer", "whatif")))


def region():
    return ((_d["data"] or {}).get("prefs") or {}).get("region") or "ca"


def nudge_state(t, s, ym_text):
    """May a reminder about this month's rent be offered now? (nudge.py: from day two, not before an agreed day, not twice in three days)"""
    return nudge_words.state_of(s, (plan()["nudge"].get(t["id"]) or {}).get(ym_text), today(), days_between)


def nudge_note(st):
    """What to say when none is offered: 'Agreed: 4 Jan', 'Reminded yesterday', or ''."""
    if st["say"] == "agreed":
        return "Agreed: " + fmt_date(st["promise"]["date"], "dm")
    if st["say"] == "reminded":
        return "Reminded " + ("today" if st["ago"] == 0 else "yesterday" if st["ago"] == 1 else "%d days ago" % st["ago"])
    return ""


def books():
    return (_d["data"] or {}).get("books") or {"ready": False, "regular": [], "rules": []}


def regular_due():
    """Every regular cost whose day has come, oldest first (a cost missed for two months shows twice)."""
    out, now = [], today()
    for r in books()["regular"]:
        day, n = r["next_due"], 0
        while day <= now and n < 12:
            out.append(dict(r, date=day))
            n += 1
            day = add_months(r["next_due"], n * r["every"])
    return sorted(out, key=lambda r: r["date"])


def every_text(n):
    return {1: "Every month", 2: "Every 2 months", 3: "Every 3 months", 6: "Twice a year", 12: "Once a year"}.get(int(n), "Every month")


def regular_ideas():
    """Costs that already repeat in the ledger (same property, category and words, evenly spaced) but aren't regular yet."""
    have = set((r["property_id"], r["category"], r["memo"].lower()) for r in books()["regular"])
    live = set(p["id"] for p in active_props())
    seen = {}
    for e in _d["data"]["ledger"]:
        if e["kind"] == "expense" and e["category"] not in ("repairs", "capital", "personal") and e.get("memo") and e.get("property_id") in live:
            seen.setdefault((e["property_id"], e["category"], e["memo"].lower()), []).append(e)
    out = []
    for key, es in seen.items():
        if key in have or len(es) < 3:
            continue
        es = sorted(es, key=lambda e: e["date"])
        idx = [int(e["date"][:4]) * 12 + int(e["date"][5:7]) for e in es]
        gaps = set(b - a for a, b in zip(idx, idx[1:]))
        gap = gaps.pop() if len(gaps) == 1 else 0
        if gap not in (1, 2, 3, 6, 12):
            continue
        nxt = add_months(es[-1]["date"], gap)
        if nxt >= add_days(today(), -45):
            out.append({"property_id": key[0], "category": key[1], "memo": es[-1]["memo"], "amount": es[-1]["amount"], "every": gap, "next_due": nxt,
                        "times": len(es)})
    return sorted(out, key=lambda r: -r["amount"])[:6]


# ---------------------------------------------------------------- leases (Tenants -> Leases, Home's street)
NOTICE_DAYS = 60   # outside Québec: a common notice for a renewal; the texts tell people to check their own lease and rules


def _qc_state(t, out, now, end):
    """Québec: the notice has a window (tal.py) and a lease that gets none renews by itself at the same rent."""
    inc = plan()["increase"].get(t["id"]) or {}
    n, a = inc.get("notice"), inc.get("answer") or {}
    if n and not inc.get("applied") and (not end or n["start"] > end[:10]):
        out["notice"] = n
        start = fmt_date(n["start"], "dm")
        if a.get("what") in ("accepted", "none"):
            out.update(state="plan" if n["start"] > now else "act", text="New rent from " + start if n["start"] > now else "Put the new rent in place")
        elif a.get("what") == "refused":
            by = tal.reply_by(tal.day(a["on"])).isoformat()
            out.update(state="act" if by >= now else "set", text="Refused: Tribunal by " + fmt_date(by, "dm") if by >= now else "Same rent: the notice was refused")
        elif a.get("what") == "leaving":
            out.update(state="act", text="Leaving at the end")
        else:
            by = tal.reply_by(tal.day(n["given"])).isoformat()
            out.update(state="wait" if by >= now else "act", text="Answer due by " + fmt_date(by, "dm") if by >= now else "No answer: note it")
        return out
    if not end or end < now:
        return None
    w = tal.window_state(tal.lease_kind(tal.day(t.get("start_date")), tal.day(end)), tal.day(add_days(end, 1)), tal.day(now))
    out["by"], out["open"] = w["to"].isoformat(), w["from"].isoformat()
    if w["state"] == "open":
        out.update(state="act" if w["days"] <= 21 else "plan", text="Notice window open")
    elif w["state"] == "early":
        out.update(state="set", text="Until " + month_name(end[:7], True) + " " + end[:4])
    else:
        out.update(state="set", text="Renews " + fmt_date(add_days(end, 1), "dm") + " at the same rent", closed=True)
    return out


def lease_state(t):
    """Where one lease stands: {state, text, end, by, offer} (+ open, notice, closed in Québec).
    state: act (notice date or end date has passed, or they want to talk) | plan (ends within 120 days, or an accepted offer to
    put in place) | wait (offer sent) | set (nothing to do for now) | open (no end date)."""
    now, end, rn = today(), (t.get("end_date") or "")[:10], t.get("renewal") or {}
    left = days_between(now, end) if end else 0
    out = {"end": end, "by": add_days(end, -NOTICE_DAYS) if end else "", "offer": None}
    st = rn.get("status")
    if st in ("sent", "talk", "accepted") and (st == "accepted" or (rn.get("from") or now) >= now):
        out["offer"] = rn
        out.update({"sent": {"state": "wait", "text": "Offer sent"}, "talk": {"state": "act", "text": "Wants to talk"},
                    "accepted": {"state": "plan", "text": "Accepted"}}[st])
    elif region() == "qc" and _qc_state(t, out, now, end):
        pass
    elif not end:
        out.update(state="open", text="Month to month")
    elif left < 0:
        out.update(state="act", text="Ended " + fmt_date(end, "dm"))
    elif add_days(end, -NOTICE_DAYS) < now:
        out.update(state="act", text="Ends in " + state.plural(left, "day"))
    elif left <= 120:
        out.update(state="plan", text="Ends in " + state.plural(left, "day"))
    else:
        out.update(state="set", text="Until " + month_name(end[:7], True) + " " + end[:4])
    return out


def rent_months(t):
    """How many months in a row (up to the latest recorded one) this tenant has paid the same rent: (n, first month, True when
    an older month had another rent; False = the ledger starts there)."""
    by = {}
    for e in _d["data"]["ledger"]:
        if e.get("tenancy_id") == t["id"] and e["category"] == "rent" and e.get("rent_month"):
            by[e["rent_month"]] = by.get(e["rent_month"], 0) + e["amount"]
    n, first, changed = 0, "", False
    for m in sorted(by, reverse=True):
        if abs(by[m] - (t["rent"] or 0)) >= 1 and by[m] < (t["rent"] or 0) and m >= today()[:7]:
            continue  # this month's part payment isn't another rent
        if abs(by[m] - (t["rent"] or 0)) >= 1:
            changed = True
            break
        n, first = n + 1, m
    return n, first, changed


def lease_building(p):
    """building(p) for the street in lease mode: the rooms' light and badge show the lease instead of the rent."""
    b = building(p)
    for r in b["rooms"]:
        if r["vacant"]:
            continue
        t = tenancy(r["id"])
        s = lease_state(t)
        note = "Lease until " + fmt_date(s["end"]) if s["end"] else "No end date"
        if s["offer"]:
            note += " \u00b7 offer: " + money(s["offer"]["rent"]) + (" from " + fmt_date(s["offer"]["from"]) if s["offer"].get("from") else "")
        elif s["end"] and s["state"] in ("plan", "set"):
            note += " \u00b7 " + ("notice by " if region() == "qc" else "send the offer by ") + fmt_date(s["by"])
        r.update(state="lease_" + s["state"], text=s["text"], left=0, repairs=0, unread=0, repair="", urgent=False, lease=True, note=note,
                 can_plan=not (s["offer"] and s["offer"]["status"] in ("sent", "accepted")) and not s.get("notice"))
    return b


DATE_KINDS = [("insurance", "Insurance"), ("inspection", "Inspection"), ("safety", "Alarms and safety"), ("permit", "Permit or licence"), ("other", "Something else")]
DATE_ICON = {"insurance": "shield", "inspection": "search", "safety": "bell", "permit": "book", "other": "calendar", "notice": "send", "lease": "key", "mortgage": "percent",
             "job": "wrench", "rent": "receipt"}


def radar(days=550):
    """Everything with a date, for all doors, soonest first: [{day, kind, title, where, go, id, every, late, span}].
    Leases and mortgages come from what is already there; insurance, inspections and the like are the owner's own (plan()["dates"])."""
    out, now = [], today()
    last = add_days(now, days)

    def add(day, kind, title, where_, go, **more):
        if day and day <= last:
            out.append(dict({"day": day, "kind": kind, "title": title, "where": where_, "go": go, "late": day < now, "id": None, "every": 0}, **more))
    for t in (_d["data"] or {}).get("tenancies", []):
        p = prop(t["property_id"])
        if t["status"] != "active" or not p or p.get("archived"):
            continue
        place = t["property_name"] + (", " + t["unit"] if t.get("unit") else "")
        who, s, go = first_name(t["tenant_name"]), lease_state(t), "#tenancy/" + str(window.encodeURIComponent(t["id"]))
        n = s.get("notice")
        if region() == "qc":
            go = "#increase/" + str(window.encodeURIComponent(t["id"]))
        if n:
            inc = plan()["increase"][t["id"]]
            if not inc.get("answer"):
                add(tal.reply_by(tal.day(n["given"])).isoformat(), "notice", who + "'s answer is due", place, go)
            elif inc["answer"]["what"] == "refused":
                add(tal.reply_by(tal.day(inc["answer"]["on"])).isoformat(), "notice", "Last day to ask the Tribunal", place, go)
            elif inc["answer"]["what"] in ("accepted", "none"):
                add(n["start"], "lease", "New rent starts: " + money(n["new"]), place, go)
        elif s["offer"]:
            add(s["offer"].get("from"), "lease", "New terms start", place, "#tenancy/" + str(window.encodeURIComponent(t["id"])))
        elif s["end"]:
            if s.get("open") and s["by"] >= now:
                add(max(s["open"], now), "notice", "Rent notice for " + who, place, go, span=s["by"])
            elif not s.get("open") and s["by"] and s["end"] >= now:
                add(s["by"], "notice", "Send " + who + "'s renewal offer", place, go)
        if s["end"]:
            add(s["end"], "lease", who + "'s lease ends", place, go)
    for m in (_d["data"] or {}).get("mortgages", []):
        p = prop(m["property_id"])
        if p and not p.get("archived"):
            for v in vm("mortgagesVM", p["id"]):
                if v["id"] == m["id"] and v["balance"] > 0 and v["renews"] >= now:
                    add(v["renews"], "mortgage", "Mortgage renews" + (", " + m["lender"] if m.get("lender") else ""), p["name"], "#deal/" + str(window.encodeURIComponent(p["id"])) + "/mortgage")
    for k in (_d["data"] or {}).get("tasks", []):
        if k["status"] == "scheduled" and k.get("scheduled_for") and k["scheduled_for"][:10] >= now:
            add(k["scheduled_for"][:10], "job", k["title"], k["where"], "#tenancy/" + str(window.encodeURIComponent(k["tenancy_id"])))
    for x in plan()["dates"]:
        p = prop(x["property_id"])
        if p and not p.get("archived"):
            add(x["day"], x["kind"], x["title"], p["name"], "", id=x["id"], every=x["every"], note=x["note"])
    return sorted(out, key=lambda e: e["day"])


# ---------------------------------------------------------------- the cutaway building (Components/Building)
def building(p, ym_text=None):
    """One property for the 3D scene and its list: every tenancy is a unit with its rent this month and its repairs."""
    d, ym_text = _d["data"], ym_text or today()[:7]
    tens = [t for t in d["tenancies"] if t["property_id"] == p["id"] and t["status"] == "active"]
    rooms = []
    for t in tens:
        s = rent_state(t, ym_text)
        jobs = [k for k in d["tasks"] if k["tenancy_id"] == t["id"] and k["status"] not in ("done", "declined")]
        rooms.append({"id": t["id"], "unit": t.get("unit") or p["name"], "who": t["tenant_name"], "state": s["state"], "text": rent_text(s), "rent": t["rent"],
                      "left": s["left"], "repairs": len(jobs), "urgent": any(k.get("priority") == "urgent" for k in jobs),
                      "repair": jobs[0]["title"] if jobs else "", "unread": t.get("unread") or 0, "vacant": False})
    for i in range(min(12, max(0, int(p.get("units") or 1) - len(tens)))):
        rooms.append({"id": "empty:%s:%d" % (p["id"], i), "unit": "Empty unit" if p.get("units", 1) > 1 else p["name"], "who": "", "state": "vacant",
                      "text": "No tenant", "rent": 0, "left": 0, "repairs": 0, "urgent": False, "repair": "", "unread": 0, "vacant": True})
    return {"id": p["id"], "name": p["name"], "kind": p["kind"], "door": p["door"], "rooms": rooms}


# ---------------------------------------------------------------- the engine's numbers
def metrics(pid, value=None, sell_pct=None):
    opts = {}
    if value is not None:
        opts["value"] = value
    if sell_pct is not None:
        opts["sellPct"] = sell_pct
    return plain(window.GL.metricsVM(pid, _js(opts)))


def vm(name, *args):
    """Call one of gl.js's *VM functions with plain arguments and get a dict back."""
    js_args = [_js(a) if isinstance(a, (dict, list)) else a for a in args]
    return plain(getattr(window.GL, name)(*js_args))


def draw(name, element, *args):
    """Call one of gl.js's draw* functions into a DOM element (a Chart component's box)."""
    js_args = [_js(a) if isinstance(a, (dict, list)) else a for a in args]
    getattr(window.GL, name)(element, *js_args)


def house_svg(door="red", kind="house", glow=0.8, smoke=False, size=120):
    return str(window.GL.houseFor(_js({"door": door or "red", "kind": kind or "house", "glow": glow,
                                       "smoke": bool(smoke), "size": size})))


# ---------------------------------------------------------------- formatting
def money(v, cents=False, short=False, sign=False):
    return str(window.GL.fmt(v or 0, cents, short, sign))


def signed(v, cents=False, short=False):
    """'+$612' / '−$40' (the sign is always shown)."""
    return money(v, cents=cents, short=short, sign=True)


def tone(v):
    """The role that colours a signed amount: pos (green) or neg (red)."""
    return "pos" if (v or 0) >= 0 else "neg"


def pct(v, digits=1):
    v = v or 0
    return ("" if v >= 0 else "−") + ("%." + str(digits) + "f") % abs(v) + "%"


def fmt_date(iso, style=None):
    """Browser-formatted date. style: None ('3 Nov 2026'), dm, my, mys, wdm, wdmy, full."""
    if not iso:
        return ""
    if style:
        return str(window.GL.dateStyle(iso, style))
    return str(window.GL.fmtDate(iso))


def fmt_datetime(iso):
    return str(window.GL.fmtDateTime(iso)) if iso else ""


def fmt_time(iso):
    return str(window.GL.fmtTime(iso)) if iso else ""


def day_key(iso):
    return str(window.GL.dayKey(iso))


def ago(iso):
    return str(window.GL.ago(iso)) if iso else ""


def month_name(ym_text, short=False):
    return str(window.GL.monthName(ym_text, short))


def days(d):
    if d < 1:
        return "%d h" % max(1, round(d * 24))
    n = round(d * 10) / 10
    text = ("%d" % n) if n == int(n) else str(n)
    return text + (" day" if d < 1.5 else " days")


def hours(h):
    if h < 1:
        return "%d minutes" % max(1, round(h * 60))
    if h < 48:
        n = int(round(h))
        return "%d %s" % (n, "hour" if n == 1 else "hours")
    return "%d days" % int(round(h / 24))


def badges(stats):
    """The landlord's response badges: [(icon, text)]."""
    out = []
    stats = stats or {}
    if stats.get("reply_hours") is not None:
        out.append(("clock", "Usually replies in " + hours(stats["reply_hours"])))
    if stats.get("fix_days") is not None:
        out.append(("wrench", "Fixes things in " + days(stats["fix_days"])))
    if stats.get("requests") and stats.get("answered") == stats.get("requests"):
        out.append(("heart", "Answered every request"))
    return out


def task_when(k):
    if k["status"] == "done":
        return "Done " + ago(k.get("done_at")) + (" · took " + days(k["days_open"]) if k.get("days_open") is not None else "")
    if k["status"] == "scheduled" and k.get("scheduled_for"):
        return "Scheduled for " + fmt_date(k["scheduled_for"], "wdm")
    return "Asked " + ago(k.get("requested_at"))


def first_name(name):
    parts = (name or "").split()
    return parts[0] if parts else ""


def num(text):
    """A typed amount ('$1,200.50') as a float (0 when empty)."""
    s = "".join(ch for ch in str(text or "") if ch.isdigit() or ch in ".,-")
    head, comma, cents = s.rpartition(",")
    if comma and 1 <= len(cents) <= 2 and cents.isdigit() and "," not in head:
        s = head.replace(".", "") + "." + cents  # "163,81" and "1.234,56": the French decimal comma
    s = s.replace(",", "")
    try:
        return float(s) if s not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- browser things
def copy(text):
    ok = False
    try:
        ok = bool(anvil.js.await_promise(window.GL.copy(text)))
    except Exception:
        ok = False
    state.toast("Link copied" if ok else "Select the link and copy it.", "ok" if ok else None)


def copy_text(text, said="Copied"):
    """Any text to the clipboard; True when it worked."""
    ok = False
    try:
        ok = bool(window.GLDoc.copy(text))
    except Exception:
        ok = False
    state.toast(said if ok else "Select the text and copy it.", "ok" if ok else None)
    return ok


def esc(text):
    """Safe inside innerHTML and attributes."""
    return str(text if text is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def page_link(name, *args):
    """The full address of a page (for links people share)."""
    from . import router
    return str(window.location.origin) + str(window.location.pathname) + router.href(name, *args)


def tenant_link(token):
    return str(window.GL.tenantLink(token))


def download_record(filename, record):
    """record = {property, unit, tenant, landlord, seal, entries, tasks}: the whole sealed record as a text file."""
    window.GL.recordFile(filename, json.dumps(record))


def download(filename, text, mime="text/plain;charset=utf-8"):
    window.GL.download(filename, text, mime)


def today_iso_js():
    return str(window.GL.todayIso())


def hour_now():
    return int(window.GL.hourNow())


def window_today_long():
    """'Saturday 7 November' (the portfolio's today, in the browser's language)."""
    return str(window.GL.todayLong())


def days_between(a_iso, b_iso):
    return int(window.GL.daysBetween(a_iso, b_iso))


def add_days(iso, n):
    """'YYYY-MM-DD' plus n days (n may be negative)."""
    d = window.GL.d(iso[:10])
    d.setDate(d.getDate() + int(n))
    return str(window.GL.iso(d))


def add_months(iso, n):
    return str(window.GL.iso(window.GL.addMonths(window.GL.d(iso[:10]), int(n))))


def iso_days_ago(n):
    return str(window.GL.isoDaysAgo(n))
