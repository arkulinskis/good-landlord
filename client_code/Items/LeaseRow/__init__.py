from anvil import *

from ._anvil_designer import LeaseRowTemplate
from ... import gl, router


class LeaseRow(LeaseRowTemplate):
    """One lease on the 18-month timeline (Components/LeasesPanel). item = {t, s: gl.lease_state, since: (n, first month, changed before that),
    months, new: the rent with the slider's change or None}. Raises x-plan (tenancy=)."""

    def __init__(self, **properties):
        super().__init__(**properties)
        t, s, d = self.item["t"], self.item["s"], self.dom_nodes
        d["name"].textContent = t["tenant_name"]
        d["name"].setAttribute("href", router.href("tenancy", t["id"]))
        d["where"].textContent = t["property_name"] + (", " + t["unit"] if t.get("unit") else "")
        start = gl.today()[:8] + "01"
        total = gl.days_between(start, gl.add_months(start, self.item["months"]))

        def at(day):
            return max(0, min(100, gl.days_between(start, day) / total * 100))
        now = at(gl.today())
        end = at(s["end"]) if s["end"] else 100
        d["bar"].style.left = "%.2f%%" % now
        d["bar"].style.width = "%.2f%%" % max(0, end - now)
        d["bar"].className = "ls-bar " + s["state"] + (" on" if end >= 100 else "")
        d["by"].hidden = not (s["end"] and s["state"] == "plan" or s["state"] == "set" and at(s["by"]) < 100) or bool(s["offer"])
        if s.get("open") and not s.get("notice"):  # Québec: the notice has a first and a last day
            d["by"].hidden = at(s["open"]) >= 100 or bool(s.get("closed"))
            d["by"].className = "ls-by span"
            d["by"].style.width = "%.2f%%" % max(1, at(s["by"]) - max(now, at(s["open"])))
            d["by"].style.left = "%.2f%%" % max(now, at(s["open"]))
        elif s.get("notice"):
            d["by"].hidden = True
        elif not d["by"].hidden:
            d["by"].style.left = "%.2f%%" % at(s["by"])
        rn = s["offer"]
        d["offer"].hidden = not rn
        if rn:
            a, b = at(rn.get("from") or gl.today()), at(rn["until"]) if rn.get("until") else 100
            d["offer"].style.left, d["offer"].style.width = "%.2f%%" % a, "%.2f%%" % max(1, b - a)
        d["say"].textContent = s["text"] + ((", notice from " + gl.fmt_date(s["open"], "dm") if gl.days_between(gl.today(), s["open"]) > 0 else ", by " + gl.fmt_date(s["by"], "dm")) if s.get("open") and not s.get("closed") and not s.get("notice") and not rn
                                              else ", offer due " + gl.fmt_date(s["by"], "dm") if s["state"] == "plan" and not rn and not s.get("notice") else "")
        d["say"].className = "ls-say " + s["state"]
        n, first, changed = self.item["since"]
        rent = gl.money(t["rent"])
        if rn:
            rent += " to " + gl.money(rn["rent"])
        elif s.get("notice"):
            rent += " to " + gl.money(s["notice"]["new"])
        elif self.item["new"]:
            rent += " to " + gl.money(self.item["new"])
        d["rent"].textContent = rent
        d["since"].textContent = (("Same rent since " if changed else "Same rent since at least ") + gl.month_name(first) if n >= 12 else "") if first else ""
        self.plan_button.visible = not (rn and rn["status"] in ("sent", "accepted"))
        self.plan_button.role = ["btn", "btn-sm"] + (["btn-primary"] if s["state"] in ("act", "plan") else [])
        if gl.region() == "qc":
            self.plan_button.text = "Open" if s.get("notice") else "Rent notice"
        self.open_link.visible = not self.plan_button.visible
        d["open"].setAttribute("href", router.href("tenancy", t["id"]))
        d["open"].textContent = "Put it in place" if rn and rn["status"] == "accepted" else "Open"

    @handle("plan_button", "click")
    def plan_button_click(self, **event_args):
        self.parent.raise_event("x-plan", tenancy=self.item["t"])
