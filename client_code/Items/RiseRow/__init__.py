from anvil import *

from ._anvil_designer import RiseRowTemplate


class RiseRow(RiseRowTemplate):
    """Pages/Increase: one line of the sum. item = {label, why, amount (text), left, width (% of the bar), cls}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r, d = self.item, self.dom_nodes
        d["row"].className = "ri-row " + r["cls"]
        d["label"].textContent, d["why"].textContent, d["amount"].textContent = r["label"], r["why"], r["amount"]
        d["bar"].style.left, d["bar"].style.width = "%.2f%%" % r["left"], "%.2f%%" % r["width"]
