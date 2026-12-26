import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import PackPanelTemplate
from ... import gl, lifetime, pack, state


class PackPanel(PackPanelTemplate):
    """Money -> Taxes: is the year ready for the accountant (checklist, free), and the pack itself (.zip with a summary per
    property, tables and receipts; part of lifetime access), and the read-only link for the accountant (Pages/Books; making one is part of it too)."""

    def __init__(self, **properties):
        self._year = ""
        super().__init__(**properties)
        self.links_panel.add_event_handler("x-end", self._end)
        state.set_control_attr(self.who_box, "maxlength", 60)
        state.set_control_attr(self.who_box, "aria-label", "Your accountant's name")

    def load(self, year):
        self._year = year
        rows = pack.checks(year)
        ok = len([r for r in rows if r["ok"]])
        d = self.dom_nodes
        d["title"].textContent = "Ready for your accountant?"
        d["score"].textContent = "%d of %d done for %s" % (ok, len(rows), year)
        self.checks_panel.items = sorted(rows, key=lambda r: r["ok"])
        n = len(pack.receipts(year))
        d["inside"].textContent = "A printable summary for each property, every transaction, rent by tenant, mortgage interest, purchase costs and improvements" + \
            (", and your " + state.plural(n, "receipt") + "." if n else ". Receipts you add go in too.")
        self.price_note.visible = lifetime.gate_on() and not lifetime.unlocked()
        self.zip_button.text = "Download the " + year + " pack"
        self.link_part.visible = gl.plan()["ready"]
        self.link_button.text = "Make a link for " + year
        links = gl.plan()["links"]
        self.links_panel.items = [x for x in links if not x["ended"]] + [x for x in links if x["ended"]][:3]

    @handle("link_button", "click")
    def link_button_click(self, **event_args):
        if not lifetime.gate("The accountant link"):
            return
        self.link_button.enabled = False
        try:
            r = anvil.server.call("make_accountant_link", self._year, self.who_box.text or "")
        finally:
            self.link_button.enabled = True
        if r.get("locked"):
            lifetime.offer("The accountant link")
            return
        if not r.get("ok"):
            state.toast(r.get("error") or "That didn't work.", "error")
            return
        gl.plan()["links"].insert(0, r["link"])
        self.who_box.text = ""
        self.load(self._year)
        gl.copy_text(gl.page_link("books", r["link"]["token"]), "Link made and copied. Send it to your accountant.")

    def _end(self, link, **event_args):
        if confirm("Whoever has it sees a closed page from now on.", title="End this link?", buttons=[("Cancel", False), ("End it", True)], role="app-dialog") and state.call("end_accountant_link", link["id"]):
            for x in gl.plan()["links"]:
                if x["id"] == link["id"]:
                    x.update(ended=True, token="")
            self.load(self._year)

    @handle("zip_button", "click")
    def zip_button_click(self, **event_args):
        if not lifetime.gate("The accountant pack"):
            return
        year = self._year
        self.zip_button.enabled = False
        try:
            r = anvil.server.call("pack_files", [])
            if not r.get("ok"):
                lifetime.offer("The accountant pack")
                return
            self.zip_button.text = "Putting it together"
            items = [{"name": n, "text": t} for n, t in pack.files(year)]
            todo = pack.receipts(year)
            names, missing = dict(todo), 0
            for k in range(0, len(todo), 6):
                self.zip_button.text = "Receipts %d of %d" % (min(k + 6, len(todo)), len(todo))
                part = [i for i, _ in todo[k:k + 6]]
                got = anvil.server.call("pack_files", part)
                if not got.get("ok"):
                    state.toast(got.get("error") or "The receipts couldn't be read.", "error")
                    return
                missing += len(part) - len(got["files"])
                for f in got["files"]:
                    items.append({"name": names[f["id"]], "blob": anvil.js.new(window.Blob, [f["file"].get_bytes()])})
            window.GLBooks.zip(items, "rental-year-" + year + ".zip")
            if missing:
                state.toast(state.plural(missing, "receipt") + " couldn't be found and " + ("is" if missing == 1 else "are") + " not in the pack.", "error")
            else:
                state.toast("Your " + year + " pack is downloading", "ok")
        finally:
            self.zip_button.enabled = True
            self.zip_button.text = "Download the " + year + " pack"
