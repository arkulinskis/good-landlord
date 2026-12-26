import anvil.js
import anvil.media
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import BooksTemplate
from ... import gl, pack, state

GONE = "This link doesn't work any more. Ask the owner for a new one."


class Books(BooksTemplate):
    """#books/<token> (anyone with the link): one rental year for the owner's accountant, read-only. The server sends a cut-down portfolio
    (server Accountant.py: that year only, no messages, short names), so the sums are the same ones the owner sees (pack.py). It reads, prints and
    downloads; there is nothing to change. #books/demo-books is the fictional example."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.token = args[0] if args else ""
        self.year: str = ""
        self.pid: str = ""
        r = anvil.server.call("accountant_view", self.token) if self.token else {}
        good = bool(r and r.get("ok"))
        self.gone_part.visible, self.main_part.visible = not good, good
        if not good:
            self.dom_nodes["gone"].textContent = (r or {}).get("error") or GONE
            return
        gl.show_portfolio(r["portfolio"])
        self.year = r["year"]
        self.title.text = "Rental year " + self.year
        state.heading(self.title, 1)
        self.dom_nodes["sub"].textContent = "From " + r["owner"] + (", for " + r["who"] if r["who"] else "") + ". Amounts in " + ((gl.data().get("prefs") or {}).get("currency") or "CAD") + "."
        self.demo_note.visible = bool(r["demo"])
        self.prop_box.items = [("All properties", "")] + [(p["name"], p["id"]) for p in gl.data()["properties"]]
        state.set_control_attr(self.prop_box, "aria-label", "Property")
        self.prop_box.visible = len(gl.data()["properties"]) > 1
        self.months_panel.add_event_handler("x-entry", self._entry)
        self._draw()

    def leave(self):
        gl.show_portfolio(None)  # the owner's own pages load their own numbers; nothing of this page stays behind

    def _draw(self):
        s = pack.summary(self.year, self.pid or None)
        d = self.dom_nodes
        d["k_in"].textContent, d["k_out"].textContent = gl.money(s["total_in"]), gl.money(s["total_out"])
        d["k_net"].textContent = gl.signed(s["net"])
        d["k_net"].className = "kpi num gl-" + gl.tone(s["net"])
        self.in_panel.items = [{"label": a, "amount": v} for a, v in s["income"]] + [{"label": "Total income", "amount": s["total_in"], "total": True}]
        self.out_panel.items = [{"label": a, "amount": v} for a, v in s["costs"]] + ([{"label": "Mortgage interest, from the loan's terms", "amount": s["interest"], "auto": True}] if s["interest"] else []) + \
            [{"label": "Total claimable", "amount": s["total_out"], "total": True}]
        es = [e for e in gl.data()["ledger"] if not self.pid or e["property_id"] == self.pid]
        basis = []
        for p in gl.data()["properties"]:
            if self.pid and p["id"] != self.pid:
                continue
            for label, v in (("Purchase price", p.get("purchase_price")), ("Closing costs", p.get("closing_costs")), ("Improvements before these books", p.get("improvements"))):
                if v:
                    basis.append({"label": label, "note": p["name"] + (", " + gl.fmt_date(p["purchase_date"]) if p.get("purchase_date") and label != "Improvements before these books" else ""), "amount": v})
        basis += [{"label": e.get("memo") or "Improvement", "note": gl.fmt_date(e["date"]) + ", " + ((gl.prop(e["property_id"]) or {}).get("name") or ""), "amount": e["amount"]}
                  for e in sorted(es, key=lambda e: e["date"]) if e["category"] == "capital"]
        self.basis_panel.items = basis
        self.basis_part.visible = bool(basis)
        rows = [e for e in es if e["date"][:4] == self.year]
        months, order = {}, []
        for e in rows:
            if e["date"][:7] not in months:
                order.append(e["date"][:7])
            months.setdefault(e["date"][:7], []).append(e)
        self.months_panel.items = [{"ym": m, "entries": months[m]} for m in order]
        self.no_rows.visible = not rows
        n = sum(len(e.get("receipts") or []) for e in rows)
        d["rec"].textContent = state.plural(n, "receipt") + ". Click a line with a receipt to open it." if n else "No receipts on these lines."
        todo = [c for c in pack.checks(self.year) if not c["ok"] and "purchase" not in c["t"].lower()]
        self.todo_part.visible = bool(todo) and not self.pid
        d["todo"].innerHTML = "".join("<li>%s%s</li>" % (gl.esc(c["t"]), ": " + gl.esc(c["s"]) if c["s"] else "") for c in todo)

    @handle("prop_box", "change")
    def prop_box_change(self, **event_args):
        self.pid = self.prop_box.selected_value or ""
        self._draw()

    def _entry(self, entry, **event_args):
        recs = entry.get("receipts") or []
        if not recs:
            state.toast("There is no receipt on this line.")
            return
        for r in recs:
            m = anvil.server.call("accountant_receipt", self.token, r["id"])
            if m is None:
                state.toast("That receipt couldn't be opened.", "error")
                return
            if (m.content_type or "").startswith("image/"):
                if alert(Image(source=m, height="520", display_mode="shrink_to_fit"), title=r["name"], large=True, role="app-dialog", buttons=[("Download", "download"), ("Close", None)]) == "download":
                    anvil.media.download(m)
            else:
                anvil.media.download(m)

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        window.print()

    @handle("zip_button", "click")
    def zip_button_click(self, **event_args):
        self.zip_button.enabled = False
        try:
            items = [{"name": n, "text": t} for n, t in pack.files(self.year)]
            todo, missing = pack.receipts(self.year), 0
            for i, (rid, name) in enumerate(todo):
                self.zip_button.text = "Receipt %d of %d" % (i + 1, len(todo))
                m = anvil.server.call("accountant_receipt", self.token, rid)
                if m is None:
                    missing += 1
                else:
                    items.append({"name": name, "blob": anvil.js.new(window.Blob, [m.get_bytes()])})
            window.GLBooks.zip(items, "rental-year-" + self.year + ".zip")
            state.toast(state.plural(missing, "receipt") + " couldn't be opened and " + ("is" if missing == 1 else "are") + " not in the file." if missing else "Everything is in the download", "error" if missing else "ok")
        finally:
            self.zip_button.enabled = True
            self.zip_button.text = "Download everything"
