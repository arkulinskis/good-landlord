from anvil import *

from ._anvil_designer import WhatIfTemplate
from ... import gl, state, whatif

BOXES = ("value", "sell_pct", "growth", "rent_growth", "cost_growth", "invest", "penalty", "loan_pct", "new_rate", "new_years", "costs")
ROADS = [("keep", "Keep it"), ("sell", "Sell now"), ("refi", "Refinance")]


class WhatIf(WhatIfTemplate):
    """Deal check: keep, sell or refinance (whatif.py). load(property_id) starts from the owner's own books; every assumption is on the page and
    can be changed; "Keep these numbers" remembers them. No tax in the sums, and the text says so."""

    def __init__(self, **properties):
        self.pid: str = ""
        self._base: dict = {}
        super().__init__(**properties)
        for k in BOXES:
            b = getattr(self, k + "_box")
            state.set_control_attr(b, "inputmode", "decimal")
            b.set_event_handler("change", self._changed)
        self.s_years.setup(1, 25, 1, 5, "1 year", "25 years")
        self.s_years.add_event_handler("change", self._changed)

    def load(self, pid):
        self.pid = pid
        m, p, kept = gl.metrics(pid), gl.prop(pid) or {}, gl.plan()["whatif"].get(pid) or {}
        plans = [x for x in gl.data()["mortgages"] if x["property_id"] == pid]
        rate = plans[0]["rate"] if plans else 5
        self._base = {"balance": m["balance"], "pay": m["mortMonthly"], "rate": rate, "rent": m["rent"] + m["otherMonthly"], "month_costs": m["opexMonthly"],
                      "compounding": plans[0].get("compounding") if plans else (gl.data().get("prefs") or {}).get("compounding")}
        have = round(m["balance"] / m["value"] * 100) if m["value"] else 0
        v = {"value": m["value"], "sell_pct": m["sellPct"], "growth": p["appreciation"] if p.get("appreciation") is not None else 2, "rent_growth": 2, "cost_growth": 2.5, "invest": 3, "penalty": 0,
             "loan_pct": min(80, max(65, have)), "new_rate": rate, "new_years": 25, "costs": 2500}
        v.update((k, x) for k, x in kept.items() if k in v)
        for k in BOXES:
            getattr(self, k + "_box").text = ("%.2f" % float(v[k])).rstrip("0").rstrip(".") or "0"
        self.s_years.value = kept.get("years") or 5
        b = self._base
        self.dom_nodes["from_books"].textContent = "From your books: rent and other income %s, costs %s, loan payments %s a month, %s owed at %g%%." % (
            gl.money(b["rent"]), gl.money(b["month_costs"]), gl.money(b["pay"]), gl.money(b["balance"]), rate)
        self._changed()

    def _num(self, key):
        """A typed number; a minus sign counts (prices can fall)."""
        t = (getattr(self, key + "_box").text or "").strip()
        return gl.num(t)

    def _changed(self, **event_args):
        years = int(self.s_years.value or 5)
        self.s_years.shown = state.plural(years, "year")
        v, b = dict((k, self._num(k)) for k in BOXES), self._base
        i = {"value": max(0, v["value"]), "balance": b["balance"], "pay": b["pay"], "rate": b["rate"], "rent": b["rent"], "costs": b["month_costs"], "sell_pct": min(30, max(0, v["sell_pct"])),
             "growth": _in(v["growth"], -15, 20), "rent_growth": _in(v["rent_growth"], -10, 20), "cost_growth": _in(v["cost_growth"], -10, 20), "invest": _in(v["invest"], -10, 20), "years": years,
             "compounding": b["compounding"] or "semiannual", "loan_pct": _in(v["loan_pct"], 0, 95), "new_rate": _in(v["new_rate"], 0, 25), "new_years": _in(v["new_years"], 1, 40),
             "refi_costs": max(0, v["costs"]), "penalty": max(0, v["penalty"])}
        r = whatif.compare(i)
        self._years = years
        html = []
        best = max(ROADS, key=lambda x: r[x[0]]["total"])[0]
        for key, label in ROADS:
            x = r[key]
            rows = [("In hand today", x["now"])] if key != "keep" else []
            if key != "sell":
                rows += [("Each month, to start", x["monthly"]), ("From the months", x["cash"]), ("If sold at the end", x["end"])]
            rows += [("Growth on money put aside", x["invested"])]
            html.append("<div class='wi-road %s%s'><h3><i></i>%s</h3><b class='num'>%s</b><span class='small muted'>after %s</span><dl>%s</dl></div>" % (
                key, " best" if key == best else "", label, gl.money(x["total"]), state.plural(years, "year"),
                "".join("<div><dt>%s</dt><dd class='num'>%s</dd></div>" % (a, gl.signed(n) if a != "If sold at the end" else gl.money(n)) for a, n in rows)))
        d = self.dom_nodes
        d["roads"].innerHTML = "".join(html)
        order = sorted(ROADS, key=lambda x: -r[x[0]]["total"])
        gap = r[order[0][0]]["total"] - r[order[1][0]]["total"]
        near = gap < 0.03 * max(1, abs(r[order[0][0]]["total"]))
        text = ("%s and %s come out about the same. The assumptions decide, so look at those." % (order[0][1], order[1][1].lower()) if near else
                "With these assumptions \u201c%s\u201d ends %s ahead of \u201c%s\u201d." % (order[0][1], gl.money(gap), order[1][1]))
        if r["refi"]["now"] < 0:
            text += " The new loan is smaller than what you owe plus the costs: you'd have to add %s." % gl.money(-r["refi"]["now"])
        elif r["refi"]["monthly"] < 0:
            text += " After refinancing the rent no longer covers the month: %s." % gl.signed(r["refi"]["monthly"])
        d["say"].textContent = text
        d["chart"].innerHTML = _chart(r, years)
        d["chart"].setAttribute("aria-label", "What you would have, year by year. After %d years: %s" % (years, ", ".join("%s %s" % (n, gl.money(r[k]["total"])) for k, n in ROADS)))

    @handle("keep_button", "click")
    def keep_button_click(self, **event_args):
        v = dict((k, self._num(k)) for k in ("growth", "rent_growth", "loan_pct", "new_rate", "new_years", "costs", "invest", "penalty"))
        r = state.call("save_whatif", self.pid, dict(v, years=int(self.s_years.value)))
        if r:
            gl.plan()["whatif"][self.pid] = r["whatif"]
            state.toast("Kept for next time", "ok")


