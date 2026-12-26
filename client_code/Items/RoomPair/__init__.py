from anvil import *

from ._anvil_designer import RoomPairTemplate


class RoomPair(RoomPairTemplate):
    """Dialogs/ReportView: one room's photos, with the move-in ones on the left in a move-out report. item = {room, before (list or None), after, before_cond, after_cond}"""

    def __init__(self, **properties):
        super().__init__(**properties)
        x, d = self.item, self.dom_nodes
        both = x["before"] is not None
        d["room"].textContent = x["room"]
        d["row"].classList.toggle("both", both)
        self.before_part.visible = both
        d["b_h"].textContent = "Moving in" + (": " + x["before_cond"] if x["before_cond"] else "")
        d["a_h"].textContent = ("Moving out" if both else "Condition") + (": " + x["after_cond"] if x["after_cond"] else "")
        self.before_panel.items, self.after_panel.items = x["before"] or [], x["after"]
        d["b_none"].hidden = not both or bool(x["before"])
        d["a_none"].hidden = bool(x["after"])
