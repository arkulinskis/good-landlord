from anvil import *

from ._anvil_designer import RiseWorkTemplate
from ... import state


class RiseWork(RiseWorkTemplate):
    """Pages/Increase: one major work of last year. item = {key, what, cost, help, homes, mine} as typed; edits go straight into
    self.item. Raises x-edit after a change and x-remove (key=) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        w = self.item
        self.what_box.text, self.cost_box.text, self.help_box.text, self.homes_box.text = w["what"], w["cost"], w["help"], w["homes"]
        self.mine_box.checked = bool(w["mine"])
        for b in (self.cost_box, self.help_box, self.homes_box):
            state.set_control_attr(b, "inputmode", "decimal")
        state.set_control_attr(self.what_box, "maxlength", 80)
        state.set_control_attr(self.remove_button, "aria-label", "Remove " + (w["what"] or "this work"))
        for b in (self.what_box, self.cost_box, self.help_box, self.homes_box, self.mine_box):
            b.set_event_handler("change", self._changed)

    def _changed(self, **event_args):
        self.item.update(what=self.what_box.text or "", cost=self.cost_box.text or "", help=self.help_box.text or "", homes=self.homes_box.text or "", mine=bool(self.mine_box.checked))
        self.parent.raise_event("x-edit")

    @handle("remove_button", "click")
    def remove_button_click(self, **event_args):
        self.parent.raise_event("x-remove", key=self.item["key"])
