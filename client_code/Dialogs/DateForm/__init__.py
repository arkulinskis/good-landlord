from anvil import *

from ._anvil_designer import DateFormTemplate
from ... import gl, state

EVERY = [("Once", 0), ("Every month", 1), ("Every 3 months", 3), ("Every 6 months", 6), ("Every year", 12), ("Every 2 years", 24), ("Every 5 years", 60)]
TITLES = {"insurance": "Insurance renews", "inspection": "Look over the building", "safety": "Test the smoke and CO alarms", "permit": "Renew the permit"}


class DateForm(DateFormTemplate):
    """A date for one building (insurance, inspection, alarms, permit): add, change, done (the next one is set), remove. Closes with True when saved."""

    def __init__(self, date=None, property_id=None, **properties):
        super().__init__(**properties)
        x = date or {}
        self._x = x
        self.title_label.text = "Change a date" if x else "Add a date"
        state.heading(self.title_label, 2)
        self.prop_box.items = [(p["name"], p["id"]) for p in gl.active_props()]
        if x.get("property_id") or property_id:
            self.prop_box.selected_value = x.get("property_id") or property_id
        self.kind_box.items = [(label, key) for key, label in gl.DATE_KINDS]
        self.kind_box.selected_value = x.get("kind") or "insurance"
        self.every_box.items = EVERY
        self.every_box.selected_value = x.get("every", 12) if x.get("every", 12) in [v for _, v in EVERY] else 0
        self.what_box.text = x.get("title") or TITLES["insurance"]
        self.day_box.text = x.get("day") or ""
        self.note_box.text = x.get("note") or ""
        state.set_control_attr(self.day_box, "type", "date")
        state.set_control_attr(self.what_box, "maxlength", 80)
        state.set_control_attr(self.note_box, "maxlength", 200)
        self.done_button.visible = self.remove_button.visible = bool(x)
        self.done_button.text = "Done, set the next" if x.get("every") else "Done"

    @handle("kind_box", "change")
    def kind_box_change(self, **event_args):
        if (self.what_box.text or "").strip() in [""] + list(TITLES.values()):
            self.what_box.text = TITLES.get(self.kind_box.selected_value, "")

    def _do(self, fn, *args):
        if state.call(fn, *args):
            self.raise_event("x-close-alert", value=True)

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self._do("save_date", {"id": self._x.get("id"), "property_id": self.prop_box.selected_value, "kind": self.kind_box.selected_value, "title": self.what_box.text,
                               "day": self.day_box.text, "every": self.every_box.selected_value, "note": self.note_box.text})

    @handle("done_button", "click")
    def done_button_click(self, **event_args):
        self._do("settle_date", self._x["id"], self._x["day"])

    @handle("remove_button", "click")
    def remove_button_click(self, **event_args):
        if confirm("It leaves the timeline for good.", title="Remove this date?", buttons=[("Cancel", False), ("Remove", True)], role="app-dialog"):
            self._do("settle_date", self._x["id"], self._x["day"], True)

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
