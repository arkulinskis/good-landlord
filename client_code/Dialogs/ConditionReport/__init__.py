from anvil import *

from ._anvil_designer import ConditionReportTemplate
from ... import state

DEFAULT_ROOMS = ["Entry", "Kitchen", "Living room", "Bedroom 1", "Bathroom", "Windows & blinds", "Appliances",
                 "Floors & walls", "Smoke & CO alarms", "Keys & meters"]


class ConditionReport(ConditionReportTemplate):
    """Write a move-in or move-out condition report (landlord: landlord_report, tenant: tenant_report).
    send(kind, rooms, note, signed) makes the server call; tickets(items) and attach(seq, room, ids) keep each room's photos (None = photos are off).
    The photos go up first, then the report is sealed, then each room's photos are sealed to it, so a lost connection never leaves half a report. kind = 'move_in' | 'move_out'. move_in_rooms = the rooms of the
    latest move-in report (a move-out report starts from them, so the two compare room by room).
    Closes with the reply or None."""

    def __init__(self, send=None, kind="move_in", move_in_rooms=None, lead="", tickets=None, attach=None, region=None, **properties):
        super().__init__(**properties)
        self._send_fn, self._tickets, self._attach = send, tickets, attach or _no_photos
        self._sealed: dict = {}
        self._move_in = [r["name"] for r in (move_in_rooms or []) if r.get("name")]
        self._n = 0
        state.heading(self.title_label, 2)
        self.lead_label.text = lead or ("Go room by room: " + ("a photo or two, and a word on" if tickets else "write down") + " anything that isn't perfect. It protects both of you" +
                                        ("." if region == "qc" else " when the deposit comes back."))
        self.photo_hint.visible = tickets is not None
        state.set_control_attr(self.sign_box, "maxlength", 80)
        state.set_control_attr(self.sign_box, "autocomplete", "name")
        state.set_control_attr(self.note_box, "maxlength", 600)
        state.set_control_attr(self.note_box, "aria-label", "General note")
        self.rooms_panel.add_event_handler("x-remove", self._remove)
        self.kind = kind
        self._kind(kind)

    def _rooms_for(self, kind):
        names = self._move_in if (kind == "move_out" and self._move_in) else DEFAULT_ROOMS
        out = []
        for n in names:
            self._n += 1
            out.append({"key": self._n, "name": n, "condition": "Good", "note": "", "photos_on": self._tickets is not None, "guided": True})
        return out

    def _kind(self, kind):
        rows = list(self.rooms_panel.items or [])
        untouched = all(r.get("condition") == "Good" and not r.get("note") and not _photos(r) for r in rows)
        self.kind = kind
        self.in_button.classes["on"] = kind == "move_in"
        self.out_button.classes["on"] = kind == "move_out"
        if untouched:
            self.rooms_panel.items = self._rooms_for(kind)

    def in_click(self, event):
        self._kind("move_in")

    def out_click(self, event):
        self._kind("move_out")

    def _remove(self, key, **event_args):
        self._redraw([r for r in self.rooms_panel.items if r["key"] != key])

    def _redraw(self, rows):
        """A redraw makes new rows: each room's photo picker moves along with its room."""
        for r in rows:
            if r.get("picker") is not None:
                r["picker"].remove_from_parent()
        self.rooms_panel.items = rows

    @handle("add_button", "click")
    def add_button_click(self, **event_args):
        self._n += 1
        self._redraw(list(self.rooms_panel.items or []) + [{"key": self._n, "name": "", "condition": "Good", "note": "", "photos_on": self._tickets is not None}])

    def _fail(self, message):
        self.error_label.text = message
        self.error_label.visible = True

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        rows = list(self.rooms_panel.items or [])
        rooms = [{"name": (r.get("name") or "").strip(), "condition": r.get("condition") or "Good",
                  "note": (r.get("note") or "").strip()} for r in (self.rooms_panel.items or [])]
        rooms = [r for r in rooms if r["name"]]
        if not rooms:
            self._fail("Add at least one room with a name.")
            return
        if any(_photos(r) and not (r.get("name") or "").strip() for r in rows):
            self._fail("Give the room with photos a name.")
            return
        names = [r["name"].lower() for r in rooms]
        if any(_photos(r) for r in rows) and len(set(names)) < len(names):
            self._fail("Two rooms have the same name. Tell them apart, so the photos land in the right one.")
            return
        if not (self.sign_box.text or "").strip():
            self._fail("Type your name to sign.")
            state.focus(self.sign_box)
            return
        if self._send_fn is None:
            self._fail("Nothing to send to.")
            return
        self.error_label.visible = False
        self.save_button.enabled = False
        try:
            self._save(rows, rooms)
        finally:
            self.save_button.enabled = True
            self.save_button.text = "Seal the photos" if self._sealed else "Seal the report"

    def _save(self, rows, rooms):
        shot = [r for r in rows if _photos(r)]
        ready = []
        for i, r in enumerate(shot):
            self.save_button.text = "Photos, room %d of %d" % (i + 1, len(shot))
            ids, err = r["picker"].upload(self._tickets)
            if err:
                self._fail("%s: %s %s" % (r["name"], err, "Try again: what is already up stays up." if not self._sealed else ""))
                return
            ready.append((r["name"].strip(), ids, r))
        if not self._sealed:
            self.save_button.text = "Sealing"
            send = self._send_fn or _no_photos
            r = send(self.kind, rooms, self.note_box.text or "", (self.sign_box.text or "").strip())
            if not isinstance(r, dict) or r.get("ok") is False:
                self._fail((r or {}).get("error") or "That didn't work.")
                return
            self._sealed = r
        for name, ids, row in ready:
            r = self._attach(self._sealed["seq"], name, ids)
            if not isinstance(r, dict) or r.get("ok") is False:
                self._fail("The report is sealed, but not the photos of %s: %s" % (name, (r or {}).get("error") or "try again."))
                self.cancel_button.text = "Close"
                return
            row["picker"].clear()
        self.raise_event("x-close-alert", value=self._sealed)

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=self._sealed or None)


def _no_photos(*args):
    return {"ok": False, "error": "Nothing to send to."}


def _photos(row):
    return row["picker"].count if row.get("picker") is not None else 0
