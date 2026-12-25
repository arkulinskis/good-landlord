from anvil import *

from ._anvil_designer import RegularRowTemplate
from ... import gl, state


class RegularRow(RegularRowTemplate):
    """A regular cost (Edit, Stop) or one spotted in the ledger (Make it regular, when item has "times")."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r, d = self.item, self.dom_nodes
        idea = "times" in r
        d["memo"].textContent = r["memo"]
        d["sub"].textContent = (gl.prop(r["property_id"]) or {}).get("name", "") + ", " + gl.every_text(r["every"]).lower() + ", " + \
            ("seen %d times" % r["times"] if idea else "next " + gl.fmt_date(r["next_due"]))
        d["amt"].textContent = gl.money(r["amount"], cents=True)
        self.use_button.visible = idea
        self.edit_button.visible = self.stop_button.visible = not idea
        state.set_control_attr(self.edit_button, "aria-label", "Edit " + r["memo"])
        state.set_control_attr(self.stop_button, "aria-label", "Stop " + r["memo"])

    @handle("edit_button", "click")
    def edit_button_click(self, **event_args):
        self.parent.raise_event("x-edit", cost=self.item)

    @handle("stop_button", "click")
    def stop_button_click(self, **event_args):
        self.parent.raise_event("x-remove", cost=self.item)

    @handle("use_button", "click")
    def use_button_click(self, **event_args):
        self.parent.raise_event("x-use", idea=self.item)
