from anvil import *

from ._anvil_designer import UnitRowTemplate
from ... import gl, router, state

ICON = {"paid": "check", "part": "percent", "late": "bell", "due": "clock", "soon": "clock", "none": "clock", "vacant": "key",
        "lease_set": "check", "lease_plan": "calendar", "lease_wait": "mail", "lease_act": "bell", "lease_open": "clock"}


class UnitRow(UnitRowTemplate):
    """One rental unit next to the cutaway building: who, this month's rent, repairs. Open (on) it shows its actions.
    item = a room from gl.building() + {head, property_id, on, example}. Raises x-select, x-paid, x-add (unit=item)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        u, d = self.item, self.dom_nodes
        d["head"].hidden = not u["head"]
        d["head_name"].textContent = u["head"]
        if u["example"]:
            d["head_link"].removeAttribute("href")
        else:
            d["head_link"].setAttribute("href", router.href("property", u["property_id"]))
        d["btn"].setAttribute("data-key", "unit-" + u["id"])
        d["btn"].setAttribute("aria-expanded", "true" if u["on"] else "false")
        d["btn"].classList.toggle("on", u["on"])
        d["dot"].className = "bd-dot " + u["state"]
        d["icon"].className = "ic ic-" + ICON.get(u["state"], "clock")
        d["unit"].textContent = u["unit"]
        d["who"].textContent = u["who"]
        d["text"].textContent = u["text"]
        d["text"].className = "bd-t " + u["state"]
        d["wrench"].hidden = not u["repairs"]
        d["mail"].hidden = not u["unread"]
        self.more.visible = u["on"]
        if not u["on"]:
            return
        bits = []
        if not u["vacant"]:
            bits.append(gl.money(u["rent"]) + " a month")
        if u["repairs"]:
            bits.append(("Urgent repair: " if u["urgent"] else "Repair: ") + u["repair"] + (" and %d more" % (u["repairs"] - 1) if u["repairs"] > 1 else ""))
        if u["unread"]:
            bits.append(state.plural(u["unread"], "new message"))
        if u.get("note"):
            bits.append(u["note"])
        d["note"].textContent = " \u00b7 ".join(bits) if bits else "Nobody lives here yet."
        self.paid_button.visible = u["left"] > 0 and not u["vacant"]
        self.paid_button.text = ("The rest is in: " if u["state"] == "part" else "Rent is in: ") + gl.money(u["left"])
        self.plan_button.visible = bool(u.get("can_plan"))
        self.add_button.visible = u["vacant"] and not u["example"]
        d["record"].hidden = u["vacant"]
        d["record"].setAttribute("href", "#t/demo-upstairs" if u["example"] else router.href("tenancy", u["id"]))
        d["record_text"].textContent = "What the tenant sees" if u["example"] else "Open the record"

    def btn_click(self, event):
        self.parent.raise_event("x-select", unit=self.item)

    @handle("paid_button", "click")
    def paid_button_click(self, **event_args):
        self.parent.raise_event("x-paid", unit=self.item, button=self.paid_button)

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        self.parent.raise_event("x-add", unit=self.item)

    @handle("plan_button", "click")
    def plan_button_click(self, **event_args):
        self.parent.raise_event("x-plan", unit=self.item)
