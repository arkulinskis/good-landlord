import json

import anvil.js
from anvil import *
from anvil.js import window

from ._anvil_designer import BuildingTemplate
from ... import gl, state


class Building(BuildingTemplate):
    """The cutaway buildings (theme/assets/gl-nd.js) with the same units as a list of buttons beside them.
    show(buildings, title) takes gl.building() dicts. Clicking a room or its row opens that unit's actions.
    Raises x-unit-paid(room), x-unit-add(property_id) and, in lease mode, x-unit-plan(unit). example=True: made-up units (the landing page)."""

    def __init__(self, **properties):
        self._b, self._title, self._sel, self._page, self._scene, self._pages = [], "", None, 0, None, []
        self._example = False
        super().__init__(**properties)
        self.units_panel.add_event_handler("x-select", self._select)
        self.units_panel.add_event_handler("x-paid", self._paid)
        self.units_panel.add_event_handler("x-add", self._add)
        self.units_panel.add_event_handler("x-plan", self._plan)
        state.set_control_attr(self.prev_button, "aria-label", "Previous buildings")
        state.set_control_attr(self.next_button, "aria-label", "Next buildings")

    # ---- data in
    def show(self, buildings, title="", example=False, focus=None):
        """buildings: gl.building() dicts, or gl.lease_building() ones (the light then shows the leases)."""
        self._b, self._title, self._example = buildings, title, example
        if focus:
            self._sel = focus
        ids = [r["id"] for b in buildings for r in b["rooms"]]
        if self._sel not in ids:
            self._sel = None
        small = window.innerWidth < 700
        self._pages, page, rooms = [], [], 0
        for b in buildings:
            if page and (len(page) >= (2 if small else 4) or rooms + len(b["rooms"]) > (10 if small else 18)):
                self._pages.append(page)
                page, rooms = [], 0
            page.append(dict(b, rooms=b["rooms"][:12]))
            rooms += len(b["rooms"])
        if page:
            self._pages.append(page)
        self._page = min(self._page, max(0, len(self._pages) - 1))
        self._draw()

    def _draw(self, focus=None):
        rooms = [r for b in self._b for r in b["rooms"]]
        want = sum(r["rent"] for r in rooms if not r["vacant"])
        left = sum(r["left"] for r in rooms if not r["vacant"])
        d = self.dom_nodes
        d["title"].textContent = self._title
        leases = [r for r in rooms if r.get("lease")]
        if leases:
            want, left = len(leases), len([r for r in leases if r["state"] in ("lease_act", "lease_plan")])
        d["sum"].textContent = ("Nothing to do" if not left else "%d of %d to look at" % (left, want)) if leases else (gl.money(want - left) + " of " + gl.money(want) + " in") if want else "No rent expected yet"
        d["fill"].style.transform = "scaleX(%.4f)" % (max(0, min(1, (want - left) / want)) if want else 0)
        items = []
        for b in self._b:
            for i, r in enumerate(b["rooms"]):
                items.append(dict(r, head=b["name"] if i == 0 and (len(self._b) > 1 or self._example) and r["unit"] != b["name"] else "", property_id=b["id"], on=r["id"] == self._sel, example=self._example))
        self.units_panel.items = items
        many = len(self._pages) > 1
        self.pager.visible = many
        d["page"].textContent = "%d of %d" % (self._page + 1, len(self._pages)) if many else ""
        self.example_note.visible = self._example
        if focus:
            state.refocus(self.units_panel, focus)
        self._paint()

    # ---- the scene
    def _payload(self):
        return window.JSON.parse(json.dumps({"buildings": self._pages[self._page] if self._pages else [], "selected": self._sel}))

    def _paint(self):
        if not self._pages or not window.get("GLScene"):
            return
        data = self._payload()
        self.dom_nodes["still"].innerHTML = window.GLScene.still(data)
        if self._scene is not None:
            self._scene.update(data)
        elif self.dom_nodes["stage"].isConnected:  # the units came after the page was already up (the sample, a first property)
            self._scene = window.GLScene.mount(self.dom_nodes["stage"], data, anvil.js.report_exceptions(self._picked))

    @handle("", "show")
    def form_show(self, **event_args):
        if self._scene is None:
            self._paint()

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._scene is not None:
            self._scene.dispose()
            self._scene = None

    def _picked(self, uid):
        self._choose(str(uid))

    # ---- choosing a unit
    def _choose(self, uid, focus=None):
        self._sel = None if self._sel == uid else uid
        if self._sel:
            for i, page in enumerate(self._pages):
                if any(r["id"] == self._sel for b in page for r in b["rooms"]):
                    self._page = i
        self._draw(focus)

    def _select(self, unit, **event_args):
        self._choose(unit["id"], "unit-" + unit["id"])

    def _paid(self, unit, button=None, **event_args):
        self.raise_event("x-unit-paid", unit=unit, button=button)

    def _plan(self, unit, **event_args):
        self.raise_event("x-unit-plan", unit=unit)

    def _add(self, unit, **event_args):
        self.raise_event("x-unit-add", property_id=unit["property_id"])

    @handle("prev_button", "click")
    def prev_button_click(self, **event_args):
        self._page = (self._page - 1) % len(self._pages)
        self._draw()

    @handle("next_button", "click")
    def next_button_click(self, **event_args):
        self._page = (self._page + 1) % len(self._pages)
        self._draw()
