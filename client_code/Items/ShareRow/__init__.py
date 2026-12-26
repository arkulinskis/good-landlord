from anvil import *

from ._anvil_designer import ShareRowTemplate
from ... import state


class ShareRow(ShareRowTemplate):
    """Dialogs/SplitCost: one share. item = {key, label, weight (text), unit}; typing goes into self.item and raises x-edit; show() puts the result in."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x = self.item
        self.label_box.text, self.weight_box.text = x["label"], x["weight"]
        self.weight_box.visible = bool(x["unit"])
        self.weight_box.placeholder = x["unit"]
        state.set_control_attr(self.label_box, "maxlength", 60)
        state.set_control_attr(self.label_box, "aria-label", "Who pays")
        state.set_control_attr(self.weight_box, "inputmode", "decimal")
        state.set_control_attr(self.weight_box, "aria-label", "%s for %s" % (x["unit"] or "share", x["label"] or "this share"))
        state.set_control_attr(self.remove_button, "aria-label", "Remove " + (x["label"] or "this share"))

    def show(self, amount, maths):
        self.dom_nodes["amount"].textContent, self.dom_nodes["maths"].textContent = amount, maths

    @handle("label_box", "change")
    def label_box_change(self, **event_args):
        self.item["label"] = self.label_box.text or ""

    @handle("weight_box", "change")
    def weight_box_change(self, **event_args):
        self.item["weight"] = self.weight_box.text or ""
        self.parent.raise_event("x-edit")

    @handle("remove_button", "click")
    def remove_button_click(self, **event_args):
        self.parent.raise_event("x-remove", key=self.item["key"])
