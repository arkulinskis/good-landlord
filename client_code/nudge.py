"""Words for a rent that is late: polite, short, in French or English (Dialogs/Nudge). Pure Python.

The app suggests one from the second day after the due day, never before a day the tenant and owner agreed on, and not
again within three days. The owner reads it, changes it, and sends it their own way. The texts state the amount, the month
and the due day, and ask when it will come: no fee, no deadline, no consequence, nothing about the lease or the Tribunal.
"""
QUIET_DAYS = 3


def state_of(s, data, today, days_between):
    """s = gl.rent_state(), data = {log, promise} for that month. -> {show, say, tone}: may a reminder be offered now?"""
    log, promise = (data or {}).get("log") or [], (data or {}).get("promise")
    if s["state"] not in ("late", "part") or s["left"] <= 0:
        return {"show": False, "say": "", "tone": ""}
    if promise and promise["date"] >= today:
        return {"show": False, "say": "agreed", "tone": "", "promise": promise}
    if log:
        ago = days_between(log[-1]["at"][:10], today)
        if ago < QUIET_DAYS:
            return {"show": False, "say": "reminded", "tone": "", "ago": ago}
    if s["days"] < 2:
        return {"show": False, "say": "wait" if s["days"] == 1 else "", "tone": ""}
    return {"show": True, "say": "again" if log else "", "tone": "promise" if promise else "part" if s["got"] else "first", "promise": promise}


def text(tone, lang, who, home, month, due, left, got, agreed="", me=""):
    """Every value arrives formatted for `lang` ("fr" / "en"): month 'décembre 2026', due '1er décembre', left '1 425,00 $'."""
    sign = ("\n\n" + me) if me else ""
    if lang == "fr":
        hello = "Bonjour %s,\n\n" % who
        end = "\n\nS\u2019il est d\u00e9j\u00e0 en route, vous pouvez ignorer ce message. Sinon, pouvez-vous me dire quel jour vous convient\u00a0?\n\nMerci et bonne journ\u00e9e," + sign
        if tone == "part":
            return hello + "Merci pour le versement de %s sur le loyer de %s (%s). Il reste %s, qui \u00e9tait d\u00fb le %s." % (got, month, home, left, due) + end
        if tone == "promise":
            return hello + "Nous avions convenu du %s pour le loyer de %s (%s). Je n\u2019ai pas encore vu passer les %s." % (agreed, month, home, left) + end
        return hello + "Petit rappel\u00a0: je n\u2019ai pas encore re\u00e7u le loyer de %s (%s), soit %s, d\u00fb le %s." % (month, home, left, due) + end
    hello = "Hi %s,\n\n" % who
    end = "\n\nIf it is already on its way, please ignore this. If not, could you tell me which day works for you?\n\nThank you, and have a good day," + sign
    if tone == "part":
        return hello + "Thank you for the %s towards the %s rent (%s). %s is still open; it was due on %s." % (got, month, home, left, due) + end
    if tone == "promise":
        return hello + "We had agreed on %s for the %s rent (%s). I haven't seen the %s come in yet." % (agreed, month, home, left) + end
    return hello + "A small reminder: I haven't received the %s rent (%s) yet. It is %s and was due on %s." % (month, home, left, due) + end
