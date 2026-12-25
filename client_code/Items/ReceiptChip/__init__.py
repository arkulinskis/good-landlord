from anvil import *

from ._anvil_designer import ReceiptChipTemplate


class ReceiptChip(ReceiptChipTemplate):
    """One receipt on a ledger entry: open it, remove it. item = {id, name, new}"""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.dom_nodes["name"].textContent = self.item["name"]
        self.dom_nodes["open"].disabled = self.item["new"]
        self.dom_nodes["rm"].setAttribute("aria-label", "Remove " + self.item["name"])

    def open_click(self, event):
        self.parent.raise_event("x-open", receipt=self.item)

    def rm_click(self, event):
        self.parent.raise_event("x-remove", receipt=self.item)
