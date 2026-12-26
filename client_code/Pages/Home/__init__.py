from anvil import *

from ._anvil_designer import HomeTemplate
from ... import gl, router, state
from ...Dialogs import RenewalPlan
from ...Dialogs.EntryForm import EntryForm
from ...Dialogs.PropertyForm import PropertyForm
from ...Dialogs.TenancyForm import TenancyForm


def hello(name):
    h = gl.hour_now()
    part = "Good evening" if h < 5 else "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening"
    return part + ", " + (gl.first_name(name) or "there")


def attention(d):
    """New requests, unread messages, rent not recorded, renewals soon, visits this week."""
    items, today = [], gl.today()
    ym = today[:7]
    for k in d["tasks"]:
        if k["status"] == "requested":
            urgent = k.get("priority") == "urgent"
            items.append({"go": router.href("tenancy", k["tenancy_id"]), "icon": "wrench", "cls": "bad" if urgent else "",
                          "t": ("Urgent: " if urgent else "New request: ") + k["title"], "s": k["where"] + " · asked " + gl.ago(k["requested_at"])})
    for t in d["tenancies"]:
        if t.get("unread"):
            lm = t.get("last_message")
            s = ('"' + lm["body"][:70] + ("…" if len(lm["body"]) > 70 else "") + '"') if lm else ""
            items.append({"go": router.href("tenancy", t["id"]), "icon": "chat", "cls": "",
                          "t": state.plural(t["unread"], "new message") + " from " + t["tenant_name"], "s": s})
    for t in d["tenancies"]:
        if t["status"] != "active":
            continue
        s = gl.rent_state(t, ym)
        if s["state"] not in ("late", "due", "part") or s["days"] < 0:
            continue
        late = s["days"]
        st = gl.nudge_state(t, s, ym)
        if st["say"] == "agreed":
            continue  # they told you a day, and it hasn't come yet
        note = gl.nudge_note(st)
        items.append({"go": "#money/rent", "icon": "receipt", "cls": "bad" if late > 5 else "warn",
                      "t": ("Rest of the rent: " if s["got"] else "Rent not recorded: ") + t["tenant_name"],
                      "s": gl.money(s["left"]) + " was due " + ("today" if late == 0 else state.plural(late, "day") + " ago") + " · " + (note if note else t["property_name"])})
    due = gl.regular_due()
    if due:
        items.append({"go": "#money/regular", "icon": "refresh", "cls": "", "t": state.plural(len(due), "regular cost") + " to confirm",
                      "s": gl.money(sum(r["amount"] for r in due)) + " · " + ", ".join([r["memo"] for r in due][:3])})
    for r in gl.vm("renewalsVM"):
        p = gl.prop(r["property_id"])
        items.append({"go": router.href("deal", r["property_id"], "mortgage"), "icon": "percent", "cls": "warn" if r["days"] < 45 else "",
                      "t": "Mortgage renews in " + state.plural(r["days"], "day"), "s": (p["name"] + " · " if p else "") + 'try the "rate at renewal" slider'})
    for t in d["tenancies"]:
        if t["status"] != "active":
            continue
        rn = t.get("renewal") or {}
        go = router.href("tenancy", t["id"])
        if rn.get("status") == "accepted":
            items.append({"go": go, "icon": "heart", "cls": "", "t": (rn.get("by") or gl.first_name(t["tenant_name"])) + " accepted the renewal",
                          "s": gl.money(rn.get("rent") or 0) + " from " + gl.fmt_date(rn.get("from")) + " · apply the new terms"})
            continue
        if rn.get("status") == "talk":
            items.append({"go": go, "icon": "chat", "cls": "warn", "t": gl.first_name(t["tenant_name"]) + " wants to talk about the renewal",
                          "s": t["property_name"] + " · reply in the record"})
            continue
        end = (t.get("end_date") or "")[:10]
        if gl.region() == "qc":
            s = gl.lease_state(t)
            if s["state"] == "act" or (s["state"] == "plan" and s.get("open")):
                n = s.get("notice")
                items.append({"go": router.href("increase", t["id"]), "icon": "calendar", "cls": "warn" if s["state"] == "act" else "",
                              "t": s["text"] + ": " + t["tenant_name"],
                              "s": (gl.money(n["new"]) + " from " + gl.fmt_date(n["start"]) if n else "Your tenant should have it by " + gl.fmt_date(s["by"])) + " · " + t["property_name"]})
            continue
        if not end or rn.get("status") == "sent":
            continue
        days = gl.days_between(today, end)
        if 0 <= days <= 120:
            by = gl.add_days(end, -60)
            left = gl.days_between(today, by)
            items.append({"go": go, "icon": "calendar", "cls": "warn" if left < 14 else "",
                          "t": "Lease ends in " + state.plural(days, "day") + ": " + t["tenant_name"],
                          "s": ("Send the renewal offer by " + gl.fmt_date(by) if left >= 0 else "Notice is due: plan the renewal") + " · " + t["property_name"]})
    for k in d["tasks"]:
        if k["status"] == "scheduled" and k.get("scheduled_for"):
            days = gl.days_between(today, k["scheduled_for"][:10])
            if 0 <= days <= 7:
                items.append({"go": router.href("tenancy", k["tenancy_id"]), "icon": "calendar", "cls": "",
                              "t": k["title"] + (" today" if days == 0 else " tomorrow" if days == 1 else " in %d days" % days), "s": k["where"]})
    for x in gl.plan()["dates"]:
        p = gl.prop(x["property_id"])
        days = gl.days_between(today, x["day"])
        if p and not p.get("archived") and days <= 21:
            items.append({"go": "#tenants/leases", "icon": gl.DATE_ICON.get(x["kind"], "calendar"), "cls": "warn" if days < 7 else "",
                          "t": x["title"] + (" today" if days == 0 else " in " + state.plural(days, "day") if days > 0 else ", " + state.plural(-days, "day") + " late"), "s": p["name"]})
    return items


