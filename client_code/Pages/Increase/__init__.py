import json

from anvil import *
from anvil.js import window

from ._anvil_designer import IncreaseTemplate
from ... import gl, router, state, tal

MONEY = ("rent", "homes_rent", "shops_rent", "other_income", "homes", "tax", "tax_was", "school", "school_was", "ins", "ins_was")
WORDS = ("tenants", "address", "landlord", "landlord_address", "phone", "other")
HOWS = [("Handed over, signed for", "hand"), ("Registered mail", "mail"), ("Bailiff", "bailiff"), ("Email, with proof it arrived", "email"), ("Another way, with proof", "other")]
HOW_SAID = {"hand": "handed over", "mail": "by registered mail", "bailiff": "by bailiff", "email": "by email", "other": "another way"}
STORE = "increase.public"
# An invented triplex, so a visitor sees a full calculation at once. The page says it is an example.
EXAMPLE = {"rent": "1200", "homes": "3", "homes_rent": "3450", "tax": "5240", "tax_was": "4890", "school": "402", "school_was": "391", "ins": "3380", "ins_was": "2960",
           "works": [{"what": "New front stairs", "cost": "6800", "help": "", "homes": "3", "mine": True}]}


class Increase(IncreaseTemplate):
    """#increase (anyone: an example, numbers stay in the browser) and #increase/<tenancyId> (the owner's own: filled in from the ledger).
    The yearly rent increase in Qu\u00e9bec: the Tribunal's calculation step by step (tal.py), when the notice may be given, the notice in French
    with an English reading copy, and what happened after it was given. It drafts; the owner prints and gives the notice. Other places: not covered."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        self.t: dict = {}
        self.inc: dict = {}
        self._works, self._n, self._asked, self._trial, self._lang = [], 0, 0.0, False, "fr"
        arg = args[0] if args else ""
        self.member = bool(state.me())
        self.kind_box.items = [(label, key) for key, label in tal.LEASES]
        self.how_box.items = HOWS
        for b in (self.start_box, self.until_box, self.given_box):
            state.set_control_attr(b, "type", "date")
        for k in MONEY:
            state.set_control_attr(self._box(k), "inputmode", "decimal")
        for b in (self.base_box, self.ask_box):
            state.set_control_attr(b, "inputmode", "decimal")
        for k, n in (("tenants", 120), ("address", 160), ("landlord", 80), ("landlord_address", 160), ("phone", 40), ("other", 400)):
            state.set_control_attr(self._box(k), "maxlength", n)
        if self.member:
            gl.load()
            self._homes(arg)
        else:
            gl.set_currency("CAD")
        self.pick_part.visible = self.member and len(self.home_box.items or []) > 1
        self.guest_part.visible = not self.member
        elsewhere = self.member and gl.region() != "qc"
        self.region_part.visible = elsewhere
        self._fill(arg)
        for b in [self._box(k) for k in MONEY + WORDS] + [self.kind_box]:
            b.set_event_handler("change", self._changed)
        self.works_panel.add_event_handler("x-edit", self._changed)
        self.works_panel.add_event_handler("x-remove", self._drop_work)
        d = self.dom_nodes
        for name, url in (("u_rates", tal.URL_RATES), ("u_rates2", tal.URL_RATES), ("u_tool", tal.URL_TOOL), ("u_notice", tal.URL_NOTICE), ("u_model", tal.URL_MODEL)):
            self._link(name).setAttribute("href", url)
        d["checked"].textContent = tal.date_en(tal.day(tal.CHECKED))
        self._calc()

    def _link(self, name):
        d = self.dom_nodes
        return {"u_rates": d["u_rates"], "u_rates2": d["u_rates2"], "u_tool": d["u_tool"], "u_notice": d["u_notice"], "u_model": d["u_model"]}[name]

    def _box(self, key):
        return getattr(self, key + "_box")

    # ---------------------------------------------------------------- whose rent, and the numbers to start from
    def _homes(self, arg):
        tens = [t for t in gl.data()["tenancies"] if t["status"] == "active"]
        self.t = next((t for t in tens if t["id"] == arg), {})
        self.home_box.items = [(t["tenant_name"] + ", " + t["property_name"] + (" " + t["unit"] if t.get("unit") else ""), t["id"]) for t in tens] + [("Another home (nothing is saved)", "")]
        self.home_box.selected_value = self.t["id"] if self.t else ""

    def _fill(self, arg):
        v: dict = {}
        t = self.t
        if t:
            self.inc = gl.plan()["increase"].get(t["id"]) or {}
            end = (t.get("end_date") or "")[:10]
            kind = self.inc.get("lease") or tal.lease_kind(tal.day(t.get("start_date")), tal.day(end))
            start = tal.day(gl.add_days(end, 1)) if end and end >= gl.today() else self._next_start(kind)
            if self.inc.get("start", "") > gl.today() and not self.inc.get("applied"):
                start = tal.day(self.inc["start"])
            v = self._from_ledger(t, start)
            old = self.inc.get("inputs")
            if old and not self.inc.get("applied"):
                v = dict((k, _n(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else x) for k, x in old.items())
                v["works"] = [{"what": w["what"], "cost": _n(w["cost"]), "help": _n(w["help"]), "homes": _n(w["homes"]), "mine": w["mine"]} for w in old.get("works") or []]
                self._trial = bool(old.get("trial"))
                worked_out = tal.calc(dict(old))["new"]
                if self.inc.get("new") and abs(self.inc["new"] - worked_out) >= 0.005:
                    self._asked = self.inc["new"]
        else:
            kind, start = "long", self._next_start("long")
            saved = state.store_get(STORE, None)
            v = json.loads(saved) if isinstance(saved, str) else dict(EXAMPLE)
            if arg.startswith("rent="):
                v["rent"] = "".join(ch for ch in arg[5:15] if ch.isdigit() or ch == ".")
            kind = str(v.get("kind") or kind)
            start = tal.day(v.get("start")) or start
            if start <= tal.day(gl.today()):
                start = self._next_start(kind)
            self._trial = v.get("trial", True)
        self.example_note.visible = not t and v.get("rent") == EXAMPLE["rent"] and v.get("tax") == EXAMPLE["tax"]
        for k in MONEY + WORDS:
            self._box(k).text = str(v.get(k) or "")
        self._works = []
        for w in v.get("works") or []:
            self._n += 1
            self._works.append(dict(w, key=self._n))
        self.works_panel.items = self._works
        self.kind_box.selected_value = kind
        self.start_box.text = start.isoformat()
        self.until_box.text = self.inc.get("until") or ("" if kind in ("open", "room") else gl.add_days(gl.add_months(start.isoformat(), 12), -1))
        r = tal.rate(start)
        self.base_box.text = "" if r["known"] else (_n(tal.latest()["base"]) if self._trial else str(v.get("base") or ""))
        self._ledger_note(bool(t) and not self.inc.get("inputs"))

    def _next_start(self, kind):
        """The next start a notice can still reach: 1 July for a 12-month lease, otherwise the first of a month."""
        now = tal.day(gl.today())
        d = now.replace(day=1)
        for _ in range(30):
            d = tal.add_months(d, 1)
            if (kind != "long" or d.month == 7) and tal.window(kind, d)[1] >= now:
                return d
        return d

    def _from_ledger(self, t, start):
        """What the app already knows about this home: rents, taxes, insurance and last year's improvements of its building."""
        p = gl.prop(t["property_id"]) or {}
        same = [x for x in gl.data()["tenancies"] if x["property_id"] == t["property_id"] and x["status"] == "active"]
        y = tal.period(start)
        rows = [e for e in gl.data()["ledger"] if e.get("property_id") == t["property_id"] and e["kind"] == "expense"]

        def bills(cat, year, school=None):
            return [e["amount"] for e in rows if e["category"] == cat and e["date"][:4] == str(year)
                    and (school is None or school == any(w in (e.get("memo") or "").lower() for w in ("school", "scolaire")))]

        def paid(cat, year, school=None):
            return _n(sum(bills(cat, year, school)))

        def before(cat, year, school=None):
            """The year before, only when it has as many payments: a half-kept year would look like a huge rise."""
            return paid(cat, year, school) if len(bills(cat, year, school)) == len(bills(cat, year + 1, school)) else ""
        homes = max(1, len(same))
        v = {"rent": _n(t["rent"]), "homes": str(homes), "homes_rent": _n(sum(x["rent"] or 0 for x in same)),
             "tax": paid("property_tax", y, False), "tax_was": before("property_tax", y - 1, False), "school": paid("property_tax", y, True), "school_was": before("property_tax", y - 1, True),
             "ins": paid("insurance", y - 1), "ins_was": before("insurance", y - 2), "tenants": t["tenant_name"],
             "address": (p.get("address") or p.get("name") or "") + (", " + t["unit"] if t.get("unit") else ""), "landlord": (state.me() or {}).get("name") or ""}
        v["works"] = [{"what": e.get("memo") or "Improvement", "cost": _n(e["amount"]), "help": "", "homes": str(homes), "mine": True}
                      for e in rows if e["category"] == "capital" and e["date"][:4] == str(y - 1)][:12]
        return v

    def _ledger_note(self, on):
        self.ledger_note.visible = on

    @handle("home_box", "change")
    def home_box_change(self, **event_args):
        router.go("increase", *([self.home_box.selected_value] if self.home_box.selected_value else []))

    @handle("region_button", "click")
    def region_button_click(self, **event_args):
        prefs = dict(gl.data().get("prefs") or {}, region="qc")
        if state.call("save_prefs", prefs):
            state.toast("Your rentals are set to Qu\u00e9bec", "ok")
            router.show()

    @handle("add_work", "click")
    def add_work_click(self, **event_args):
        if len(self._works) >= 12:
            state.toast("That's 12 already. Put small ones together on one line.")
            return
        self._n += 1
        self._works = self._works + [{"key": self._n, "what": "", "cost": "", "help": "", "homes": self.homes_box.text or "1", "mine": True}]
        self.works_panel.items = self._works
        state.focus(getattr(self.works_panel.get_components()[-1], "what_box"))

    def _drop_work(self, key, **event_args):
        self._works = [w for w in self._works if w["key"] != key]
        self.works_panel.items = self._works
        self._changed()
        state.focus(self.add_work)

    @handle("clear_button", "click")
    def clear_button_click(self, **event_args):
        for k in MONEY + WORDS:
            self._box(k).text = ""
        self._works, self._asked = [], 0.0
        self.works_panel.items = []
        self._changed()
        state.focus(self.rent_box)

    # ---------------------------------------------------------------- changes
    @handle("start_box", "change")
    def start_box_change(self, **event_args):
        d = tal.day(self.start_box.text)
        if d and self.kind_box.selected_value not in ("open", "room"):
            self.until_box.text = gl.add_days(gl.add_months(d.isoformat(), 12), -1)
        self._changed()

    @handle("until_box", "change")
    def until_box_change(self, **event_args):
        self._changed()

    @handle("base_box", "change")
    def base_box_change(self, **event_args):
        self._trial = False
        self._changed()

    @handle("trial_button", "click")
    def trial_button_click(self, **event_args):
        self._trial = True
        self.base_box.text = _n(tal.latest()["base"])
        self._changed()

    @handle("ask_box", "change")
    def ask_box_change(self, **event_args):
        v = gl.num(self.ask_box.text)
        self._asked = v if v > 0 else 0.0
        self._calc(typing=True)

    @handle("ask_reset", "click")
    def ask_reset_click(self, **event_args):
        self._asked = 0.0
        self._calc()

    def _changed(self, **event_args):
        self._calc()
        if not self.member:
            v = dict((k, self._box(k).text or "") for k in MONEY + WORDS)
            v.update(works=[dict((k, w[k]) for k in ("what", "cost", "help", "homes", "mine")) for w in self._works], kind=self.kind_box.selected_value, start=self.start_box.text,
                     trial=self._trial, base=self.base_box.text or "")
            state.store_set(STORE, json.dumps(v))

    def _inputs(self):
        v = dict((k, max(0, gl.num(self._box(k).text))) for k in MONEY)
        v["works"] = [{"what": w["what"], "cost": gl.num(w["cost"]), "help": gl.num(w["help"]), "homes": gl.num(w["homes"]) or 1, "mine": bool(w["mine"])} for w in self._works]
        v.update((k, (self._box(k).text or "").strip()) for k in WORDS)
        start = tal.day(self.start_box.text)
        r = tal.rate(start) if start else {"base": None, "known": False}
        v["base"] = r["base"] if r["known"] else max(0, gl.num(self.base_box.text))
        v["trial"] = bool(self._trial and not r["known"])
        return v

    # ---------------------------------------------------------------- the sum
    def _calc(self, typing=False):
        d, v, start = self.dom_nodes, self._inputs(), tal.day(self.start_box.text)
        r = tal.rate(start) if start else {"base": None, "known": False, "year": 0}
        self.known_part.visible, self.unknown_part.visible = bool(r["known"]), bool(start is not None and not r["known"])
        if r["known"]:
            d["base"].textContent = "%s%%" % _n(r["base"])
            row = next(x for x in tal.RATES if x["from"] <= start.isoformat() <= x["to"])
            d["base_for"].textContent = "for leases that start from %s to %s" % (tal.date_en(tal.day(row["from"])), tal.date_en(tal.day(row["to"])))
        elif start:
            last = tal.latest()
            old = start.isoformat() < tal.RATES[0]["from"]
            d["base_wait"].textContent = ("Leases that started before %s followed another method, which this page doesn't do." % tal.date_en(tal.day(tal.RATES[0]["from"])) if old else
                                          "The Tribunal's figure for leases that start on %s wasn't published when we last checked (%s). It usually comes out in January. Enter it here once it is out." % (
                                              tal.date_en(start), tal.date_en(tal.day(tal.CHECKED))))
            self.trial_button.text = "Try it with the last one, %s%%" % _n(last["base"])
            self.trial_button.visible = not self._trial
        ys = tal.years(start) if start else None
        if ys:
            for name, text in (("y_tax", ys["tax"][0]), ("y_tax2", ys["tax"][1]), ("y_school", ys["school"][0]), ("y_school2", ys["school"][1]), ("y_ins", ys["ins"][0]), ("y_ins2", ys["ins"][1])):
                self._year(name).textContent = text
            d["y_work"].textContent = ys["work"]
        out = tal.calc(v)
        ready = bool(v["rent"] and v["base"] and start)
        self.v, self.out, self.start = v, out, start
        self.sum_part.visible, self.wait_part.visible = ready, not ready
        d["wait_text"].textContent = "Enter the rent now." if not v["rent"] else "Choose the day the new rent starts." if not start else "Waiting for the Tribunal's percentage: enter it, or try the last one."
        if ready:
            self._sum(v, out, typing)
        self._window(start)
        self._notice(ready)
        self._after()

    def _year(self, name):
        d = self.dom_nodes
        return {"y_tax": d["y_tax"], "y_tax2": d["y_tax2"], "y_school": d["y_school"], "y_school2": d["y_school2"], "y_ins": d["y_ins"], "y_ins2": d["y_ins2"]}[name]

    def _sum(self, v, out, typing):
        d = self.dom_nodes
        d["now"].textContent, d["new"].textContent = gl.money(v["rent"]), gl.money(out["new"])
        d["pct"].textContent = "%s a month, %+.1f%%" % (gl.signed(out["new"] - v["rent"]), out["pct"])
        self.trial_note.visible = v["trial"]
        names = {"base": "Base percentage", "tax": "Municipal tax", "school": "School tax", "ins": "Insurance", "work": "Major work"}
        amounts = [x["amount"] for x in out["rows"]]
        low, run = 0.0, 0.0
        high = 0.0
        for a in amounts:
            run += a
            low, high = min(low, run), max(high, run)
        span, run, rows = max(high - low, 0.01), 0.0, []
        for x in out["rows"]:
            a, why = x["amount"], x["why"]
            text = {"base": "%s%% of %s" % (_n(v["base"]), gl.money(v["rent"], cents=True)), "skip": "Nothing entered",
                    "work": "5% a year of the cost, this home's share", "same": "Same bill as the year before",
                    "within": "Up %.1f%%, inside the base percentage: nothing to add" % x.get("change", 0),
                    "over": "Up %.1f%%: only the part above %s%% counts, this home's %.1f%% share" % (x.get("change", 0), _n(v["base"]), x.get("share", 0) * 100),
                    "down": "Down %.1f%%: the drop comes off, this home's %.1f%% share" % (abs(x.get("change", 0)), x.get("share", 0) * 100)}[why]
            jump = x.get("change", 0) > 40
            if jump:
                text = "Up %.1f%%. That's a big jump: check that both years have every bill" % x["change"]
            if x["key"] in out["problems"]:
                text = "Enter both years, or this line stays at zero"
            a0, a1 = (run, run + a) if a >= 0 else (run + a, run)
            rows.append({"label": names[x["key"]], "why": text, "amount": gl.signed(a, cents=True), "left": (a0 - low) / span * 100, "width": (a1 - a0) / span * 100,
                         "cls": ("none" if not a else "down" if a < 0 else "up") + (" ask" if x["key"] in out["problems"] or jump else "")})
            run += a
        self.rows_panel.items = rows
        d["exact"].textContent = "%s in all, rounded to the dollar as the Tribunal does" % gl.signed(out["total"], cents=True)
        if not typing:
            self.ask_box.text = _n(self._asked if self._asked else out["new"])
        ask = self._ask()
        off = ask - out["new"]
        self.ask_reset.visible = abs(off) >= 0.5
        d["ask_say"].textContent = ("Less than the calculation gives. That's your choice to make." if off <= -0.5 else
                                    "%s more than the calculation gives. Your tenant can refuse any increase, and the Tribunal would work from the figures." % gl.money(off) if off >= 0.5 else "")

    def _ask(self):
        return self._asked if self._asked else self.out["new"]

    # ---------------------------------------------------------------- when
    def _window(self, start):
        d = self.dom_nodes
        self.when_part.visible = bool(start)
        if not start:
            return
        kind, now = self.kind_box.selected_value or "long", tal.day(gl.today())
        w = tal.window_state(kind, start, now)
        a, b, s = w["from"], w["to"], w["state"]
        d["when_h"].textContent = {"open": "You can give it now", "early": "Too early: from %s" % tal.date_en(a), "late": "The time for this start has passed"}[s]
        d["when_text"].textContent = {
            "open": "Your tenant should have it in hand by %s (%s left)." % (tal.date_en(b), state.plural(w["days"], "day")),
            "early": "Your tenant should receive it from %s to %s." % (tal.date_en(a), tal.date_en(b)),
            "late": "It had to arrive from %s to %s. Without a notice in time the lease renews on the same terms. Choose a later start for the next one." % (tal.date_en(a), tal.date_en(b))}[s]
        d["when"].className = "ri-when " + s
        first = min(now, a).toordinal() - 10
        total = float(max(start, now).toordinal() + 5 - first)

        def at(day):
            return (day.toordinal() - first) / total * 100
        d["w_span"].style.left, d["w_span"].style.width = "%.2f%%" % at(a), "%.2f%%" % (at(b) - at(a))
        d["w_now"].style.left, d["w_start"].style.left = "%.2f%%" % at(now), "%.2f%%" % at(start)
        d["w_bar"].setAttribute("aria-label", "Notice from %s to %s, new rent from %s" % (tal.date_en(a), tal.date_en(b), tal.date_en(start)))
        self.until_field.visible = kind != "open"

    # ---------------------------------------------------------------- the notice
    def _parts(self, lang):
        v = self.v
        return tal.notice(dict(v, new=self._ask(), start=self.start, until=tal.day(self.until_box.text) if self.kind_box.selected_value != "open" else None, date=None), lang)

    def _notice(self, ready):
        can = ready and not self.v["trial"]
        self.sheet_part.visible = ready
        self.trial_sheet.visible = ready and not can
        self.print_button.enabled = self.copy_button.enabled = can
        self.save_button.visible = bool(self.t)
        for b, k in ((self.fr_button, "fr"), (self.en_button, "en")):
            b.classes["on"] = self._lang == k
            state.set_attr(b, "aria-pressed", "true" if self._lang == k else "false")
        self.en_note.visible = self._lang == "en"
        if ready:
            self.dom_nodes["sheet"].innerHTML = _html(self._parts(self._lang))
            self.dom_nodes["sheet"].setAttribute("lang", self._lang)

    def fr_click(self, event):
        self._lang = "fr"
        self._notice(self.sheet_part.visible)

    def en_click(self, event):
        self._lang = "en"
        self._notice(self.sheet_part.visible)

    def _ready_to_use(self):
        """The notice needs its names and dates; say which are missing instead of printing blanks without a word."""
        until = tal.day(self.until_box.text)
        if self.kind_box.selected_value != "open" and until and until <= self.start:
            state.toast("The new lease has to end after it starts.", "error")
            return False
        missing = [label for k, label in (("tenants", "tenant"), ("address", "address of the home"), ("landlord", "your name"), ("landlord_address", "your address")) if not self.v[k]]
        if missing:
            return confirm("Still empty: " + ", ".join(missing) + ". There will be a line to fill in by hand.", title="Go ahead with blanks?",
                           buttons=[("Fill them in", False), ("Go ahead", True)], role="app-dialog")
        return True

    @handle("print_button", "click")
    def print_button_click(self, **event_args):
        if self._ready_to_use():
            self._save(quiet=True)
            window.GLDoc.print(_html(self._parts("fr")), "Avis d\u2019augmentation de loyer")

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        if self._ready_to_use():
            self._save(quiet=True)
            gl.copy_text(tal.notice_text(self._parts("fr")), "French notice copied")

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        if self._save():
            state.toast("Saved. Only you see it.", "ok")

    def _save(self, quiet=False):
        if not self.t or not self.start or not self.out["new"]:
            return False
        if self.inc.get("notice") and not self.inc.get("applied") and quiet:
            return False  # a notice is already out: printing it again must not change what was written down
        r = state.call("save_increase", self.t["id"], self.v, self._ask(), self.start.isoformat(), self.until_box.text or None, self.kind_box.selected_value)
        if r:
            self.inc = r["increase"]
        return bool(r)

    # ---------------------------------------------------------------- after it was given
    def _after(self):
        self.after_part.visible = bool(self.t) and bool(gl.plan()["ready"])
        if not self.after_part.visible:
            return
        d, inc, now = self.dom_nodes, self.inc, gl.today()
        n, a = inc.get("notice"), inc.get("answer")
        is_open = bool(n) and not inc.get("applied")
        self.log_part.visible = not is_open
        self.answer_part.visible = is_open and not a
        self.done_part.visible = is_open and bool(a)
        self.link_line.visible = False
        if not self.given_box.text:
            self.given_box.text = now
        self.log_button.enabled = self.sum_part.visible and not self.v["trial"]
        who = gl.first_name(self.t["tenant_name"])
        if not is_open:
            d["after_h"].textContent = "Once you have given it"
            d["after_text"].textContent = ("Last notice: %s from %s, in place. " % (gl.money(n["new"]), gl.fmt_date(n["start"])) if n else "") + \
                "Write down the day %s received it. It goes into the record you share, and the app counts the month for the answer." % who
            return
        by = tal.reply_by(tal.day(n["given"])).isoformat()
        said = "%s received it on %s, %s: %s to %s from %s." % (who, gl.fmt_date(n["given"]), HOW_SAID.get(n["how"], ""), gl.money(n["rent"]), gl.money(n["new"]), gl.fmt_date(n["start"]))
        if not a:
            d["after_h"].textContent = "Answer due by " + gl.fmt_date(by) if by >= now else "The month to answer is over"
            d["after_text"].textContent = said + (" No answer within the month counts as a yes." if by >= now else " No answer counts as a yes: write down what happened.")
            self.a_none.enabled = by < now
            return
        what = a["what"]
        self.apply_button.visible = what in ("accepted", "none") and n["start"] <= now
        self.link_line.visible = what == "refused"
        d["after_h"].textContent = {"accepted": who + " accepted", "none": "No answer within the month: accepted", "refused": who + " refused", "leaving": who + " is leaving"}[what]
        if what == "refused":
            last = tal.reply_by(tal.day(a["on"])).isoformat()
            text = ("You have until %s to ask the Tribunal to set the rent. If you don't, the lease renews at %s." % (gl.fmt_date(last), gl.money(n["rent"])) if last >= now else
                    "The month to ask the Tribunal is over. Without an application the lease renews at %s." % gl.money(n["rent"]))
        elif what == "leaving":
            text = "The home is free from %s." % gl.fmt_date(n["start"])
        else:
            text = "The new rent starts on %s. Put it in place then, so the rent roll asks for the right amount." % gl.fmt_date(n["start"]) if n["start"] > now else "The new rent has started."
        d["after_text"].textContent = said + " " + text

    def _step(self, fn, *args):
        r = state.call(fn, self.t["id"], *args)
        if r:
            gl.load()
            self.t = gl.tenancy(self.t["id"]) or {}
            self.inc = r["increase"]
            self._after()
            getattr(self.dom_nodes["after_h"], "focus")()
        return r

    @handle("log_button", "click")
    def log_button_click(self, **event_args):
        given = tal.day(self.given_box.text)
        if given is None:
            state.toast("Enter the day your tenant received it.", "error")
            return
        a, b = tal.window(self.kind_box.selected_value, self.start)
        if not a <= given <= b and not confirm("For this lease the notice should arrive from %s to %s. One that arrives outside that time may not count." % (tal.date_en(a), tal.date_en(b)),
                                               title="Write it down anyway?", buttons=[("Cancel", False), ("Write it down", True)], role="app-dialog"):
            return
        self.log_button.enabled = False
        try:
            if self._save() and self._step("log_notice", self.given_box.text, self.how_box.selected_value, self._ask(), self.start.isoformat(), self.until_box.text or None):
                state.toast("Written into the record", "ok")
        finally:
            self.log_button.enabled = True

    @handle("a_yes", "click")
    def a_yes_click(self, **event_args):
        self._step("notice_answer", "accepted", gl.today())

    @handle("a_no", "click")
    def a_no_click(self, **event_args):
        self._step("notice_answer", "refused", gl.today())

    @handle("a_leave", "click")
    def a_leave_click(self, **event_args):
        self._step("notice_answer", "leaving", gl.today())

    @handle("a_none", "click")
    def a_none_click(self, **event_args):
        self._step("notice_answer", "none", gl.today())

    @handle("undo_button", "click")
    def undo_button_click(self, **event_args):
        self._step("notice_answer", "undo")

    @handle("apply_button", "click")
    def apply_button_click(self, **event_args):
        n = self.inc["notice"]
        if confirm("The rent becomes %s a month. The record notes the change." % gl.money(n["new"]), title="Put the new rent in place?",
                   buttons=[("Cancel", False), ("Put it in place", True)], role="app-dialog") and self._step("apply_notice"):
            state.toast("New rent in place", "ok")


def _html(parts):
    """The notice for the page and the printer."""
    out = []
    for kind, text in parts:
        tag = "h1" if kind == "title" else "p"
        out.append("<%s%s>%s</%s>" % (tag, "" if kind in ("title", "p") else ' class="%s"' % kind, gl.esc(text), tag))
    return "".join(out)


def _n(v):
    """A number as people type it: 1200, 3.1, 163.81; '' for zero."""
    v = float(v or 0)
    return "" if not v else ("%.2f" % v).rstrip("0").rstrip(".")
