"""The yearly rent increase for a dwelling in Québec: figures, maths, sending window and the notice text (Pages/Increase).

Pure Python (no Anvil, no browser), so tools/testing/test_client.py runs it as it is.
Read on 2026-12-26 on the site of the Tribunal administratif du logement (TAL), the only source used:
  percentages    URL_RATES      tool with the same steps   URL_TOOL      notice, delays, answers   URL_NOTICE
Method for notices given from 1 January 2026: a base percentage on the rent, plus a share of taxes and insurance only for
the part of their rise above that percentage (a fall counts in full), plus 5 % a year of major work. Rounded to the dollar.
Not covered, and said on the page: personal services in a seniors' residence, mobile-home parks, new recurring costs or the
end of a grant, rooms with services, low-rental housing. Other provinces and countries have other rules.
Every January: add one line to RATES from URL_RATES, change CHECKED, run the tests.
"""
import datetime as dt

CHECKED = "2026-12-26"
BASE = "https://www.tal.gouv.qc.ca"
URL_RATES = BASE + "/fr/reconduction-du-bail-et-fixation-de-loyer/pourcentages-applicables-aux-criteres-de-fixation-de-loyer"
URL_TOOL = BASE + "/fr/calcul-pour-l-augmentation-de-loyer"
URL_NOTICE = BASE + "/en/renewal-of-the-lease-and-fixing-of-rent/changing-a-condition-of-the-lease"
URL_MODEL = BASE + "/sites/default/files/notices/TAL_806_E.pdf"
CAPITAL = 5.0   # % of major work a year: fixed by the regulation, not a yearly figure
# For leases that start from `from` to `to` (both included).
RATES = [{"from": "2025-04-02", "to": "2026-04-01", "base": 4.5}, {"from": "2026-04-02", "to": "2027-04-01", "base": 3.1}]

LEASES = [("long", "12 months or more"), ("short", "Less than 12 months"), ("open", "No end date"), ("room", "A room")]


# ------------------------------------------------------------------------------------------------ dates
def day(text):
    try:
        return dt.date(int(text[:4]), int(text[5:7]), int(text[8:10]))
    except (TypeError, ValueError, IndexError):
        return None


def add_months(d, n):
    m = d.year * 12 + d.month - 1 + n
    y, m = m // 12, m % 12 + 1
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(d.day, last))


def period(start):
    """The TAL's year for a lease that starts on `start`: 2 April 2026 to 1 April 2027 is 2026."""
    return start.year if (start.month, start.day) >= (4, 2) else start.year - 1


def rate(start):
    """{base, known, year}: the published base percentage for that start, or known=False."""
    iso = start.isoformat()
    for r in RATES:
        if r["from"] <= iso <= r["to"]:
            return {"base": r["base"], "known": True, "year": period(start)}
    return {"base": None, "known": False, "year": period(start)}


def latest():
    return RATES[-1]


def years(start):
    """Which two bills the calculation compares, in words, for a lease that starts on `start`."""
    y = period(start)
    return {"y": y, "tax": (str(y), str(y - 1)), "school": ("%d-%d" % (y - 1, y), "%d-%d" % (y - 2, y - 1)),
            "ins": ("in force on 31 Dec %d" % (y - 1), "in force on 31 Dec %d" % (y - 2)), "work": str(y - 1)}


def window(kind, start):
    """(first day, last day) on which the tenant should RECEIVE the notice, for new terms that start on `start`.
    long: 3 to 6 months before the end; short and open: 1 to 2 months; room: 10 to 20 days (art. 1942 C.c.Q., TAL table).
    Counted from the day the new terms start, so a 1 July start gives 1 January to 31 March."""
    one = dt.timedelta(days=1)
    if kind == "room":
        return start - dt.timedelta(days=20), start - dt.timedelta(days=11)
    a, b = (6, 3) if kind == "long" else (2, 1)
    return add_months(start, -a), add_months(start, -b) - one


def window_state(kind, start, today):
    a, b = window(kind, start)
    return {"from": a, "to": b, "state": "early" if today < a else "late" if today > b else "open",
            "days": (a - today).days if today < a else (b - today).days}


def lease_kind(start, end):
    """A first guess from the dates on the tenancy. A lease that was renewed counts by its last term, which the app does
    not know when the tenant moved in years ago: then 12 months (the page lets the owner change it)."""
    if end is None:
        return "open"
    if start is None:
        return "long"
    return "short" if (end - start).days + 1 < 360 else "long"


def reply_by(got):
    """The tenant answers within one month of receiving the notice."""
    return add_months(got, 1)


