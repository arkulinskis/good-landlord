import anvil.js
import anvil.media
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import ReceiptsTemplate
from ... import gl, state

MAX = 4


class Receipts(ReceiptsTemplate):
    """Receipts of one ledger entry inside EntryForm: photos or PDFs. Saved ones open on click; new ones wait here until
    send(entry_id) (the entry must exist first). A new photo can be read on the device (Components/ReceiptReader): x-use(values) passes on what
    the owner ticked. can_read=False leaves the reader out."""

    def __init__(self, **properties):
        self._saved, self._new, self.changed, self.can_read = [], [], False, True
        super().__init__(**properties)
        self.list_panel.add_event_handler("x-open", self._open)
        self.list_panel.add_event_handler("x-remove", self._remove)
        self.reader.add_event_handler("x-use", self._use)
        self.dom_nodes["status"].setAttribute("role", "status")

    def _use(self, values, **event_args):
        self.raise_event("x-use", values=values)

    @property
    def waiting(self):
        return len(self._new)

    def take(self):
        """The first waiting file as an Anvil Media object (Components/JobPanel sends it with the bill), or None."""
        return anvil.js.to_media(self._new[0]["file"]) if self._new else None

    def clear(self):
        self._new = []
        self.reader.hide()
        self._draw()

    def load(self, receipts):
        self._saved = list(receipts or [])
        self._draw()

    def _draw(self):
        self.visible = gl.books()["ready"]
        self.list_panel.items = [dict(r, new=False) for r in self._saved] + [{"id": str(i), "name": f["name"], "new": True} for i, f in enumerate(self._new)]
        self.add_button.visible = len(self._saved) + len(self._new) < MAX
        self.dom_nodes["hint"].hidden = bool(self._saved or self._new)

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        self.dom_nodes["status"].textContent = ""
        r = window.GLBooks.pickReceipt()
        if not r:
            return
        if r.get("error"):
            self.dom_nodes["status"].textContent = str(r.get("error"))
            return
        self._new.append({"file": r.file, "name": str(r.name)})
        self._draw()
        if self.can_read and str(r.type).startswith("image/"):
            self.reader.show(r.file, str(r.preview))

    def _remove(self, receipt, **event_args):
        if receipt["new"]:
            self._new.pop(int(receipt["id"]))
            self.reader.hide()
        elif confirm("The file is deleted for good.", title="Remove this receipt?", buttons=[("Cancel", False), ("Remove", True)], role="app-dialog"):
            if state.call("delete_receipt", receipt["id"]):
                self._saved = [r for r in self._saved if r["id"] != receipt["id"]]
                self.changed = True
        self._draw()

    def _open(self, receipt, **event_args):
        if receipt["new"]:
            return
        m = anvil.server.call("get_receipt", receipt["id"])
        if m is None:
            state.toast("That receipt is gone.", "error")
            return
        if (m.content_type or "").startswith("image/"):
            if alert(Image(source=m, height="520", display_mode="shrink_to_fit"), title=receipt["name"], large=True, role="app-dialog",
                     buttons=[("Download", "download"), ("Close", None)]) == "download":
                anvil.media.download(m)
        else:
            anvil.media.download(m)

    def send(self, entry_id):
        """Upload the waiting files. Returns "" or what went wrong (files that got through are not sent again)."""
        while self._new:
            self.dom_nodes["status"].textContent = "Uploading " + self._new[0]["name"]
            r = anvil.server.call("add_receipt", entry_id, anvil.js.to_media(self._new[0]["file"]))
            if not r.get("ok"):
                self.dom_nodes["status"].textContent = ""
                self._draw()
                return r.get("error") or "The receipt couldn't be saved."
            self._saved.append(r["receipt"])
            self._new.pop(0)
            self.changed = True
        self.dom_nodes["status"].textContent = ""
        self._draw()
        return ""