def _in(v, lo, hi):
    return max(lo, min(hi, v))


def _chart(r, years):
    """Three lines, one per road, each named at its end."""
    w, h, left, right, top, bottom = 640.0, 250.0, 62.0, 92.0, 12.0, 26.0
    every = [p for k, _ in ROADS for p in r[k]["points"]]
    lo, hi = min(0, min(every)), max(every + [1])
    span = float(hi - lo) or 1.0
    step = _step(span)

    def x(i):
        return left + (w - left - right) * i / float(years)

    def y(v):
        return top + (h - top - bottom) * (1 - (v - lo) / span)
    out = []
    t = int(lo / step) * step
    while t <= hi:
        out.append("<line x1='%.1f' x2='%.1f' y1='%.1f' y2='%.1f' class='grid%s'/><text x='%.1f' y='%.1f' class='tick' text-anchor='end'>%s</text>" % (left, w - right, y(t), y(t), " zero" if not t else "", left - 8, y(t) + 4, gl.money(t, short=True)))
        t += step
    for i in sorted(set([0, years // 2 if years > 3 else 0, years])):
        out.append("<text x='%.1f' y='%.1f' class='tick' text-anchor='middle'>%s</text>" % (x(i), h - 6, "Today" if not i else "Year %d" % i))
    ends = sorted([(y(r[k]["points"][-1]), k, name) for k, name in ROADS])
    spots = [float(e[0]) for e in ends]
    for a, b in ((0, 1), (1, 2)):
        spots[b] = max(spots[b], spots[a] + 15)
    for k, _ in ROADS:
        out.append("<path class='%s' d='M%s'/>" % (k, " L".join("%.1f %.1f" % (x(i), y(v)) for i, v in enumerate(r[k]["points"]))))
    for yy, (_, k, name) in zip(spots, ends):
        out.append("<text x='%.1f' y='%.1f' class='name'>%s</text>" % (w - right + 8, yy + 4, name))
    return "<svg viewBox='0 0 %d %d' aria-hidden='true'>%s</svg>" % (w, h, "".join(out))


def _step(span):
    s = 1.0
    while span / s > 6:
        s *= 10
    return s / 2 if span / s < 1.5 else s if span / s < 6 else s * 2
