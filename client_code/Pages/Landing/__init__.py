import anvil.js
import anvil.server
from anvil import *

from ._anvil_designer import LandingTemplate
from ... import gl, lifetime, state, tal

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), shown in the Watch section.
YT_VIDEO = "oFqopyoVjFI"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "t0ISPSqwvT0"



def _room(uid, unit, who, state_, text, rent, left=0, **more):
    return dict({"id": uid, "unit": unit, "who": who, "state": state_, "text": text, "rent": rent, "left": left, "repairs": 0, "urgent": False,
                 "repair": "", "unread": 0, "vacant": state_ == "vacant"}, **more)


def _example():
    """Fictional units for the hero's building (labelled "Example" on the scene)."""
    return [
        {"id": "x1", "name": "14 Maple Street", "kind": "triplex", "door": "red", "rooms": [
            _room("x11", "Top floor", "Rosa", "paid", "Paid", 1425), _room("x12", "Middle", "Mats", "part", gl.money(600) + " of " + gl.money(1250), 1250, 650),
            _room("x13", "Garden flat", "Ines and Paul", "paid", "Paid", 1180, repairs=1, repair="Kitchen tap drips")]},
        {"id": "x2", "name": "Harbour Court", "kind": "duplex", "door": "blue", "rooms": [
            _room("x21", "Upstairs", "Dev", "late", "Late 4 days", 1310, 1310, unread=1), _room("x22", "Downstairs", "", "vacant", "No tenant", 0)]},
    ]


class Landing(LandingTemplate):
    """#landing (Persuade): the cutaway building with example units (Components/Building; "Rent is in" lights the lamps),
    statement in / books out, the before/after slider (a range input, so keys work too), both sides of the door, how it
    works, features, the price (only once payments are on), questions, Watch. Members see "Open the app" instead of the sign-up buttons."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me()
        self._units = _example()
        self.building.add_event_handler("x-unit-paid", self._rent_in)
        self.building.show(self._units, "December rent", example=True)
        self.price_part.visible = False
        state.set_control_attr(self.rise_box, "inputmode", "decimal")
        self.rise_box.set_event_handler("change", self._rise)
        self.rise_box.set_event_handler("pressed_enter", self._rise)
        self._rise()
        self.guest_cta.visible = not me
        self.member_cta.visible = bool(me)
        band = self.dom_nodes["band_cta"]
        band.setAttribute("href", "#home" if me else "#auth/signup")
        band.textContent = "Open the app" if me else "Start free"
        self.dom_nodes["ba_range"].addEventListener("input", anvil.js.report_exceptions(self._drag))
        self.dom_nodes["yt_cover"].addEventListener("click", anvil.js.report_exceptions(self._play))
        self.dom_nodes["yt_cover_howto"].addEventListener("click", anvil.js.report_exceptions(self._play_howto))

    def after_open(self):
        """The price shows only when payments are on; asked after the page is up, so the landing never waits for it."""
        with anvil.server.no_loading_indicator:
            on = lifetime.gate_on()
        if on:
            price = "$%d" % lifetime.status().get("price", 0)
            self.price_part.visible = True
            self.dom_nodes["price"].textContent = price
            self.dom_nodes["proof_free"].textContent = "One unit free"
            self.dom_nodes["faq_free"].textContent = ("One rental unit is free, with everything in it and no ads. If you own more, it is " + price +
                                                      " once for every unit and the accountant pack. No subscription.")

    def _rise(self, **event_args):
        """The first line of the calculation for the rent typed here; the page behind the button does the rest."""
        rent, last, d = max(0, gl.num(self.rise_box.text)), tal.latest(), self.dom_nodes
        r = tal.calc({"rent": rent, "base": last["base"]})
        d["rise_now"].textContent, d["rise_new"].textContent = gl.money(rent), gl.money(r["new"])
        d["rise_say"].textContent = "The base percentage alone: %g%%, for leases that start from %s to %s. Taxes, insurance and major work come on top." % (
            last["base"], tal.date_en(tal.day(last["from"])), tal.date_en(tal.day(last["to"])))
        d["rise_go"].setAttribute("href", "#increase/rent=%d" % round(rent) if rent else "#increase")

    def _rent_in(self, unit, button=None, **event_args):
        for b in self._units:
            for r in b["rooms"]:
                if r["id"] == unit["id"]:
                    r.update(state="paid", text="Paid", left=0)
        self.building.show(self._units, "December rent", example=True)

    def _drag(self, event):
        self.dom_nodes["ba"].style.setProperty("--x", str(self.dom_nodes["ba_range"].value) + "%")

    def _play(self, event):
        """Swap the video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_VIDEO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Good Landlord video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')


    def _play_howto(self, event):
        """Swap the how-to video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame_howto"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_HOWTO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Good Landlord how-to video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')