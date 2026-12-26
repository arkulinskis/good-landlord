from anvil import *

from ._anvil_designer import JobLineTemplate


class JobLine(JobLineTemplate):
    """Components/JobPanel: one line of a repair job. item = {id, icon, title, sub, amount (text), tel, removable}. Raises x-remove (id=)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x, d = self.item, self.dom_nodes
        d["icon"].className = "ic ic-" + x["icon"]
        d["title"].textContent, d["sub"].textContent, d["amount"].textContent = x["title"], x["sub"], x["amount"]
        d["sub"].hidden = not x["sub"]
        d["tel"].hidden = not x["tel"]
        d["tel"].textContent = x["tel"]
        d["tel"].setAttribute("href", "tel:" + "".join([c for c in x["tel"] if c.isdigit() or c == "+"]))
        d["rm"].hidden = not x["removable"]
        d["rm"].setAttribute("aria-label", "Remove " + x["title"])

    def rm_click(self, event):
        self.parent.raise_event("x-remove", id=self.item["id"])
