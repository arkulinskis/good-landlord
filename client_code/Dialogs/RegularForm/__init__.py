import anvil.server
from anvil import *

from ._anvil_designer import RegularFormTemplate
from ... import gl, state


class RegularForm(RegularFormTemplate):
    """Add or edit a regular cost (save_regular). idea: one spotted in the ledger, to start from."""

    def __init__(self, cost=None, idea=None, **properties):
        super().__init__(**properties)
        e = cost or idea or {}
        self._id = (cost or {}).get("id")
        self.title_label.text = "Edit regular cost" if cost else "A cost that comes back"
        state.heading(self.title_label, 2)
        props = gl.active_props()
        self.prop_box.items = [(p["name"], p["id"]) for p in props]
        self.prop_box.selected_value = e.get("property_id") if gl.prop(e.get("property_id")) in props else props[0]["id"]
        self.cat_box.items = [(c["label"], c["id"]) for c in gl.data()["categories"] if c["kind"] == "expense"]
        self.cat_box.selected_value = e.get("category") or "insurance"
        self.every_box.items = [(gl.every_text(n), n) for n in (1, 2, 3, 6, 12)]
        self.every_box.selected_value = e.get("every") or 1
        self.amount_box.text = "%.2f" % e["amount"] if e.get("amount") else ""
        self.memo_box.text = e.get("memo") or ""
        state.set_control_attr(self.amount_box, "inputmode", "decimal")
        state.set_control_attr(self.date_box, "type", "date")
        state.set_control_attr(self.memo_box, "maxlength", 120)
        self.date_box.text = (e.get("next_due") or gl.today())[:10]

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        self.error_label.visible = False
        self.save_button.enabled = False
        try:
            r = anvil.server.call("save_regular", {"id": self._id, "property_id": self.prop_box.selected_value, "category": self.cat_box.selected_value,
                                                   "amount": self.amount_box.text, "memo": self.memo_box.text, "every": self.every_box.selected_value,
                                                   "next_due": self.date_box.text})
        finally:
            self.save_button.enabled = True
        if r.get("ok"):
            self.raise_event("x-close-alert", value=r)
        else:
            self.error_label.text, self.error_label.visible = r["error"], True

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
