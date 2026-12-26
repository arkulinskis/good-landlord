from anvil import *

from ._anvil_designer import RoomRowTemplate
from ... import state
from ...Components.PhotoPicker import PhotoPicker

CONDITIONS = ["Good", "Worn", "Damaged", "Missing"]
# What to point the camera at, room by room (the words of DEFAULT_ROOMS in Dialogs/ConditionReport).
TIPS = {"entry": "The door and its lock, the floor just inside", "kitchen": "Counter and sink, the stove, inside one cupboard", "living room": "Each wall once, then the floor",
        "bedroom": "Each wall once, the floor, inside the closet", "bathroom": "Around the tub and tiles, the ceiling, under the sink", "windows": "One photo of each window, open and closed",
        "appliances": "Inside the fridge and the oven, the labels", "floors": "Anything already scratched or stained, close up", "smoke": "Each alarm, with the date on its back",
        "keys": "All the keys together, then the meter numbers"}


class RoomRow(RoomRowTemplate):
    """Condition report dialog: one room to fill in (name, Good / Worn / Damaged / Missing, note, photos). Edits go straight
    into self.item (the dialog reads its list back; item['picker'] is the room's PhotoPicker). Remove raises x-remove (key=item['key']) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r = self.item
        self.name_box.text = r.get("name") or ""
        self.cond_box.items = CONDITIONS
        self.cond_box.selected_value = r.get("condition") if r.get("condition") in CONDITIONS else "Good"
        self.note_box.text = r.get("note") or ""
        state.set_control_attr(self.name_box, "maxlength", 40)
        state.set_control_attr(self.note_box, "maxlength", 300)
        state.set_control_attr(self.cond_box, "aria-label", "Condition of " + (r.get("name") or "this room"))
        state.set_control_attr(self.remove_button, "aria-label", "Remove " + (r.get("name") or "this room"))
        self.photo_part.visible = bool(r.get("photos_on"))
        if r.get("photos_on"):
            if r.get("picker") is None:
                r["picker"] = PhotoPicker()
            self.photos_slot.add_component(r["picker"])
        tip = next((t for k, t in TIPS.items() if (r.get("name") or "").lower().startswith(k)), "")
        self.dom_nodes["tip"].textContent = tip
        self.dom_nodes["tip"].hidden = not (tip and r.get("photos_on"))

    @handle("name_box", "change")
    def name_box_change(self, **event_args):
        self.item["name"] = self.name_box.text

    @handle("cond_box", "change")
    def cond_box_change(self, **event_args):
        self.item["condition"] = self.cond_box.selected_value

    @handle("note_box", "change")
    def note_box_change(self, **event_args):
        self.item["note"] = self.note_box.text

    @handle("remove_button", "click")
    def remove_button_click(self, **event_args):
        if self.parent:
            self.parent.raise_event("x-remove", key=self.item.get("key"))
