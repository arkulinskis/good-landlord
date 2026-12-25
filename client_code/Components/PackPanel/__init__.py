import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import PackPanelTemplate
from ... import gl, lifetime, pack, state


class PackPanel(PackPanelTemplate):
    """Money -> Taxes: is the year ready for the accountant (checklist, free), and the pack itself (.zip with a summary per
    property, tables and receipts; part of lifetime access)."""

    def __init__(self, **properties):
        self._year = ""
        super().__init__(**properties)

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
