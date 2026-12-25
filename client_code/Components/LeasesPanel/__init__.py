from anvil import *

from ._anvil_designer import LeasesPanelTemplate
from ... import gl, state
from ...Dialogs import RenewalPlan

MONTHS = 18


class LeasesPanel(LeasesPanelTemplate):
    """Tenants -> Leases: the street showing where each lease stands, a slider for "what if the next renewals paid x% more",
    and the next 18 months as a timeline with the day each offer should go out. Raises x-saved after an offer was sent."""

    def __init__(self, **properties):
        self._pct, self._rows = 3.0, []
        super().__init__(**properties)
        self.street.add_event_handler("x-unit-plan", self._unit_plan)
        self.rows_panel.add_event_handler("x-plan", self._plan)
        self.pct_slider.setup(0, 10, 0.5, self._pct, "0%", "+10%")
        self.pct_slider.add_event_handler("change", self._raise)

    def load(self):
        tens = [t for t in gl.data()["tenancies"] if t["status"] == "active" and gl.prop(t["property_id"]) and not gl.prop(t["property_id"]).get("archived")]
        self.empty_note.visible = not tens
        self.main_part.visible = bool(tens)
        if not tens:
            return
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
        return [r for r in self._rows if (r["t"]["rent"] or 0) > 0 and not (r["s"]["offer"] and r["s"]["offer"]["status"] in ("sent", "accepted")) and (not r["s"]["end"] or r["s"]["end"] <= year)]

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

    # ---- plan
    def _unit_plan(self, unit, **event_args):
        self._plan(gl.tenancy(unit["id"]))

    def _plan(self, tenancy, **event_args):
        if RenewalPlan.plan(tenancy, pct=self._pct):
            self.raise_event("x-saved")
