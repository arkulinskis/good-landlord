from anvil import *

from ._anvil_designer import ReportViewTemplate
from ... import gl, state
from ...Items.ReportRow import status_of


class ReportView(ReportViewTemplate):
    """One condition report: counts, changes since move-in (move-out reports), every room, the answer.
    The side that didn't write it answers here once: I agree, or I don't agree + what isn't right (sealed).
    report = a report dict (Agreements.summary), side = 'landlord' | 'tenant', answer(agree, note, signed) = the server call,
    before = the move-in report a move-out is compared to, tickets/attach = photos (None = off). Both sides can add photos to a room later.
    Closes with True when an answer was sealed, "photos" when photos were added, else None."""

    def __init__(self, report=None, side="landlord", answer=None, before=None, tickets=None, attach=None, region=None, **properties):
        super().__init__(**properties)
        r = report or {}
        self._r, self._tickets, self._attach, self._side = r, tickets, attach or _no_answer, side
        self._pictures(r, before, side)
        self.deposit_hint.visible = region != "qc"
        state.set_control_attr(self.sign_box, "maxlength", 80)
        state.set_control_attr(self.sign_box, "autocomplete", "name")
        self._answer_fn = answer or _no_answer
        d = self.dom_nodes
        self.title_label.text = r.get("label", "") + " condition report"
        state.heading(self.title_label, 2)
        mine = r.get("author_kind") == side
        d["sub"].textContent = (("Written by you" if mine else "Written by " + (r.get("author_name") or "")) + " on "
                                + gl.fmt_date(r.get("created")) + " · entry #%s, sealed" % r.get("seq"))
        c = r.get("counts") or {}
        d["signed"].textContent = ("Signed: " + r["signed"]) if r.get("signed") else ""
        d["signed"].hidden = not r.get("signed")
        d["counts"].textContent = " · ".join("%d %s" % (c[k], k.lower()) for k in ("Good", "Worn", "Damaged", "Missing") if c.get(k))
        changes = r.get("changes") or []
        self.changes_box.visible = r.get("kind") == "move_out" and r.get("compared_to") is not None
        self.changes_panel.items = changes
        if self.changes_box.visible:
            d["changes_h"].textContent = (("Changes since the move-in report #%s" % r["compared_to"]) if changes
                                          else "No room is worse than in the move-in report #%s" % r["compared_to"])
        self.rooms_panel.items = r.get("rooms") or []
        d["note"].textContent = ("Note: " + r["note"]) if r.get("note") else ""
        d["note"].hidden = not r.get("note")
        a = r.get("answer")
        d["answer"].hidden = (not a) and (not mine)
        if a:
            who = "You" if a["author_kind"] == side else a["by"]
            d["answer"].className = "gl-rv-answer " + ("good" if a["agree"] else "bad")
            d["answer_icon"].className = "ic ic-" + ("check" if a["agree"] else "chat")
            d["answer_text"].textContent = (who + (" agreed" if a["agree"] else " didn't agree") + " on "
                                            + gl.fmt_date(a["created"]) + ((": " + a["note"]) if a.get("note") else ".") + (" Signed: " + a["signed"] if a.get("signed") else ""))
        elif mine:
            d["answer"].className = "gl-rv-answer"
            d["answer_icon"].className = "ic ic-clock"
            d["answer_text"].textContent = status_of(r, side)[0] + " from the other side."
        self.ask_box.visible = (not a) and (not mine) and answer is not None
        self.why_field.visible = False
        state.set_control_attr(self.why_box, "maxlength", 1000)

    # ---- the pictures, room by room; next to the move-in ones when this is a move-out
    def _pictures(self, r, before, side):
        def by_room(rep):
            out = {}
            for g in (rep or {}).get("photos") or []:
                who = "you" if g["author_kind"] == side else (g["by"] or "the other side")
                for p in g["photos"]:
                    out.setdefault(g["room"].lower(), [g["room"], []])[1].append({"src": p.get("url") or "", "href": p.get("url") or "",
                                                                                "alt": "%s, by %s, %s" % (g["room"], who, gl.fmt_date(g["created"], "dm"))})
            return out
        now, old = by_room(r), by_room(before)
        cond = dict((x["name"].lower(), x) for x in r.get("rooms") or [])
        was = dict((x["name"].lower(), x) for x in (before or {}).get("rooms") or [])
        names = [x["name"] for x in r.get("rooms") or []]
        names += [v[0] for k, v in list(now.items()) + list(old.items()) if k not in [n.lower() for n in names]]
        rows, seen = [], set()
        for n in names:
            k = n.lower()
            if k in seen or not (k in now or k in old):
                continue
            seen.add(k)
            rows.append({"room": n, "after": now.get(k, [n, []])[1], "before": old.get(k, [n, []])[1] if before else None, "after_cond": (cond.get(k) or {}).get("condition") or "",
                         "before_cond": (was.get(k) or {}).get("condition") or ""})
        self.pairs_panel.items = rows
        self.pairs_part.visible = bool(rows)
        self.dom_nodes["pairs_h"].textContent = "Before and after" if before else "Photos"
        self.add_part.visible = self._tickets is not None and bool(r.get("rooms"))
        self.room_box.items = [x["name"] for x in r.get("rooms") or []]
        state.set_control_attr(self.room_box, "aria-label", "Room")
        self.add_send.visible = False

    @handle("picker", "change")
    def picker_change(self, **event_args):
        self.add_send.visible = self.picker.count > 0

    @handle("add_send", "click")
    def add_send_click(self, **event_args):
        self.add_send.enabled = False
        try:
            ids, err = self.picker.upload(self._tickets)
            r = None if err else self._attach(self._r["seq"], self.room_box.selected_value, ids)
        finally:
            self.add_send.enabled = True
        if not err and (not isinstance(r, dict) or r.get("ok") is False):
            err = (r or {}).get("error") or "That didn't work."
        self.add_error.visible = bool(err)
        self.add_error.text = err or ""
        if not err:
            self.picker.clear()
            self.raise_event("x-close-alert", value="photos")

    def _send(self, agree):
        note = (self.why_box.text or "").strip()
        signed = (self.sign_box.text or "").strip()
        if not signed:
            self.error_label.text, self.error_label.visible = "Type your name to sign.", True
            state.focus(self.sign_box)
            return
        self.error_label.visible = False
        self.agree_button.enabled = False
        self.disagree_button.enabled = False
        try:
            r = self._answer_fn(agree, note, signed)
        finally:
            self.agree_button.enabled = True
            self.disagree_button.enabled = True
        if isinstance(r, dict) and r.get("ok") is False:
            self.error_label.text = r.get("error") or "That didn't work."
            self.error_label.visible = True
            return
        self.raise_event("x-close-alert", value=True)

    @handle("agree_button", "click")
    def agree_button_click(self, **event_args):
        self._send(True)

    @handle("disagree_button", "click")
    def disagree_button_click(self, **event_args):
        if not self.why_field.visible:
            self.why_field.visible = True
            self.disagree_button.text = "Send: I don't agree"
            state.focus(self.why_box)
            return
        if not (self.why_box.text or "").strip():
            self.error_label.text = "Say what isn't right, so it's on record."
            self.error_label.visible = True
            return
        self._send(False)

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)


def _no_answer(agree, note, signed):
    return {"ok": False, "error": "Nothing to send to."}
