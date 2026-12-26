from anvil import *

from ._anvil_designer import SplitCostTemplate
from ... import gl, splitter, state


class SplitCost(SplitCostTemplate):
    """Share one bill between homes by a rule the building keeps (splitter.py): equal, shares, floor area or rent. The working is shown for every
    share and they add up to the cent. entry = {id, amount, memo, property_id, date}. It charges nobody. Closes with True when saved or removed."""

    def __init__(self, entry=None, **properties):
        super().__init__(**properties)
        self.e, self._n = entry or {}, 0
        self.title_label.text = "Split " + gl.money(self.e["amount"], cents=True)
        state.heading(self.title_label, 2)
        self.dom_nodes["what"].textContent = (self.e.get("memo") or "") + ", " + ((gl.prop(self.e["property_id"]) or {}).get("name") or "")
        self.mode_box.items = [(label, key) for key, label in splitter.MODES]
        self.rows_panel.add_event_handler("x-edit", self._calc)
        self.rows_panel.add_event_handler("x-remove", self._remove)
        kept = gl.plan()["split"].get(self.e["id"])
        rule = gl.plan()["rule"].get(self.e["property_id"])
        src = kept or rule
        self.mode = src["mode"] if src else "equal"
        self.mode_box.selected_value = self.mode
        self._rents = dict((_label(t), t["rent"] or 0) for t in self._tens())
        parts = [{"label": x["label"], "weight": x["weight"]} for x in src["parts"]] if src else [{"label": k, "weight": 1} for k in self._rents] or []
        while len(parts) < 2:
            parts.append({"label": "My own home" if not any(p["label"] == "My own home" for p in parts) else "", "weight": 1})
        self._typed = {self.mode: dict((p["label"], p["weight"]) for p in parts)}
        self._rows([p["label"] for p in parts], dict(enumerate(p["weight"] for p in parts)))
        self.rule_note.visible = bool(rule) and not kept
        self.drop_button.visible = bool(kept)
        self.old_note.visible = bool(kept) and abs(kept["amount"] - self.e["amount"]) >= 0.005

    def _tens(self):
        return [t for t in gl.data()["tenancies"] if t["property_id"] == self.e["property_id"] and t["status"] == "active"]

    def _rows(self, labels, weights):
        unit = splitter.UNIT[self.mode]
        rows = []
        for i, label in enumerate(labels):
            self._n += 1
            w = 1 if self.mode == "equal" else weights.get(i)
            rows.append({"key": self._n, "label": label, "weight": "" if w in (None, 0) else ("%.2f" % w).rstrip("0").rstrip("."), "unit": unit})
        self.rows_panel.items = rows
        self._calc()

    def _values(self):
        rows = self.rows_panel.items or []
        return rows, [1 if self.mode == "equal" else gl.num(r["weight"]) for r in rows]

    def _calc(self, **event_args):
        rows, ws = self._values()
        cents = splitter.shares(self.e["amount"], ws)
        maths = splitter.maths(self.e["amount"], ws, lambda v: gl.money(v, cents=True))
        for row, c, m in zip(self.rows_panel.get_components(), cents, maths):
            getattr(row, "show")(gl.money(c / 100.0, cents=True), m)
        d, off = self.dom_nodes, splitter.rounding(self.e["amount"], ws)
        good = sum(ws) > 0
        d["total"].textContent = ("Adds up to " + gl.money(sum(cents) / 100.0, cents=True)) if good else "Fill in the numbers to share by."
        d["left"].textContent = (state.plural(off, "cent") + " left after rounding down " + ("goes" if off == 1 else "go") + " to the largest remainder" + ("" if off == 1 else "s") + ".") if good and off else ""
        self.save_button.enabled = self.copy_button.enabled = good and len(rows) > 1

    @handle("mode_box", "change")
    def mode_box_change(self, **event_args):
        rows, ws = self._values()
        self._typed[self.mode] = dict((r["label"], w) for r, w in zip(rows, ws))
        self.mode = self.mode_box.selected_value
        old = self._typed.get(self.mode) or (self._rents if self.mode == "rent" else {})
        self._rows([r["label"] for r in rows], dict((i, old.get(r["label"]) or (1 if self.mode == "own" else 0)) for i, r in enumerate(rows)))

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        rows, ws = self._values()
        self._rows([r["label"] for r in rows] + [""], dict(list(enumerate(ws)) + [(len(rows), 1 if self.mode == "own" else 0)]))

    def _remove(self, key, **event_args):
        rows, ws = self._values()
        kept = [(r["label"], w) for r, w in zip(rows, ws) if r["key"] != key]
        self._rows([a for a, _ in kept], dict(enumerate(b for _, b in kept)))

    def _parts(self):
        rows, ws = self._values()
        cents = splitter.shares(self.e["amount"], ws)
        return [{"label": (r["label"] or "").strip(), "weight": w, "amount": c / 100.0} for r, w, c in zip(rows, ws, cents)]

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        rows, ws = self._values()
        maths = splitter.maths(self.e["amount"], ws, lambda v: gl.money(v, cents=True))
        gl.copy_text("%s, %s: %s\n%s" % (self.e.get("memo") or "Bill", gl.fmt_date(self.e["date"]), gl.money(self.e["amount"], cents=True),
                                         "\n".join("%s: %s (%s)" % (p["label"], gl.money(p["amount"], cents=True), m) for p, m in zip(self._parts(), maths))), "The split is copied")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        parts = self._parts()
        if any(not p["label"] for p in parts):
            self.error_label.text, self.error_label.visible = "Give every share a name.", True
            return
        if state.call("save_split", self.e["id"], self.mode, parts, bool(self.keep_box.checked)):
            state.toast("Split saved", "ok")
            self.raise_event("x-close-alert", value=True)

    @handle("drop_button", "click")
    def drop_button_click(self, **event_args):
        if state.call("drop_split", self.e["id"]):
            self.raise_event("x-close-alert", value=True)

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)


def _label(t):
    return t.get("unit") or gl.first_name(t["tenant_name"])
