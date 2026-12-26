from anvil import *
from anvil.js import window

from ._anvil_designer import NudgeTemplate
from ... import gl, nudge, state, tal

HOW = {"copied": "Copied", "shared": "Shared", "posted": "Posted on their page"}


class Nudge(NudgeTemplate):
    """Late rent: a polite reminder to read, change and send yourself (nudge.py), and the day you agreed on instead. Nothing goes out by
    itself: Copy and Share hand the text to you, Post writes it into the record your tenant reads. Closes with True when something changed."""

    def __init__(self, tenancy=None, month="", s=None, **properties):
        super().__init__(**properties)
        self.t, self.ym, self.s, self._changed = tenancy or {}, month, s or {}, False
        self._name = gl.first_name(self.t["tenant_name"])
        self.title_label.text = "Rent for " + gl.month_name(month) + ": " + self.t["tenant_name"]
        state.heading(self.title_label, 2)
        self.lang = state.store_get("nudge.lang", None) or ("fr" if gl.region() == "qc" else "en")
        state.set_control_attr(self.day_box, "type", "date")
        state.set_control_attr(self.amount_box, "inputmode", "decimal")
        state.set_control_attr(self.text_box, "aria-label", "The reminder")
        state.set_control_attr(self.note_box, "maxlength", 200)
        self._draw(fresh=True)

    def _draw(self, fresh=False):
        d, s = self.dom_nodes, self.s
        kept = gl.plan()["nudge"].get(self.t["id"], {}).get(self.ym) or {}
        st = nudge.state_of(s, kept, gl.today(), gl.days_between)
        p, log = kept.get("promise"), kept.get("log") or []
        self.tone = st["tone"] or ("part" if s["got"] else "first")
        d["sum"].textContent = gl.money(s["left"], cents=True) + (" of " + gl.money(s["due"], cents=True) if s["got"] else "") + " was due on " + gl.fmt_date(self._due(), "dm")
        self.wait_note.visible = not st["show"] and bool(st["say"])
        d["wait"].textContent = {"agreed": "You agreed on %s. No reminder until then." % gl.fmt_date(p["date"]) if p else "", "reminded": gl.nudge_note(st) + ". Give it a few days.",
                                 "wait": "One day late: a transfer may still be on its way."}.get(st["say"], "")
        if fresh:
            self.day_box.text = p["date"] if p else ""
            self.amount_box.text = ("%.2f" % p["amount"]).replace(".00", "") if p and p.get("amount") else ""
            self.note_box.text = p.get("note") or "" if p else ""
            self._write()
        self.clear_button.visible = p is not None
        self.log_part.visible = bool(log)
        d["log"].innerHTML = "".join("<li>%s, %s</li>" % (gl.esc(gl.fmt_date(x["at"][:10], "dm")), gl.esc(HOW.get(x["how"], ""))) for x in log[-6:])
        self.share_button.visible = bool(window.navigator.share)

    def _due(self):
        return "%s-%02d" % (self.ym, int(self.t["due_day"] or 1))

    def _write(self):
        fr, s = self.lang == "fr", self.s
        self.fr_button.classes["on"], self.en_button.classes["on"] = fr, not fr
        cur = (gl.data().get("prefs") or {}).get("currency") or "CAD"

        def m(v):
            return tal.money_fr(v) if fr and cur in ("CAD", "USD") else gl.money(v, cents=True)

        def day(iso):
            return (tal.date_fr if fr else tal.date_en)(tal.day(iso)).rsplit(tal.NB if fr else " ", 1)[0]
        y, mo = self.ym.split("-")
        month = (tal.MOIS if fr else tal.MONTHS)[int(mo) - 1] + " " + y
        p = (gl.plan()["nudge"].get(self.t["id"], {}).get(self.ym) or {}).get("promise")
        home = self.t["property_name"] + (", " + self.t["unit"] if self.t.get("unit") else "")
        self.text_box.text = nudge.text(self.tone, self.lang, self._name, home, month, day(self._due()), m(s["left"]), m(s["got"]), day(p["date"]) if p else "", (state.me() or {}).get("name") or "")

    def _lang(self, lang):
        self.lang = lang
        state.store_set("nudge.lang", lang)
        self._write()

    def fr_click(self, event):
        self._lang("fr")

    def en_click(self, event):
        self._lang("en")

    def _log(self, how):
        r = state.call("log_nudge", self.t["id"], self.ym, self.tone, how)
        if r:
            gl.plan()["nudge"][self.t["id"]] = r["nudge"]
            self._changed = True
            self._draw()

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        if gl.copy_text(self.text_box.text, "Copied. Paste it where you usually write to " + self._name + "."):
            self._log("copied")

    @handle("share_button", "click")
    def share_button_click(self, **event_args):
        how = str(window.GLDoc.share("", self.text_box.text) or "")
        if how:
            self._log(how)

    @handle("post_button", "click")
    def post_button_click(self, **event_args):
        if not (self.text_box.text or "").strip():
            return
        if confirm("It goes into the sealed record you share with %s, and nobody can take it out later." % self._name, title="Post this on their page?",
                   buttons=[("Cancel", False), ("Post it", True)], role="app-dialog") and state.call("landlord_post", self.t["id"], self.text_box.text):
            self._log("posted")
            state.toast("Posted in the record", "ok")

    def _promise(self, day):
        r = state.call("save_promise", self.t["id"], self.ym, day, self.amount_box.text or None, self.note_box.text or "")
        if r:
            gl.plan()["nudge"][self.t["id"]] = r["nudge"]
            self.raise_event("x-close-alert", value=True)
            state.toast("Noted. No reminder before " + gl.fmt_date(day, "dm") + "." if day else "Agreed day removed", "ok")

    @handle("day_button", "click")
    def day_button_click(self, **event_args):
        if not self.day_box.text:
            state.toast("Pick the day you agreed on.", "error")
            return
        self._promise(self.day_box.text)

    @handle("clear_button", "click")
    def clear_button_click(self, **event_args):
        self._promise(None)

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=self._changed)