# ------------------------------------------------------------------------------------------------ the maths
def _round(v, places=0):
    """Half away from zero, as the TAL's page does it."""
    k = 10 ** places
    x = int(abs(v) * k + 0.5 + 1e-9) / float(k)
    return x if v >= 0 else -x


def _n(i, key):
    v = i.get(key)
    return float(v) if isinstance(v, (int, float)) and v == v and v > 0 else 0.0


def _bill(now, before, base, share):
    """(dollars a month, why) for one bill that went from `before` to `now` a year."""
    if before <= 0 or now <= 0:
        return 0.0, "skip"
    change = (now - before) / before
    if change <= 0:
        return _round((now - before) * share / 12.0, 2), "down" if change < 0 else "same"
    over = max(0.0, change - base / 100.0)
    return _round(over * before * share / 12.0, 2), "over" if over else "within"


def calc(i):
    """i: rent (a month), base (%), homes_rent (all dwellings together, a month, this one included), shops_rent (a month),
    other_income (a year), homes, tax/tax_was, school/school_was, ins/ins_was (a year), works: [{cost, help, homes, mine}].
    -> {rows: [{key, label, amount, why, ...}], total, new, pct, share, problems}. Amounts are dollars a month."""
    rent, base = _n(i, "rent"), _n(i, "base")
    all_homes = max(rent, _n(i, "homes_rent"))
    shops, other = _n(i, "shops_rent"), _n(i, "other_income")
    problems = []
    if not rent:
        return {"rows": [], "total": 0.0, "new": 0.0, "pct": 0.0, "share": 0.0, "problems": ["Enter the rent now."]}
    whole = rent * 12.0 / ((all_homes + shops) * 12.0 + other)
    share_tax = whole if shops else rent / all_homes
    rows = [{"key": "base", "amount": _round(rent * base / 100.0, 2), "why": "base"}]
    for key, share in (("tax", share_tax), ("school", share_tax), ("ins", whole)):
        now, was = _n(i, key), _n(i, key + "_was")
        amount, why = _bill(now, was, base, share)
        if (now > 0) != (was > 0):
            problems.append(key)
        rows.append({"key": key, "amount": amount, "why": why, "now": now, "was": was, "share": share,
                     "change": (now - was) / was * 100.0 if was and now else 0.0})
    work = 0.0
    homes = max(1, int(_n(i, "homes") or 1))
    others = (all_homes - rent) / (homes - 1) if homes > 1 else 0.0
    for w in i.get("works") or []:
        cost, n = max(0.0, _n(w, "cost") - _n(w, "help")), int(_n(w, "homes") or 1)
        if not cost or not (w.get("mine") or n >= homes):
            continue
        work += cost * CAPITAL / 100.0 * rent / (rent + (min(n, homes) - 1) * others) / 12.0
    rows.append({"key": "work", "amount": _round(work, 2), "why": "work" if work else "skip"})
    total = _round(sum([float(r["amount"]) for r in rows]), 2)
    new = _round(rent + total)
    return {"rows": rows, "total": total, "new": new, "pct": (new / rent - 1) * 100.0, "share": share_tax, "share_ins": whole,
            "problems": problems}


