from anvil import *

from ._anvil_designer import RadarRowTemplate
from ... import gl, state


class RadarRow(RadarRowTemplate):
    """One date on the radar (Components/LeasesPanel). item = a gl.radar() event + {month: shown before the first of a month}. The owner's own
    dates open a form (x-date), the others go to their page."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x, d = self.item, self.dom_nodes
        d["month"].hidden = not x["month"]
        d["month"].textContent = x["month"]
        d["day"].textContent = gl.fmt_date(x["day"], "dm")
        d["icon"].className = "ic ic-" + gl.DATE_ICON.get(x["kind"], "calendar")
        d["dot"].className = "rd-ic " + x["kind"]
        d["title"].textContent = x["title"]
        bits = [x["where"]]
        if x.get("span") and x["span"] != x["day"]:
            bits.append("until " + gl.fmt_date(x["span"], "dm"))
        if x.get("every"):
            bits.append("every year" if x["every"] == 12 else "every " + ("month" if x["every"] == 1 else "%d months" % x["every"] if x["every"] < 24 else "%d years" % (x["every"] // 12)))
        d["where"].textContent = " \u00b7 ".join([b for b in bits if b])
        n = gl.days_between(gl.today(), x["day"])
        d["when"].textContent = "Today" if n == 0 else state.plural(-n, "day") + " late" if n < 0 else "in " + state.plural(n, "day") if n <= 60 else ""
        d["when"].className = "small rd-when" + (" bad" if n < 0 else " warn" if n <= 14 else "")
        d["btn"].setAttribute("data-key", "rd-" + (x["id"] or x["day"] + x["title"]))

    def btn_click(self, event):
        self.parent.raise_event("x-date", item=self.item)