class Home(HomeTemplate):
    """#home (Operate): the landlord's buildings cut open (each unit shows this month's rent and its repairs) with the
    same units as a list, the three numbers that matter, what needs attention, the properties, response badges. Empty state: add a property or load the sample."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.street.add_event_handler("x-unit-paid", self._unit_paid)
        self.street.add_event_handler("x-unit-add", self._unit_add)
        self.street.add_event_handler("x-unit-plan", self._unit_plan)
        self._lease, self._smoke = False, []
        self._draw()

    def _draw(self):
        d = gl.load()
        me = state.me() or {}
        props = gl.active_props()
        empty = not props and not d["properties"]
        self.empty_part.visible = empty
        self.main_part.visible = not empty
        if empty:
            self.hello_empty.text = hello(me.get("name"))
            state.heading(self.hello_empty, 1)
            return
        self.hello.text = hello(me.get("name"))
        state.heading(self.hello, 1)
        self.date_line.text = str(gl.window_today_long())
        self.sample_banner.visible = bool(d.get("has_sample"))
        ms = [gl.metrics(p["id"]) for p in props]
        self.street.visible = bool(props)
        self.street_switch.visible = any(t["status"] == "active" for t in d["tenancies"])
        self._smoke = [m["cashMonthly"] > 0 for m in ms]
        self._street()
        cash = sum(m["cashMonthly"] for m in ms)
        equity = sum(m["equity"] for m in ms)
        profit = sum(m["profit"] for m in ms)
        invested = sum(m["invested"] for m in ms)
        self.k_cash.text = gl.signed(cash)
        self.k_cash.role = ["kpi-val", gl.tone(cash)]
        self.k_equity.text = gl.money(equity, short=True)
        self.k_profit.text = gl.signed(profit, short=True)
        self.k_profit.role = ["kpi-val", gl.tone(profit)]
        self.dom_nodes["k_profit_sub"].textContent = "profit on " + gl.money(invested, short=True) + " put in"
        self.props_panel.items = [{"p": p, "m": m} for p, m in zip(props, ms)]
        hidden = len(d["properties"]) - len(props)
        self.archived_note.text = (state.plural(hidden, "archived property", "archived properties") + " not shown.") if hidden else ""
        self.archived_note.visible = hidden > 0
        att = attention(d)
        self.att_panel.items = att[:8]
        self.att_more.text = "and %d more" % (len(att) - 8) if len(att) > 8 else ""
        self.att_more.visible = len(att) > 8
        self.calm.visible = not att
        b = gl.badges(d.get("stats"))
        self.badges_panel.items = [{"icon": i, "text": t} for i, t in b]
        self.badges_hint.visible = bool(b)
        self.no_badges.visible = not b

    # ---- the street: this month's rent, or the leases
    def _street(self):
        lease = self._lease and self.street_switch.visible
        make = gl.lease_building if lease else gl.building
        for name, on in (("show_rent", not lease), ("show_leases", lease)):
            self.dom_nodes[name].classList.toggle("on", on)
            self.dom_nodes[name].setAttribute("aria-pressed", "true" if on else "false")
        self.street.show([dict(make(p), smoke=s) for p, s in zip(gl.active_props(), self._smoke)],
                         "Leases" if lease else gl.month_name(gl.today()[:7]).split(" ")[0].capitalize() + " rent")

    def show_rent_click(self, event):
        self._lease = False
        self._street()

    def show_leases_click(self, event):
        self._lease = True
        self._street()

    def _unit_plan(self, unit, **event_args):
        if RenewalPlan.plan(gl.tenancy(unit["id"])):
            self._draw()

    # ---- actions
    def _unit_paid(self, unit, button=None, **event_args):
        if button is not None:
            button.enabled = False
        if state.call("mark_rent_paid", unit["id"], gl.today()[:7], unit["left"], None):
            state.toast("Rent recorded for " + unit["who"], "ok")
            self._draw()
        elif button is not None:
            button.enabled = True

    def _unit_add(self, property_id, **event_args):
        r = alert(TenancyForm(property_id=property_id), buttons=[], role="app-dialog", large=True, dismissible=True)
        if r:
            router.go("tenancy", r["tenancy"]["id"], "share")

    def _add_property(self):
        if not gl.unit_ok():
            return
        r = alert(PropertyForm(), buttons=[], role="app-dialog", large=True, dismissible=True)
        if r:
            state.toast("Property added", "ok")
            router.go("property", r["property"]["id"])

    @handle("add_prop", "click")
    def add_prop_click(self, **event_args):
        self._add_property()

    @handle("add_prop_empty", "click")
    def add_prop_empty_click(self, **event_args):
        self._add_property()

    @handle("add_entry", "click")
    def add_entry_click(self, **event_args):
        props = gl.active_props()
        r = alert(EntryForm(defaults={"property_id": props[0]["id"] if props else None}), buttons=[], role="app-dialog", large=True, dismissible=True)
        if r:
            state.toast("Saved", "ok")
            self._draw()

    @handle("sample_button", "click")
    def sample_button_click(self, **event_args):
        self.sample_button.enabled = False
        try:
            r = state.call("load_sample")
        finally:
            self.sample_button.enabled = True
        if r:
            state.toast("Sample loaded: have a look around!", "ok")
            self._draw()

    @handle("clear_sample", "click")
    def clear_sample_click(self, **event_args):
        if confirm("The sample properties, tenants, records and ledger entries are removed. Anything you added yourself stays.",
                   title="Clear the sample?", buttons=[("Cancel", False), ("Clear it", True)], role="app-dialog"):
            if state.call("clear_sample"):
                state.toast("Sample cleared", "ok")
                self._draw()
