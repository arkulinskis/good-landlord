from anvil import *

from ._anvil_designer import RegularPanelTemplate
from ... import gl, state
from ...Dialogs.RegularForm import RegularForm


class RegularPanel(RegularPanelTemplate):
    """Money -> Regular costs: what is due now (confirm or skip, amounts can be changed), the costs themselves, and
    costs that already repeat in the ledger. Nothing is written until it is confirmed. Raises x-saved."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.list_panel.add_event_handler("x-edit", self._edit)
        self.list_panel.add_event_handler("x-remove", self._remove)
        self.ideas_panel.add_event_handler("x-use", self._use)
        self.due_panel.add_event_handler("x-skip", self._skip)
        self.due_panel.add_event_handler("x-count", self._count)

    def load(self):
        b = gl.books()
        self.off_note.visible = not b["ready"]
        self.on_part.visible = b["ready"]
        due = gl.regular_due()
        self.due_panel.items = [dict(r, on=True) for r in due]
        self.due_part.visible = bool(due)
        self.clear_note.visible = not due and bool(b["regular"])
        self.list_panel.items = b["regular"]
        self.none_note.visible = not b["regular"]
        ideas = gl.regular_ideas() if b["ready"] else []
        self.ideas_panel.items = ideas
        self.ideas_part.visible = bool(ideas)
        month = sum(r["amount"] / r["every"] for r in b["regular"])
        self.dom_nodes["month"].textContent = ("About " + gl.money(month) + " a month") if month else ""
        self._count()

    def _picked(self):
        return [getattr(r, "read")() for r in self.due_panel.get_components()]

    def _count(self, **event_args):
        on = [r for r in self._picked() if r["on"]]
        self.confirm_button.text = "Add %d to the ledger (%s)" % (len(on), gl.money(sum(gl.num(r["amount"]) for r in on)))
        self.confirm_button.enabled = bool(on)

    def _settle(self, items):
        r = state.call("settle_regular", items)
        if r:
            if r["added"]:
                state.toast(state.plural(r["added"], "cost") + " added to the ledger", "ok")
            gl.load()
            self.raise_event("x-saved")
            self.load()
        return r

    @handle("confirm_button", "click")
    def confirm_button_click(self, **event_args):
        rows, waiting = self._picked(), set()
        for r in rows:
            if not r["on"]:
                waiting.add(r["id"])
            elif r["id"] in waiting:
                state.toast("Confirm or skip the older " + r["memo"] + " first.", "error")
                return
        self.confirm_button.enabled = False
        if not self._settle([{"id": r["id"], "date": r["date"], "amount": r["amount"]} for r in rows if r["on"]]):
            self._count()

    def _skip(self, cost, **event_args):
        first = next((r for r in gl.regular_due() if r["id"] == cost["id"]), None)
        if first and first["date"] != cost["date"]:
            state.toast("Confirm or skip the older " + cost["memo"] + " first.", "error")
            return
        self._settle([{"id": cost["id"], "date": cost["date"], "skip": True}])

    def _form(self, cost=None, idea=None):
        if not gl.active_props():
            state.toast("Add a property first.")
            return
        if alert(RegularForm(cost=cost, idea=idea), buttons=[], role="app-dialog", large=True, dismissible=True):
            state.toast("Saved", "ok")
            gl.load()
            self.load()

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        self._form()

    def _edit(self, cost, **event_args):
        self._form(cost=cost)

    def _use(self, idea, **event_args):
        self._form(idea=idea)

    def _remove(self, cost, **event_args):
        if confirm("It won't be proposed any more. Entries already in the ledger stay.", title="Stop " + cost["memo"] + "?",
                   buttons=[("Cancel", False), ("Stop it", True)], role="app-dialog") and state.call("delete_regular", cost["id"]):
            gl.load()
            self.load()