# ------------------------------------------------------------------------------------------------ the notice
MOIS = ["janvier", "f\u00e9vrier", "mars", "avril", "mai", "juin", "juillet", "ao\u00fbt", "septembre", "octobre", "novembre", "d\u00e9cembre"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
NB = "\u00a0"


def date_fr(d):
    return ("1er" if d.day == 1 else str(d.day)) + NB + MOIS[d.month - 1] + NB + str(d.year)


def date_en(d):
    return "%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)


def money_fr(v):
    s = "%.2f" % v
    whole, cents = s.split(".")
    out = ""
    while len(whole) > 3:
        out, whole = NB + whole[-3:] + out, whole[:-3]
    return whole + out + "," + cents + NB + "$"


def money_en(v):
    return "${:,.2f}".format(v)


# The words the regulation asks for in every notice (Annexe I), as printed on the TAL's own model TAL-806-E (2026-05).
MUST_FR = [
    "SI VOUS REFUSEZ la ou les modifications ou SI VOUS D\u00c9M\u00c9NAGEZ \u00e0 la fin du bail, VOUS DEVEZ R\u00c9PONDRE \u00e0 cet avis dans le MOIS de sa r\u00e9ception, "
    "sinon le bail sera renouvel\u00e9 aux nouvelles conditions.",
    "1. Le locataire qui re\u00e7oit cet avis a le choix entre trois r\u00e9ponses\u00a0:",
    "1\u00b0 J\u2019accepte le renouvellement du bail avec ses modifications;",
    "2\u00b0 Je refuse les modifications propos\u00e9es et je renouvelle mon bail;",
    "3\u00b0 Je ne renouvelle pas mon bail et je quitterai le logement \u00e0 la fin du bail.",
    "Le locataire qui refuse les modifications ou qui a l\u2019intention de quitter le logement \u00e0 la fin du bail doit en aviser le locateur dans le mois de la "
    "r\u00e9ception de l\u2019avis de modification du bail. S\u2019il omet de le faire, il est r\u00e9put\u00e9 avoir accept\u00e9 la reconduction du bail aux conditions "
    "propos\u00e9es par le locateur.",
    "2. Le refus des modifications propos\u00e9es oblige toutefois le locataire \u00e0 quitter le logement \u00e0 la fin du bail dans les cas suivants (art. 1945 et 1955 C.c.Q.)\u00a0:",
    "1\u00b0 La section du bail relative aux restrictions au droit \u00e0 la fixation du loyer et \u00e0 la modification du bail indique que le logement est situ\u00e9 dans une "
    "coop\u00e9rative d\u2019habitation dont le locataire est membre;",
    "2\u00b0 La section du bail relative aux restrictions au droit \u00e0 la fixation du loyer et \u00e0 la modification du bail indique que le logement est situ\u00e9 dans un "
    "immeuble construit ou dont l\u2019affectation a \u00e9t\u00e9 chang\u00e9e depuis cinq ans ou moins. Dans ce dernier cas, si le bail a \u00e9t\u00e9 conclu apr\u00e8s le "
    "20 f\u00e9vrier 2024 et que l\u2019immeuble \u00e9tait pr\u00eat \u00e0 l\u2019usage auquel il est destin\u00e9 apr\u00e8s cette date, le locateur doit \u00e9galement, pour "
    "invoquer la restriction au droit \u00e0 la fixation du loyer \u00e0 l\u2019encontre du locataire, indiquer au bail le loyer maximal qu\u2019il pourra imposer dans les cinq "
    "ann\u00e9es qui suivent la date \u00e0 laquelle l\u2019immeuble \u00e9tait pr\u00eat \u00e0 l\u2019habitation.",
    "3. Si le locataire refuse les modifications propos\u00e9es, telle une augmentation de loyer, le locateur peut, dans le mois de la r\u00e9ception de l\u2019avis de refus, "
    "s\u2019adresser au Tribunal pour faire fixer le loyer ou faire statuer sur toute autre modification du bail. Le locataire et le locateur devront alors respecter la "
    "d\u00e9cision du Tribunal. Si le locateur ne s\u2019adresse pas au Tribunal dans le mois suivant le refus, le bail est renouvel\u00e9 au m\u00eame loyer et aux m\u00eames "
    "autres conditions.",
    "Les frais li\u00e9s \u00e0 la demande du locateur sont \u00e0 sa charge. Le Tribunal a toutefois la discr\u00e9tion d\u2019ordonner au locataire de rembourser ces frais, "
    "notamment lorsque le Tribunal accorde une augmentation au moins \u00e9gale \u00e0 celle demand\u00e9e par le locateur dans l\u2019avis de modification du bail et que "
    "celui-ci avait, avant le d\u00e9p\u00f4t de son recours, permis au locataire d\u2019avoir acc\u00e8s aux donn\u00e9es pertinentes afin de prendre une d\u00e9cision "
    "\u00e9clair\u00e9e sur l\u2019augmentation.",
]
# Our own plain translation, for reading only. Never handed over instead of the French text.
MUST_EN = [
    "If you REFUSE the change or changes, or if you are MOVING OUT at the end of the lease, you MUST ANSWER this notice within ONE MONTH of receiving it. Otherwise the lease is "
    "renewed on the new terms.",
    "1. A tenant who receives this notice can choose one of three answers:",
    "1. I accept the renewal of the lease with its changes;",
    "2. I refuse the proposed changes and I renew my lease;",
    "3. I am not renewing my lease and will leave the dwelling when it ends.",
    "A tenant who refuses the changes, or who means to leave at the end of the lease, must tell the landlord within one month of receiving the notice. A tenant who does not is "
    "taken to have accepted the renewal on the terms the landlord proposed.",
    "2. Refusing the changes does oblige the tenant to leave at the end of the lease in these cases (articles 1945 and 1955 of the Civil Code):",
    "1. the section of the lease on restrictions says the dwelling is in a housing co-operative of which the tenant is a member;",
    "2. the section of the lease on restrictions says the dwelling is in a building that was built, or changed its use, five years ago or less. In that case, if the lease was signed "
    "after 20 February 2024 and the building became ready for its use after that date, the landlord must also have written in the lease the highest rent they may ask in the five years "
    "after the building was ready to live in.",
    "3. If the tenant refuses the changes, such as a rent increase, the landlord has one month from receiving the refusal to ask the Tribunal to set the rent or decide on any other "
    "change. Both must then follow the decision. If the landlord does not go to the Tribunal within that month, the lease is renewed at the same rent and on the same other terms.",
    "The landlord pays the costs of the application. The Tribunal may order the tenant to repay them, in particular when it grants at least the increase asked for in the notice and "
    "the landlord had given the tenant access to the figures needed to decide.",
]
BLANK = "_" * 24


def notice(n, lang="fr"):
    """The notice as parts for the page, the printed sheet and plain text: [(kind, text)], kind: title | small | p | field | must | sign.
    n: tenants, address, landlord, landlord_address, phone, rent, new, start, until (dates or None), other, date (or None)."""
    fr = lang == "fr"
    d, m = (date_fr, money_fr) if fr else (date_en, money_en)
    out = []

    def add(kind, text):
        out.append((kind, text))
    if fr:
        add("title", "Avis d\u2019augmentation de loyer et de modification d\u2019une autre condition du bail" if n.get("other") else "Avis d\u2019augmentation de loyer")
        add("small", "Cet avis est donn\u00e9 suivant les articles 1942 et 1943 du Code civil du Qu\u00e9bec ainsi que suivant le R\u00e8glement sur le contenu obligatoire de "
                     "l\u2019avis de modification du bail d\u2019un logement.")
        add("field", "Avis \u00e0\u00a0: " + (n.get("tenants") or BLANK))
        add("field", "Adresse du logement lou\u00e9\u00a0: " + (n.get("address") or BLANK))
        add("p", "Au renouvellement de votre bail, j\u2019entends modifier la ou les conditions suivantes\u00a0:")
        add("p", "Votre loyer actuel de %s par mois sera augment\u00e9 \u00e0 %s par mois." % (m(n["rent"]), m(n["new"])))
        if n.get("until"):
            add("p", "Votre bail sera renouvel\u00e9 du %s au %s." % (d(n["start"]), d(n["until"])))
        else:
            add("p", "Cette modification s\u2019appliquera \u00e0 compter du %s." % d(n["start"]))
        if n.get("other"):
            add("p", "Autre modification\u00a0: " + n["other"])
        for x in MUST_FR:
            add("must", x)
        add("field", "Nom du locateur\u00a0: " + (n.get("landlord") or BLANK))
        add("field", "Adresse du locateur\u00a0: " + (n.get("landlord_address") or BLANK))
        add("field", "T\u00e9l\u00e9phone\u00a0: " + (n.get("phone") or BLANK))
        add("sign", "Signature du locateur ou de son mandataire\u00a0: " + BLANK + "   Date\u00a0: " + (d(n["date"]) if n.get("date") else BLANK))
        add("small", "Accus\u00e9 de r\u00e9ception, si l\u2019avis est remis au(x) locataire(s) en mains propres")
        add("sign", "J\u2019accuse r\u00e9ception de cet avis, le " + BLANK + "   Signature du locataire\u00a0: " + BLANK)
    else:
        add("title", "Notice of a rent increase and of another change to the lease" if n.get("other") else "Notice of a rent increase")
        add("small", "This notice is given under articles 1942 and 1943 of the Civil Code of Qu\u00e9bec and the regulation on the mandatory content of a notice of modification of a lease.")
        add("field", "Notice to: " + (n.get("tenants") or BLANK))
        add("field", "Address of the dwelling: " + (n.get("address") or BLANK))
        add("p", "When your lease is renewed, I intend to change the following:")
        add("p", "Your present rent of %s a month will be increased to %s a month." % (m(n["rent"]), m(n["new"])))
        if n.get("until"):
            add("p", "Your lease will be renewed from %s to %s." % (d(n["start"]), d(n["until"])))
        else:
            add("p", "This change applies from %s." % d(n["start"]))
        if n.get("other"):
            add("p", "Other change (as you typed it): " + n["other"])
        for x in MUST_EN:
            add("must", x)
        add("field", "Landlord: " + (n.get("landlord") or BLANK))
        add("field", "Landlord's address: " + (n.get("landlord_address") or BLANK))
        add("field", "Phone: " + (n.get("phone") or BLANK))
        add("sign", "Signature of the landlord or their agent: " + BLANK + "   Date: " + (d(n["date"]) if n.get("date") else BLANK))
        add("small", "Acknowledgment, if the notice is handed over in person")
        add("sign", "I acknowledge receipt of this notice, on " + BLANK + "   Tenant's signature: " + BLANK)
    return out


def notice_text(parts):
    return "\n\n".join(t for _, t in parts) + "\n"
