import json

import anvil.js
from anvil import *
from anvil.js import window

from ._anvil_designer import ImportPanelTemplate
from ... import gl, state, statement

GROUPS = ["ask", "ready", "have", "out"]
PAGE = 40


class ImportPanel(ImportPanelTemplate):
    """Money -> Import: a bank's CSV / OFX file, read in the browser (statement.py), sorted, checked by the landlord,
    then saved as ledger entries (import_lines, 40 at a time). Rent goes to the right tenant's record too.
    load() starts over; raises x-saved after new entries were written."""

    def __init__(self, **properties):
        self._items, self._raw, self._name, self._show, self._tab = [], "", "", PAGE, "ask"
        self._order, self._flip, self._example = None, None, False
        super().__init__(**properties)
        self.rows_panel.add_event_handler("x-set", self._set)
        window.GLBooks.dropZone(self.dom_nodes["drop"], anvil.js.report_exceptions(self._got))
        state.live(self.error_label, urgent=True)
        self._stage("start")

    def load(self):
        self.off_note.visible = not gl.books()["ready"]
        self.start_part.visible = self.start_part.visible and gl.books()["ready"]
        n = len(gl.books()["rules"])
        self.rules_line.visible = n > 0
        self.dom_nodes["rules_text"].textContent = "Remembering your choice for " + state.plural(n, "shop or payee", "shops and payees") + "."

    def _stage(self, name):
        self.start_part.visible, self.review_part.visible, self.done_part.visible = name == "start", name == "review", name == "done"

    # ---- getting the file
    @handle("pick_button", "click")
    def pick_button_click(self, **event_args):
        r = window.GLBooks.pickText()
        if r:
            self._got(r)

    def _got(self, r):
        r = json.loads(str(window.JSON.stringify(r)))
        if r.get("error"):
            return self._error(r["error"])
        self._read(r["text"], r["name"])

    @handle("sample_button", "click")
    def sample_button_click(self, **event_args):
        self._read(statement.sample(gl.data()), "Example statement", example=True)

    def _error(self, text):
        self.error_label.text, self.error_label.visible = text, True

    def _read(self, text, name, order=None, flip=None, example=False):
        self.error_label.visible = False
        region = (gl.data().get("prefs") or {}).get("region") or "ca"
        r = statement.parse(text, region=region, order=order, flip=flip)
        if r["error"]:
            return self._error(r["error"])
        self._raw, self._name, self._order, self._flip, self._example = text, name, r["order"], r["flip"], example
        self._items = statement.sort(r["lines"], gl.data())
        for i, x in enumerate(self._items):
            x.update(i=i, touched=False, group0=x["group"])
        first, last = r["lines"][0]["date"], r["lines"][-1]["date"]
        d = self.dom_nodes
        d["file"].textContent = name + " \u00b7 " + gl.fmt_date(first) + " to " + gl.fmt_date(last)
        self.unread_note.visible = r["unread"] > 0
        d["unread"].textContent = state.plural(r["unread"], "line") + " had no date or amount (usually headings and balances) and " + ("was" if r["unread"] == 1 else "were") + " skipped."
        self.order_note.visible = r["ambiguous"]
        d["order"].textContent = "The dates could be read two ways. The first line is read as " + gl.fmt_date(first) + "."
        self.example_note.visible = example
        self._tab = "ask" if any(x["group"] == "ask" for x in self._items) else "ready"
        self._show = PAGE
        self._stage("review")
        self._draw()

    @handle("order_button", "click")
    def order_button_click(self, **event_args):
        self._read(self._raw, self._name, order="mdy" if self._order == "dmy" else "dmy", flip=self._flip)

    @handle("flip_button", "click")
    def flip_button_click(self, **event_args):
        self._read(self._raw, self._name, order=self._order, flip=not self._flip)

    # ---- the review
    def _node(self, name):
        d = self.dom_nodes
        return {"n_ask": d["n_ask"], "n_ready": d["n_ready"], "n_have": d["n_have"], "n_out": d["n_out"], "bar_ask": d["bar_ask"], "bar_ready": d["bar_ready"], "bar_have": d["bar_have"], "bar_out": d["bar_out"], "tab_ask": d["tab_ask"], "tab_ready": d["tab_ready"], "tab_have": d["tab_have"], "tab_out": d["tab_out"]}[name]

    def _draw(self):
        t = statement.totals(self._items)
        d = self.dom_nodes
        d["total"].textContent = "%s: %s in, %s out" % (state.plural(t["n"], "line"), gl.money(t["in"], cents=True), gl.money(t["out"], cents=True))
        for g in GROUPS:
            n = t["n_" + g]
            self._node("n_" + g).textContent = str(n)
            self._node("bar_" + g).style.flexGrow = str(n)
            self._node("bar_" + g).hidden = not n
            self._node("tab_" + g).setAttribute("aria-pressed", "true" if g == self._tab else "false")
            self._node("tab_" + g).classList.toggle("on", g == self._tab)
        rows = [x for x in self._items if x["group0"] == self._tab]
        self.rows_panel.items = rows[:self._show]
        self._who()
        self.more_button.visible = len(rows) > self._show
        self.empty_note.visible = not rows
        d["hint"].textContent = {
            "ask": "Say what these are. Choose once, and other lines from the same place follow.",
            "ready": "Sorted for you. Change anything that looks wrong.",
            "have": "These are in your ledger already, so they won't be added twice. Each entry is matched to one line only.",
            "out": "Not going into the ledger."}[self._tab]
        ready = [x for x in self._items if x["group"] == "ready"]
        self.save_button.text = "Add " + state.plural(len(ready), "line") + " to the ledger"
        self.save_button.enabled = bool(ready) and not self._example
        d["ready_sum"].textContent = "%s in, %s out" % (gl.money(sum(x["amount"] for x in ready if x["amount"] > 0), cents=True),
                                                        gl.money(-sum(x["amount"] for x in ready if x["amount"] < 0), cents=True))
        d["left_note"].textContent = (state.plural(t["n_ask"], "line") + " still " + ("needs" if t["n_ask"] == 1 else "need") + " you and won't be added.") if t["n_ask"] else "Every line is accounted for."

    def tab_click(self, event):
        self._tab, self._show = event.currentTarget.getAttribute("data-g"), PAGE
        for x in self._items:
            x["group0"] = x["group"]  # lines settled a moment ago move to their new group when the tab changes, not under the mouse
        self._draw()

    @handle("more_button", "click")
    def more_button_click(self, **event_args):
        self._show += PAGE
        self._draw()

    def _set(self, line, change, **event_args):
        """A row was settled by hand: the change goes to that line and to its unsettled twins from the same payee."""
        x = self._items[line["i"]]
        x.update(change, touched=True, regular_id=None)
        n = 0
        if x["category"] == "rent" and x["tenancy_id"] and x["group"] == "ready":
            n = self._rent_line(x)
        if len(x["needle"]) >= 3 and x["category"] != "rent" and x["group"] != "ask":
            for y in self._items:
                if y is not x and y["needle"] == x["needle"] and y["kind"] == x["kind"] and y["group"] == "ask" and not y["touched"]:
                    y.update(category=x["category"], property_id=x["property_id"], group=x["group"], why="Same as the line you just sorted")
                    n += 1
        if n:
            state.toast("Also sorted " + state.plural(n, "more line") + " from " + x["needle"].title(), "ok")
        self._draw()

    def _rent_line(self, x):
        """A deposit was given to a tenant: spread it over open months, and give the same sender's other lines to that tenant."""
        t = gl.tenancy(x["tenancy_id"])
        first = x["rent_month"]
        todo = [x] + ([y for y in self._items if y is not x and y["needle"] == x["needle"] and y["kind"] == "income" and y["group"] == "ask" and not y["touched"]] if len(x["needle"]) >= 3 else [])
        for y in todo:
            y["group"] = "ask"
        for y in todo:
            parts = statement.spread(t, first if y is x else y["date"][:7], y["amount"], statement.paid_map(gl.data(), self._items))
            if parts is None or not parts:
                parts = [(first, y["amount"])] if y is x else None
            if parts:
                y.update(group="ready", category="rent", property_id=t["property_id"], tenancy_id=t["id"], rent_month=parts[0][0], parts=parts if len(parts) > 1 else None,
                         why="Sorted by you" if y is x else "Same sender as the line you just sorted")
        return len([y for y in todo[1:] if y["group"] == "ready"])

    def _who(self):
        """Deposits by tenant: who is in this file, and who isn't."""
        got, out = {}, []
        for x in self._items:
            if x["tenancy_id"] and x["category"] == "rent" and x["group"] in ("ready", "have"):
                got.setdefault(x["tenancy_id"], []).append(x)
        days = sorted(x["date"] for x in self._items)
        for t in gl.data()["tenancies"]:
            if t["status"] != "active" or not (t["rent"] or 0) or (t.get("start_date") or "")[:10] > days[-1]:
                continue
            xs = got.get(t["id"], [])
            if xs:
                new = len([x for x in xs if x["group"] == "ready"])
                text = gl.money(sum(x["amount"] for x in xs), cents=True) + (", %d new" % new if new else ", already in")
            elif gl.days_between(days[0], days[-1]) >= 25:
                text = "Nothing in this file"
            else:
                continue
            out.append("<li class='%s'><i class='ic ic-%s' aria-hidden='true'></i><b>%s</b><span>%s</span></li>" % ("ok" if xs else "none", "check" if xs else "search", gl.esc(t["tenant_name"]), text))
        self.dom_nodes["who"].innerHTML = "".join(out)
        self.who_part.visible = bool(out) and any(x["amount"] > 0 for x in self._items)

    @handle("again_button", "click")
    def again_button_click(self, **event_args):
        self._stage("start")

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self._items = []
        self._stage("start")

    # ---- saving
    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        ready = [x for x in self._items if x["group"] == "ready"]
        rules, seen = [], set()
        if self.remember_box.checked:
            for x in self._items:
                if x["touched"] and x["group"] in ("ready", "out") and x["needle"] and x["category"] != "rent" and x["needle"] not in seen:
                    seen.add(x["needle"])
                    rules.append({"needle": x["needle"], "category": x["category"] if x["group"] == "ready" else "skip", "property_id": x["property_id"]})
        self.save_button.enabled = False
        done = 0
        try:
            for part in _chunks(ready):
                self.save_button.text = "Saving %d of %d" % (done + len(part), len(ready))
                r = state.call("import_lines", [_line(x, ym, v, self.remember_box.checked) for x in part for ym, v in x.get("parts") or [(x["rent_month"], abs(x["amount"]))]],
                               rules[:40])
                rules = rules[40:]
                if not r:
                    break
                for x in part:
                    x.update(group="have", group0="have", why="Added just now")
                done += len(part)
        finally:
            self.save_button.enabled = True
        if not done:
            return self._draw()
        gl.load()
        self.raise_event("x-saved")
        left = [x for x in self._items if x["group"] == "ask"]
        if done < len(ready):
            return self._draw()  # the toast says what went wrong; what was saved is marked, so nothing is added twice
        rents = [x for x in ready if x["category"] == "rent" and x["tenancy_id"]]
        d = self.dom_nodes
        d["done_title"].textContent = state.plural(done, "line") + " added"
        d["done_text"].textContent = ((state.plural(len(rents), "rent payment") + " also went into your tenants' records as receipts. ") if rents else "") + \
            ((state.plural(len(left), "line") + " still unsorted: import the same file again any time, nothing is added twice.") if left else "Your ledger now matches this statement.")
        self._stage("done")

    @handle("forget_button", "click")
    def forget_button_click(self, **event_args):
        if confirm("The next statement is sorted from scratch. Your ledger doesn't change.", title="Forget these choices?",
                   buttons=[("Cancel", False), ("Forget them", True)], role="app-dialog") and state.call("forget_rules"):
            gl.load()
            self.load()


def _chunks(items, size=40):
    """Groups of whole statement lines that stay within `size` ledger entries (a deposit for three months is three entries, saved together)."""
    out, n = [[]], 0
    for x in items:
        k = len(x.get("parts") or [1])
        if n + k > size:
            out.append([])
            n = 0
        out[-1].append(x)
        n += k
    return [c for c in out if c]


def _line(x, ym, amount, remember):
    """One ledger entry for import_lines. payer: the sender's name on the line, remembered with its tenant when you matched it."""
    return {"date": x["date"], "amount": abs(amount), "category": x["category"], "property_id": x["property_id"], "tenancy_id": x["tenancy_id"], "rent_month": ym,
            "regular_id": x["regular_id"], "memo": x["text"], "payer": x["needle"] if remember and x["touched"] and x["category"] == "rent" and len(x["needle"]) >= 3 else ""}
