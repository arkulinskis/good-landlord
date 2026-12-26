import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import ReceiptReaderTemplate
from ... import gl, receipt_read, state


class ReceiptReader(ReceiptReaderTemplate):
    """Reads a receipt's photo on this device (gl-ocr.js) and shows what it found beside the picture (receipt_read.py). Nothing is filled in
    before "Use these"; every line can be unticked; unsure ones say so. show(blob, preview) offers it, hide() ends it. Raises x-use(values)."""

    def __init__(self, **properties):
        self._blob, self._run = None, 0
        self._found: dict = {}
        super().__init__(**properties)
        self.hide()

    def show(self, blob, preview):
        self._run += 1
        self._blob = blob
        self.visible = True
        self.start_part.visible, self.found_part.visible = True, False
        self.dom_nodes["step"].textContent = ""
        self.dom_nodes["hint"].textContent = "Amount, date and shop. The photo stays on this device" + ("." if state.store_get("ocr.ready", None) else "; the reader is about 8 MB the first time.")
        self.dom_nodes["pic"].src = preview
        self.dom_nodes["pic_link"].href = preview

    def hide(self):
        self._run += 1
        self._blob = None
        self.visible = False

    def _step(self, name, share=0):
        self.dom_nodes["step"].textContent = {"load": "Getting the reader ready", "read": "Reading %d%%" % round(share * 100), "turn": "Turning the photo the right way up"}.get(str(name), "")

    @handle("read_button", "click")
    def read_button_click(self, **event_args):
        self.start_part.visible = False
        run = self._run
        try:
            with anvil.server.no_loading_indicator:
                r = window.GLOcr.read(self._blob, anvil.js.report_exceptions(self._step))
        except Exception as e:
            if run == self._run:
                self.start_part.visible = True
                text = str(e)
                self.dom_nodes["step"].textContent = ("The reader couldn't be loaded. Check your connection, or type the amounts." if "load" in text else
                                                      "This one is too hard to read. A flat, well-lit photo works best; or type the amounts.")
            return
        if run != self._run:
            return  # the photo was removed while it was being read
        state.store_set("ocr.ready", True)
        self.dom_nodes["step"].textContent = ""
        self._show(receipt_read.read(str(r.text), gl.today(), gl.region()), int(r.sure))

    def _show(self, f, sure):
        d = self.dom_nodes
        self._found = f
        cats = dict((c["id"], c) for c in gl.data()["categories"])
        if f["total"] is None and not f["date"]:
            self.start_part.visible = True
            d["step"].textContent = "No amount or date found. A flat, well-lit photo works best; or type them."
            return
        self.found_part.visible = True
        self.amount_line.visible = f["total"] is not None
        self.amount_ok.checked = f["total"] is not None
        d["amount"].textContent = "%.2f" % (f["total"] or 0)
        d["amount_why"].textContent = "adds up with the taxes" if f["sure"] else "check it against the photo"
        d["amount_why"].className = "small " + ("muted" if f["sure"] else "rr-warn")
        two = len(f["dates"]) > 1
        self.date_line.visible = self.date_ok.checked = bool(f["date"])
        d["date"].hidden, self.date_box.visible = two, two
        d["date"].textContent = gl.fmt_date(f["date"]) if f["date"] else ""
        self.date_box.items = [(gl.fmt_date(x), x) for x in f["dates"]]
        self.date_box.selected_value = f["date"] or None
        state.set_control_attr(self.date_box, "aria-label", "Which date")
        d["date_why"].textContent = "it can be read two ways" if two else ""
        d["date_why"].className = "small rr-warn"
        self.shop_line.visible = self.shop_ok.checked = bool(f["shop"])
        d["shop"].textContent = f["shop"]
        self.cat_line.visible = self.cat_ok.checked = f["category"] in cats
        d["cat"].textContent = (cats.get(f["category"]) or {}).get("label") or ""
        mine = (gl.data().get("prefs") or {}).get("currency") or "CAD"
        self.cur_note.visible = bool(f["currency"]) and f["currency"] != mine
        d["cur"].textContent = "The receipt looks like %s and your ledger is in %s: change the amount yourself." % (f["currency"], mine)
        if self.cur_note.visible:
            self.amount_ok.checked = False
        state.focus(self.use_button)

    @handle("use_button", "click")
    def use_button_click(self, **event_args):
        f, out = self._found, {}
        if self.amount_line.visible and self.amount_ok.checked:
            out["amount"] = f["total"]
        if self.date_line.visible and self.date_ok.checked:
            out["date"] = self.date_box.selected_value if len(f["dates"]) > 1 else f["date"]
        if self.shop_line.visible and self.shop_ok.checked:
            out["memo"] = f["shop"]
        if self.cat_line.visible and self.cat_ok.checked:
            out["category"] = f["category"]
        self.found_part.visible = False
        self.raise_event("x-use", values=out)

    @handle("skip_button", "click")
    def skip_button_click(self, **event_args):
        self.hide()
