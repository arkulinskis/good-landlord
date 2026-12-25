from anvil import *

from ._anvil_designer import RentRowTemplate
from ... import gl, state


class RentRow(RentRowTemplate):
    """Money -> Rent roll: one tenancy this month: paid (the amount opens the entry), part paid, late, due today, due in
    N days. item = {t: tenancy, paid: last entry or None, s: gl.rent_state()}. Raises x-paid (tenancy, amount) / x-entry.
    Another amount than the full rent: type it in the box (a part payment stays open until the rest arrives)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        t, paid, s = self.item["t"], self.item["paid"], self.item["s"]
        d = self.dom_nodes
        d["name"].textContent = t["tenant_name"]
        d["where"].textContent = t["property_name"] + (" · " + t["unit"] if t.get("unit") else "") + " · day %d" % t["due_day"]
        d["badge"].textContent = gl.rent_text(s)
        d["badge"].className = "ui-badge " + {"paid": "good", "part": "warn", "due": "warn", "late": "bad" if s["days"] > 5 else "warn"}.get(s["state"], "")
        opened = s["left"] > 0 and s["state"] != "none"
        self.paid_button.visible = self.amount_box.visible = opened
        self.paid_button.text = "Received"
        self.amount_box.text = "%.2f" % s["left"] if s["left"] % 1 else "%d" % s["left"]
        state.set_control_attr(self.amount_box, "aria-label", "Amount received from " + t["tenant_name"])
        state.set_control_attr(self.amount_box, "inputmode", "decimal")
        self.entry_button.visible = bool(paid)
        self.entry_button.text = gl.money(s["got"]) if paid else ""
        state.set_control_attr(self.entry_button, "aria-label", "Open the entry for " + t["tenant_name"])

    @handle("paid_button", "click")
    def paid_button_click(self, **event_args):
        if self.parent:
            self.parent.raise_event("x-paid", tenancy=self.item["t"], amount=self.amount_box.text, button=self.paid_button)

    @handle("entry_button", "click")
    def entry_button_click(self, **event_args):
        if self.parent:
            self.parent.raise_event("x-entry", entry=self.item["paid"])
