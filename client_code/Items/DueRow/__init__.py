from anvil import *

from ._anvil_designer import DueRowTemplate
from ... import gl, state


class DueRow(DueRowTemplate):
    """A regular cost that is due (Components/RegularPanel): tick, amount, skip. item = gl.regular_due() row + on."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r = self.item
        self.dom_nodes["memo"].textContent = r["memo"]
        self.dom_nodes["sub"].textContent = (gl.prop(r["property_id"]) or {}).get("name", "") + ", due " + gl.fmt_date(r["date"])
        self.on_box.checked = r["on"]
        self.amount_box.text = "%.2f" % r["amount"]
        state.set_control_attr(self.on_box, "aria-label", "Add " + r["memo"])
        state.set_control_attr(self.amount_box, "aria-label", "Amount for " + r["memo"])
        state.set_control_attr(self.amount_box, "inputmode", "decimal")

    def read(self):
        return dict(self.item, on=bool(self.on_box.checked), amount=self.amount_box.text)

    @handle("on_box", "change")
    def on_box_change(self, **event_args):
        self.parent.raise_event("x-count")

    @handle("amount_box", "change")
    def amount_box_change(self, **event_args):
        self.parent.raise_event("x-count")

    @handle("skip_button", "click")
    def skip_button_click(self, **event_args):
        self.parent.raise_event("x-skip", cost=self.item)
