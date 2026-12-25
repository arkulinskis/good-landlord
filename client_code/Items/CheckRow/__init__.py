from anvil import *

from ._anvil_designer import CheckRowTemplate


class CheckRow(CheckRowTemplate):
    """One line of the year-end checklist. item = {ok, t, s, go} (pack.checks)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        c, d = self.item, self.dom_nodes
        d["row"].className = "pk-row ok" if c["ok"] else "pk-row"
        d["icon"].className = "ic ic-" + ("check" if c["ok"] else "info")
        d["t"].textContent = c["t"]
        d["s"].textContent = c["s"]
        d["go"].hidden = c["ok"]
        d["go"].setAttribute("href", c["go"])
        d["go"].setAttribute("aria-label", "Fix: " + c["t"])
