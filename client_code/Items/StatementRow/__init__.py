from anvil import *

from ._anvil_designer import StatementRowTemplate
from ... import gl, state


class StatementRow(StatementRowTemplate):
    """One line of a bank statement (Components/ImportPanel). item = a statement.sort() suggestion + {i, touched}.
    The choice boxes are made only when the line needs an answer or "Change" is pressed. Raises x-set (line, change)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x, d = self.item, self.dom_nodes
        d["date"].textContent = gl.fmt_date(x["date"], "dm")
        d["text"].textContent = x["text"]
        d["amt"].textContent = gl.signed(x["amount"], cents=True)
        d["amt"].className = "amt num" + (" gl-pos" if x["amount"] > 0 else "")
        d["row"].className = "im-row " + x["group"]
        d["what"].textContent = self._what()
        d["why"].textContent = x["why"]
        self.change_button.visible = x["group"] in ("ready", "out")
        self.keep_button.visible = x["group"] == "have"
        self.form_part.visible = False
        if x["group"] == "ask":
            self._open()

    def _what(self):
        x = self.item
        if x["group"] == "out" or x["category"] == "skip":
            return "Left out"
        if not x["category"]:
            return ""
        t = gl.tenancy(x["tenancy_id"]) if x["tenancy_id"] else None
        p = gl.prop(x["property_id"])
        if t:
            ps = x.get("parts") or []
            when = " and ".join(["%s (%s)" % (gl.month_name(ym), gl.money(v, cents=v % 1 > 0)) for ym, v in ps]) if ps else gl.month_name(x["rent_month"]) if x["rent_month"] else ""
            return "Rent, " + t["tenant_name"] + (", " + when if when else "")
        return gl.category(x["category"])["label"] + (", " + p["name"] if p else "")

    def _open(self):
        x = self.item
        cats = [(c["label"] + (" (capital)" if c.get("claim") == "capital" else ""), c["id"]) for c in gl.data()["categories"] if c["kind"] == x["kind"] and c["id"] != "rent"]
        if x["kind"] == "income":
            cats = [("Rent: " + t["tenant_name"], "t:" + t["id"]) for t in gl.data()["tenancies"] if t["status"] == "active"] + cats
        self.cat_box.items = [("What is it?", "")] + cats + [("Leave it out", "skip")]
        now = "t:" + x["tenancy_id"] if x["tenancy_id"] else x["category"]
        self.cat_box.selected_value = now if now in [v for _, v in self.cat_box.items] else ""
        self.prop_box.items = [("Which property?", "")] + [(p["name"], p["id"]) for p in gl.active_props()]
        self.prop_box.selected_value = x["property_id"] if x["property_id"] in [p["id"] for p in gl.active_props()] else ""
        state.set_control_attr(self.cat_box, "aria-label", "What is " + x["text"])
        state.set_control_attr(self.prop_box, "aria-label", "Property for " + x["text"])
        self.form_part.visible = True
        self.prop_box.visible = not str(self.cat_box.selected_value or "").startswith("t:") and self.cat_box.selected_value != "skip"

    def _changed(self):
        cat, x = self.cat_box.selected_value or "", self.item
        if cat == "skip":
            return self._send({"group": "out", "category": "skip", "why": "Left out by you"})
        if cat.startswith("t:"):
            t = gl.tenancy(cat[2:])
            month = x["date"][:7]
            if gl.rent_state(t, month)["state"] == "paid" or int(x["date"][8:10]) >= 25:
                nxt = gl.add_months(x["date"][:8] + "01", 1)[:7]
                month = nxt if gl.rent_state(t, nxt)["state"] != "paid" else month
            return self._send({"group": "ready", "category": "rent", "tenancy_id": t["id"], "property_id": t["property_id"], "rent_month": month, "why": "Sorted by you"})
        self.prop_box.visible = True
        if cat and self.prop_box.selected_value:
            self._send({"group": "ready", "category": cat, "property_id": self.prop_box.selected_value, "tenancy_id": None, "rent_month": None, "parts": None, "why": "Sorted by you"})

    def _send(self, change):
        self.parent.raise_event("x-set", line=self.item, change=change)

    @handle("cat_box", "change")
    def cat_box_change(self, **event_args):
        self._changed()

    @handle("prop_box", "change")
    def prop_box_change(self, **event_args):
        self._changed()

    @handle("change_button", "click")
    def change_button_click(self, **event_args):
        self.change_button.visible = False
        self._open()

    @handle("keep_button", "click")
    def keep_button_click(self, **event_args):
        """Not the same payment after all: sort it like a new line."""
        self._send({"group": "ask", "group0": "ask", "why": "", "tenancy_id": None, "rent_month": None, "parts": None})
