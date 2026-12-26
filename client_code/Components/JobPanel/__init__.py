import anvil.server
from anvil import *

from ._anvil_designer import JobPanelTemplate
from ... import gl, state

KINDS = {"plumber": ("name", "phone", "note"), "quote": ("name", "amount", "date", "note"), "visit": ("date", "name", "note"), "note": ("note",), "bill": ("name", "amount", "date", "cat", "file")}
ICON = {"plumber": "user", "quote": "coins", "visit": "calendar", "note": "edit"}


class JobPanel(JobPanelTemplate):
    """Dialogs/TaskView (owner only): the job behind a tenant's request: who comes, quotes, visits, notes, bills. A bill becomes a line in the
    ledger with its receipt (Planner.job_bill). load(task) fetches it; .changed tells the dialog, .bills how many bills there are."""

    def __init__(self, **properties):
        self._k, self._items, self.bills, self._people, self.changed, self._kind = {}, [], [], [], False, ""
        super().__init__(**properties)
        for kind in KINDS:
            b = getattr(self, "b_" + kind)
            b.tag = kind
            b.set_event_handler("click", self._open)
        self.lines_panel.add_event_handler("x-remove", self._remove)
        self.receipts.add_event_handler("x-use", self._read)
        self.cat_box.items = [("Repair", "repairs"), ("Improvement (claimed over years)", "capital")]
        state.set_control_attr(self.date_box, "type", "date")
        state.set_control_attr(self.amount_box, "inputmode", "decimal")
        state.set_control_attr(self.phone_box, "type", "tel")
        state.set_control_attr(self.name_box, "maxlength", 60)
        state.set_control_attr(self.note_box, "maxlength", 600)
        self.form_part.visible = False

    def load(self, task):
        self._k = task
        r = state.call("get_job", task["id"])
        self.visible = bool(r) and r["ready"]
        if self.visible:
            self._items, self.bills, self._people = r["items"], r["bills"], r["people"]
            self._draw()

    def _draw(self):
        rows = []
        for x in self._items:
            k = x["kind"]
            title = {"plumber": x["name"], "quote": "Quote from " + x["name"], "visit": "Visit on " + gl.fmt_date(x["date"]) if x["date"] else "Visit", "note": x["note"]}[k]
            bits = [x["name"] if k == "visit" else "", gl.fmt_date(x["date"]) if x["date"] and k == "quote" else "", x["note"] if k != "note" else "Noted " + gl.fmt_date(x["at"][:10], "dm")]
            rows.append((x["date"] or x["at"][:10], {"id": x["id"], "icon": ICON[k], "title": title, "sub": ", ".join([b for b in bits if b]), "tel": x["phone"],
                                                     "amount": gl.money(x["amount"], cents=True) if x["amount"] else "", "removable": True}))
        for e in self.bills:
            n = len(e.get("receipts") or [])
            rows.append((e["date"], {"id": e["id"], "icon": "receipt", "title": "Bill" + (": " + e["memo"].split(", ")[-1] if ", " in (e["memo"] or "") else ""), "tel": "", "amount": gl.money(e["amount"], cents=True),
                                     "sub": gl.fmt_date(e["date"]) + ", in your ledger" + (", with its receipt" if n else ", no receipt yet"), "removable": False}))
        rows.sort(key=lambda r: r[0])
        self.lines_panel.items = [r for _, r in rows]
        quotes, total = [x["amount"] for x in self._items if x["kind"] == "quote"], sum(e["amount"] for e in self.bills)
        text = ""
        if total:
            text = "Cost so far: " + gl.money(total, cents=True)
            if quotes:
                text += ", quoted " + (gl.money(min(quotes), cents=True) + (" to " + gl.money(max(quotes), cents=True) if len(quotes) > 1 else ""))
        elif len(quotes) > 1:
            text = "Quotes from %s to %s" % (gl.money(min(quotes), cents=True), gl.money(max(quotes), cents=True))
        self.dom_nodes["sum"].textContent = text

    def _open(self, sender, **event_args):
        kind = sender.tag
        self._kind = kind
        fields = KINDS[kind]
        if kind == "bill" and not gl.data():
            gl.load()  # the record was opened by its address: the receipt reader needs the categories
        for name, box in (("name", self.name_field), ("phone", self.phone_field), ("amount", self.amount_field), ("date", self.date_field), ("cat", self.cat_field), ("note", self.note_field), ("file", self.file_field)):
            box.visible = name in fields
        last = next((x for x in reversed(self._items) if x["kind"] == "plumber"), {})
        self.people_field.visible = kind == "plumber" and bool(self._people)
        self.people_box.items = [("Choose", "")] + [("%s (%s)" % (p["name"], state.plural(p["times"], "job")), p["name"]) for p in self._people]
        self.people_box.selected_value = ""
        self.name_box.text = last.get("name", "") if kind in ("quote", "visit", "bill") else ""
        self.phone_box.text = self.amount_box.text = self.note_box.text = ""
        self.date_box.text = gl.today()
        self.cat_box.selected_value = "repairs"
        self.receipts.clear()
        self.error_label.visible = False
        self.save_button.text = "Add the bill to the ledger" if kind == "bill" else "Add"
        self.form_part.visible = True
        for k in KINDS:
            state.set_control_attr(getattr(self, "b_" + k), "aria-pressed", "true" if k == kind else "false")
        state.focus(self.note_box if kind == "note" else self.date_box if kind == "visit" else self.name_box)

    @handle("people_box", "change")
    def people_box_change(self, **event_args):
        p = next((x for x in self._people if x["name"] == self.people_box.selected_value), None)
        if p:
            self.name_box.text, self.phone_box.text = p["name"], p["phone"]

    def _read(self, values, **event_args):
        if "amount" in values:
            self.amount_box.text = "%.2f" % values["amount"]
        if "date" in values:
            self.date_box.text = values["date"]
        if "memo" in values and not (self.name_box.text or "").strip():
            self.name_box.text = values["memo"]

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self._shut()

    def _shut(self):
        self.receipts.clear()
        self.form_part.visible = False
        for k in KINDS:
            state.set_control_attr(getattr(self, "b_" + k), "aria-pressed", "false")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self.save_button.enabled = False
        self.error_label.visible = False
        try:
            if self._kind == "bill":
                r = anvil.server.call("job_bill", self._k["id"], self.amount_box.text, self.date_box.text or None, self.name_box.text or "", self.cat_box.selected_value, self.receipts.take())
            else:
                f = KINDS[self._kind]
                r = anvil.server.call("job_add", self._k["id"], {"kind": self._kind, "name": self.name_box.text if "name" in f else "", "phone": self.phone_box.text if "phone" in f else "",
                                                               "amount": self.amount_box.text if "amount" in f else None, "date": self.date_box.text if "date" in f else None, "note": self.note_box.text if "note" in f else ""})
        finally:
            self.save_button.enabled = True
        if not r.get("ok"):
            self.error_label.text, self.error_label.visible = r.get("error") or "That didn't work.", True
            return
        self.changed = True
        if self._kind == "bill":
            if r.get("problem"):
                state.toast("The bill is in the ledger, but not its picture: " + r["problem"], "error")
            else:
                state.toast("The bill is in your ledger", "ok")
            self.bills = self.bills + [r["entry"]]
        else:
            self._items = r["items"]
        self._shut()
        self._draw()

    def _remove(self, id, **event_args):
        r = state.call("job_remove", self._k["id"], id)
        if r:
            self._items = r["items"]
            self._draw()

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        k = self._k
        p = gl.prop(k.get("property_id")) if gl.data() else None
        where = ((p or {}).get("address") or k.get("where") or "")
        text = "\n".join([x for x in (k["title"], k.get("details") or "", ("Where: " + where) if where else "", "Urgent" if k.get("priority") == "urgent" else "",
                                      "Could you tell me when you could come and what it would cost? Thank you.") if x])
        gl.copy_text(text, "Copied, without your tenant's name or contact")
