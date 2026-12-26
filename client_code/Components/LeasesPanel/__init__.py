from anvil import *

from ._anvil_designer import LeasesPanelTemplate
from anvil.js import window

from ... import gl, state
from ...Dialogs import RenewalPlan
from ...Dialogs.DateForm import DateForm

MONTHS = 18
KINDS = [("", "Everything"), ("lease", "Leases and notices"), ("mortgage", "Mortgages"), ("own", "Insurance, visits and checks")]


class LeasesPanel(LeasesPanelTemplate):
    """Tenants -> Leases: the street showing where each lease stands, a slider for "what if the next renewals paid x% more",
    and the next 18 months as a timeline with the day each offer should go out; under it the dates of every door in one list (gl.radar:
    leases, notices, mortgages, visits, insurance, inspections), with a calendar file. Raises x-saved after an offer was sent."""

    def __init__(self, **properties):
        self._pct, self._rows, self._kind = 3.0, [], ""
        super().__init__(**properties)
        self.street.add_event_handler("x-unit-plan", self._unit_plan)
        self.rows_panel.add_event_handler("x-plan", self._plan)
        self.pct_slider.setup(0, 10, 0.5, self._pct, "0%", "+10%")
        self.pct_slider.add_event_handler("change", self._raise)
        self.dates_panel.add_event_handler("x-date", self._date)
        self.kind_box.items = [(label, key) for key, label in KINDS]
        state.set_control_attr(self.kind_box, "aria-label", "Which dates")

    def load(self):
        tens = [t for t in gl.data()["tenancies"] if t["status"] == "active" and gl.prop(t["property_id"]) and not gl.prop(t["property_id"]).get("archived")]
        self.empty_note.visible = not tens
        self.main_part.visible = bool(tens)
        self.dates_part.visible = bool(gl.active_props()) and gl.plan()["ready"]
        if self.dates_part.visible:
            self._dates()
        if not tens:
            return
        qc = gl.region() == "qc"
        self.dom_nodes["by_key"].textContent = "Time to give notice" if qc else "Send the offer by"
        self.dom_nodes["hint"].textContent = ("Qu\u00e9bec's notice times: 3 to 6 months before a 12-month lease ends, 1 to 2 months for a shorter or open one. A lease without a notice renews by itself." if qc else
                                              "The marks use 60 days of notice. Check your lease and local rules for the exact notice and any limit on increases.")
        ids = set(t["property_id"] for t in tens)
        self.street.show([gl.lease_building(p) for p in gl.active_props() if p["id"] in ids], "Leases")
        order = {"act": 0, "plan": 1, "wait": 2, "set": 3, "open": 4}
        self._rows = sorted([{"t": t, "s": gl.lease_state(t), "since": gl.rent_months(t)} for t in tens], key=lambda r: (order[r["s"]["state"]], r["s"]["end"] or "9999"))
        first = gl.today()[:8] + "01"
        ticks = []
        for i in range(0, MONTHS, 3):
            m = gl.add_months(first, i)
            ticks.append("<span>" + gl.month_name(m[:7], True) + " " + m[2:4] + "</span>")
        self.dom_nodes["scale"].innerHTML = "".join(ticks)
        self._raise()

    # ---- what if
    def _coming(self):
        """Leases whose terms can still change in the next 12 months: ending by then or open-ended, no offer on its way."""
        year = gl.add_months(gl.today(), 12)
        return [r for r in self._rows if (r["t"]["rent"] or 0) > 0 and not r["s"].get("notice") and not (r["s"]["offer"] and r["s"]["offer"]["status"] in ("sent", "accepted")) and (not r["s"]["end"] or r["s"]["end"] <= year)]

    def _raise(self, **event_args):
        self._pct = self.pct_slider.value
        self.pct_slider.shown = "+%.1f%%" % self._pct if self._pct else "No change"
        rows = self._coming()
        more = sum(round(r["t"]["rent"] * self._pct / 100) for r in rows)
        d = self.dom_nodes
        d["n_coming"].textContent = state.plural(len(rows), "lease") + " up in the next 12 months" if rows else "No lease is up in the next 12 months"
        d["m_month"].textContent = gl.signed(more)
        d["m_year"].textContent = gl.signed(more * 12)
        gap = max([r["t"]["rent"] for r in rows] or [0])
        d["m_empty"].textContent = gl.money(gap)
        d["say"].textContent = "" if not rows or not more else (
            "One empty month would eat " + ("all" if gap >= more * 12 else "%d%%" % round(gap / (more * 12) * 100)) + " of a year of that raise.")
        self.pct_slider.visible = bool(rows)
        self.sums.visible = bool(rows)
        ids = set(r["t"]["id"] for r in rows)
        self.rows_panel.items = [dict(r, months=MONTHS, new=round(r["t"]["rent"] * (1 + self._pct / 100)) if r["t"]["id"] in ids and self._pct else None) for r in self._rows]

    # ---- the dates of every door
    def _events(self):
        k = self._kind
        return [e for e in gl.radar() if not k or (k == "own" and (e["id"] or e["kind"] == "job")) or (k == "lease" and e["kind"] in ("lease", "notice")) or e["kind"] == k]

    def _dates(self):
        rows, last = [], ""
        events = self._events()
        for e in events:
            m = "Overdue" if e["late"] else gl.month_name(e["day"][:7])
            rows.append(dict(e, month=m if m != last else ""))
            last = m
        self.dates_panel.items = rows
        self.no_dates.visible = not rows
        self.ics_button.visible = bool([e for e in events if not e["late"]])
        first = gl.today()[:8] + "01"
        total = float(gl.days_between(first, gl.add_months(first, MONTHS)))
        dots = ["<i class='rd-dot %s' style='left:%.2f%%'></i>" % (e["kind"], max(0, min(100, gl.days_between(first, e["day"]) / total * 100))) for e in events if not e["late"]]
        self.dom_nodes["strip"].innerHTML = "".join(dots)

    @handle("kind_box", "change")
    def kind_box_change(self, **event_args):
        self._kind = self.kind_box.selected_value or ""
        self._dates()

    def _date(self, item, **event_args):
        if not item["id"]:
            window.location.hash = item["go"]
            return
        x = next((v for v in gl.plan()["dates"] if v["id"] == item["id"]), None)
        if x:
            self._form(date=x)

    def _form(self, **args):
        if alert(DateForm(**args), buttons=[], role="app-dialog", large=True, dismissible=True):
            gl.load()
            self.load()

    @handle("add_date", "click")
    def add_date_click(self, **event_args):
        self._form(property_id=gl.active_props()[0]["id"])

    @handle("ics_button", "click")
    def ics_button_click(self, **event_args):
        events = [{"uid": "gl-%s-%s-%d" % (e["kind"], e["id"] or e["day"], i), "day": e["day"], "title": e["title"] + ", " + e["where"], "note": e.get("note") or "", "before": 14 if e["kind"] in ("notice", "lease", "mortgage") else 7}
                  for i, e in enumerate(self._events()) if not e["late"]]
        window.GLDoc.ics(events, "rental-dates.ics")
        state.toast(state.plural(len(events), "date") + " in the file. Open it to add them to your calendar.", "ok")

    # ---- plan
    def _unit_plan(self, unit, **event_args):
        self._plan(gl.tenancy(unit["id"]))

    def _plan(self, tenancy, **event_args):
        if RenewalPlan.plan(tenancy, pct=self._pct):
            self.raise_event("x-saved")
