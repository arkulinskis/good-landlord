from anvil import *

from ._anvil_designer import BookLinkTemplate
from ... import gl, state


class BookLink(BookLinkTemplate):
    """Components/PackPanel: one accountant link. item = {id, year, who, token, created, ended, last_opened, opens}. Raises x-end (link=)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x, d = self.item, self.dom_nodes
        d["who"].textContent = x["year"] + (", for " + x["who"] if x["who"] else "")
        d["sub"].textContent = "Ended" if x["ended"] else ("Opened %s, last %s" % (state.plural(x["opens"], "time"), gl.ago(x["last_opened"])) if x["opens"] else "Not opened yet")
        self.copy_button.visible = self.end_button.visible = not x["ended"]
        d["open"].hidden = bool(x["ended"])
        if not x["ended"]:
            d["open"].setAttribute("href", gl.page_link("books", x["token"]))

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        gl.copy_text(gl.page_link("books", self.item["token"]), "Link copied")

    @handle("end_button", "click")
    def end_button_click(self, **event_args):
        self.parent.raise_event("x-end", link=self.item)
