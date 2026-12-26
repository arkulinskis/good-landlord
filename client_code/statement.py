"""Read a bank statement file and sort its lines (Money -> Import). Everything here runs in the browser: the file
itself never leaves the landlord's computer, only the lines they tick are saved.

    parse(text)                 -> {"lines": [{date, text, amount}], "kind": "csv"|"ofx", "unread": n, "order": "mdy"|"dmy"|"iso",
                                    "ambiguous": bool, "error": ""}      amount: + money in, - money out
    sort(lines, portfolio)      -> [suggestion]: {date, text, amount, needle, group, category, property_id, tenancy_id,
                                    rent_month, regular_id, why, parts}   parts: [(month, amount)] when one deposit pays several months of rent
        group: "ready" (sorted), "ask" (needs the landlord), "have" (already in the ledger), "out" (left out)
    totals(items)               -> what every line adds up to, so nothing disappears quietly
Two rules people asked for: a line already in the ledger is spotted (same amount, within a few days, each ledger entry
used once), and two real charges of the same amount on the same day are both kept.
"""
import datetime as dt
import re

MONTHS = {"jan": 1, "feb": 2, "fev": 2, "mar": 3, "apr": 4, "avr": 4, "may": 5, "mai": 5, "jun": 6, "juin": 6, "jul": 7,
          "juil": 7, "aug": 8, "aou": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
HEAD = {
    "date": ["transaction date", "trans date", "date posted", "posted date", "posting date", "date de l'operation", "date operation", "buchungstag", "fecha operacion", "date",
             "datum", "fecha", "data", "datums"],
    "debit": ["debit", "withdrawal", "withdrawals", "money out", "paid out", "retrait", "retraits", "funds out", "soll", "cargo", "addebiti"],
    "credit": ["credit", "deposit", "deposits", "money in", "paid in", "depot", "depots", "funds in", "haben", "abono", "accrediti"],
    "amount": ["amount", "montant", "cad$", "usd$", "cad", "usd", "value", "transaction amount", "betrag",
               "importe", "importo", "bedrag", "summa"],
    "text": ["description", "description 1", "description 2", "payee", "name", "memo", "details", "narrative", "merchant", "libelle",
             "reference", "transaction", "sub-description", "particulars", "counter party", "empfanger", "auftraggeber / empfanger",
             "verwendungszweck", "buchungstext", "concepto", "beneficiario", "descrizione", "causale", "omschrijving"],
}
# (words, category or "skip", why). The first hit wins, so the narrow ones come first. English and French.
WORDS = [
    (["mortgage", "hypoth", "mtg pmt", "loan pmt", "loan payment"], "skip", "Mortgage: already counted from your loan"),
    (["payment - thank you", "payment thank you", "paiement merci", "credit card payment", "visa payment", "mastercard payment"], "skip",
     "Card payment: its purchases are on the card's own statement"),
    (["property tax", "taxe mun", "taxes mun", "municipal tax", "taxe scolaire", "school tax", "city of", "ville de", "county tax", "council tax"],
     "property_tax", ""),
    (["condo fee", "strata", "hoa", "copropriete", "syndicat"], "condo_fees", ""),
    (["insurance", "assurance", "assur", "intact", "desjardins ass", "state farm", "allstate", "geico"], "insurance", ""),
    (["hydro", "enbridge", "energir", "electric", "power co", "gas co", "water bill", "city water", "water serv", "utilit", "fortis", "enmax", "pg&e", "con edison", "national grid"],
     "utilities", ""),
    (["home depot", "homedepot", "rona", "lowes", "lowe's", "reno-depot", "reno depot", "canadian tire", "home hardware", "bmr", "patrick morin", "menards",
      "ace hardware", "sherwin", "benjamin moore", "plumb", "plomb", "electrici", "roof", "toiture", "hvac", "appliance", "locksmith", "serrur",
      "screwfix", "b&q", "wickes"], "repairs", ""),
    (["snow", "deneig", "lawn", "landscap", "paysag", "cleaning", "nettoy", "janitor", "pest", "extermin"], "wages", ""),
    (["notary", "notaire", "lawyer", "avocat", "attorney", "cpa", "accountant", "comptable", "tribunal", "legal"], "professional", ""),
    (["kijiji", "zillow", "craigslist", "facebk", "facebook", "rightmove", "apartments.com", "rentals.ca"], "advertising", ""),
    (["staples", "bureau en gros", "canada post", "postes canada", "usps", "office depot"], "office", ""),
    (["service charge", "monthly fee", "account fee", "frais mensuels", "frais de service", "nsf", "overdraft", "interest charge", "bank fee",
      "plan fee"], "interest_other", ""),
]
NOISE = re.compile(r"(\b(pos|purchase|achat|debit|credit|card|visa|interac|e-?transfer|e-?tfr|etfr|virement|payment|paiement|pre-?authorized|pad|ach|"
                   r"online|internet|bill|mobile|deposit|from|de|to|sent|received|autodeposit|ref|no|inc|ltd|llc|corp)\b|[#*]\S*|\d[\d\-/.]*|[^\w& ])", re.I)
GENERIC = ("CHQ", "CHEQUE", "CHECK", "TRANSFER", "WITHDRAWAL", "RETRAIT", "DEPOT", "ATM", "CASH", "DESCRIPTION")
ACCENTS = {"é": "e", "è": "e", "ê": "e", "ë": "e", "à": "a", "â": "a", "ç": "c", "ô": "o", "ö": "o", "î": "i", "ï": "i", "û": "u", "ù": "u", "ü": "u", "ä": "a", "á": "a", "í": "i", "ó": "o", "ú": "u", "ñ": "n",
           "Ä": "A", "Ö": "O", "Ü": "U", "É": "E", "È": "E", "Ê": "E", "À": "A", "Â": "A", "Ç": "C", "Ô": "O", "Î": "I", "Û": "U"}


def plain(s):
    return "".join(ACCENTS.get(ch, ch) for ch in (s or ""))


def needle_of(text):
    """'POS PURCHASE HOME DEPOT #7123 MONTREAL' -> 'HOME DEPOT MONTREAL': what stays the same from month to month."""
    words = [w for w in NOISE.sub(" ", plain(text)).upper().split() if len(w) > 1]
    if len(words) == 1 and words[0] in GENERIC:
        return ""  # "CHQ 0218" says nothing about the next cheque: never make a rule of it
    return " ".join(words[:3])


# ------------------------------------------------------------------------------------------------ reading the file
def csv_rows(text):
    first = [ln for ln in text.split("\n")[:12] if ln.strip()]
    sep = max([",", ";", "\t"], key=lambda c: sum(ln.count(c) for ln in first))
    rows, row, cell, quoted, i, n = [], [], [], False, 0, len(text)
    while i < n:
        ch = text[i]
        if quoted:
            if ch == '"':
                if i + 1 < n and text[i + 1] == '"':
                    cell.append('"')
                    i += 1
                else:
                    quoted = False
            else:
                cell.append(ch)
        elif ch == '"':
            quoted = True
        elif ch == sep:
            row.append("".join(cell).strip())
            cell = []
        elif ch == "\n":
            row.append("".join(cell).strip())
            if any(row):
                rows.append(row)
            row, cell = [], []
        elif ch != "\r":
            cell.append(ch)
        i += 1
    row.append("".join(cell).strip())
    if any(row):
        rows.append(row)
    return rows


def number(s):
    """'(1,234.50)', '1 234,50 $', '-45.00', '45.00 DR' -> float, or None when it isn't an amount."""
    t = (s or "").strip().replace("\u2212", "-").replace("\u00a0", " ").replace("\u202f", " ")
    if not t or not any(ch.isdigit() for ch in t) or re.search(r"\d-\d", t):
        return None
    up = t.upper()
    neg = t.startswith("(") or "-" in t or up.endswith("DR")
    t = re.sub(r"(CAD|USD|EUR|GBP|CR|DR|[$€£()+\- '])", "", up)
    if not re.match(r"^\d[\d.,]*$|^[.,]\d+$", t):
        return None
    if re.match(r"^[1-9]\d{0,2}(\.\d{3})+$", t):
        t = t.replace(".", "")  # 1.425 is a European thousand: banks don't print three decimals
    elif "," in t and "." in t:
        t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    elif "," in t:
        head, tail = t.rsplit(",", 1)
        t = head.replace(",", "") + "." + tail if len(tail) in (1, 2) else t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def _ymd(y, m, d):
    y = int(y)
    y += 2000 if y < 100 else 0
    try:
        return dt.date(y, int(m), int(d)).isoformat() if 1990 <= y <= 2100 else None
    except ValueError:
        return None


def read_date(s, order="mdy"):
    t = plain((s or "").strip().lower()).split("t00:")[0]
    m = re.match(r"^(\d{4})[-/. ](\d{1,2})[-/. ](\d{1,2})", t) or re.match(r"^(\d{4})(\d{2})(\d{2})(?!\d)", t)
    if m:
        return _ymd(m.group(1), m.group(2), m.group(3))
    m = re.match(r"^(\d{4})(\d{2})(\d{2})", t) if len(t) >= 14 and t[:14].isdigit() else None
    if m:
        return _ymd(m.group(1), m.group(2), m.group(3))
    m = re.match(r"^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})(?!\d)", t)
    if m:
        a, b, y = m.group(1), m.group(2), m.group(3)
        return _ymd(y, a, b) if order == "mdy" else _ymd(y, b, a)
    m = re.match(r"^(\d{1,2})[-/. ]*([a-z]{3,9})\.?[-/., ]*(\d{4}|\d{2})", t)
    if m:
        mo = MONTHS.get(m.group(2)[:4]) or MONTHS.get(m.group(2)[:3])
        return _ymd(m.group(3), mo, m.group(1)) if mo else None
    m = re.match(r"^([a-z]{3,9})\.? *(\d{1,2}),? +(\d{4})", t)
    if m:
        mo = MONTHS.get(m.group(1)[:4]) or MONTHS.get(m.group(1)[:3])
        return _ymd(m.group(3), mo, m.group(2)) if mo else None
    return None


def _columns(rows):
    """Which column is what: from the header words when there is one, else from what the cells look like."""
    for hi, row in enumerate(rows[:12]):
        low = [plain(c).lower().strip() for c in row]
        cols = {"text": []}
        for key in ("date", "debit", "credit", "amount"):
            for want in HEAD[key]:
                hit = [i for i, c in enumerate(low) if c == want or (len(want) > 4 and c.startswith(want))]
                if hit:
                    cols[key] = hit[0]
                    break
        if "date" in cols and ("amount" in cols or "debit" in cols or "credit" in cols):
            taken = [v for k, v in cols.items() if k != "text"]
            for want in HEAD["text"]:
                for i, c in enumerate(low):
                    if c == want and i not in taken and i not in cols["text"]:
                        cols["text"].append(i)
            if not cols["text"]:
                cols["text"] = _wordy(rows[hi + 1:], taken)
            return cols, rows[hi + 1:]
    # no header we know (another language, say): start at the first row with a date, so titles don't spoil the count
    lead = next((i for i, r in enumerate(rows[:12]) if any(read_date(c) or read_date(c, "dmy") for c in r)), 0)
    rows = rows[lead:]
    width = max(len(r) for r in rows)
    sample = rows[:40]

    def share(i, test):
        got = [r[i] for r in sample if len(r) > i and r[i]]
        return (sum(1 for c in got if test(c)) / len(got), len(got)) if got else (0, 0)
    dates = [i for i in range(width) if share(i, lambda c: read_date(c) or read_date(c, "dmy"))[0] > .8]
    if not dates:
        return None, rows
    nums = [i for i in range(width) if i not in dates and share(i, lambda c: number(c) is not None)[0] > .9]
    cols = {"date": dates[0], "text": _wordy(rows, dates + nums)}
    # TD, for one: date, description, withdrawal, deposit, balance, with one of the two amounts left empty
    half = [i for i in nums if share(i, lambda c: True)[1] < len(sample)]
    if len(half) >= 2 and all(not (len(r) > half[1] and r[half[0]] and r[half[1]]) for r in sample):
        cols["debit"], cols["credit"] = half[0], half[1]
    elif nums:
        signed = [i for i in nums if any(len(r) > i and (number(r[i]) or 0) < 0 for r in sample)]
        cols["amount"] = (signed or nums)[0]
    else:
        return None, rows
    return cols, rows


def _wordy(rows, taken):
    best, score = [], 0
    for i in range(max([len(r) for r in rows[:40]] or [0])):
        if i not in taken:
            s = sum(len(re.sub(r"[^A-Za-z]", "", r[i])) for r in rows[:40] if len(r) > i)
            if s > score:
                best, score = [i], s
    return best


def _order(cells, region):
    """Day first or month first? The file usually proves it (a 25 can't be a month); otherwise the country decides."""
    a = b = False
    slash = False
    for c in cells:
        m = re.match(r"^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})(?!\d)", c.strip())
        if m:
            slash = True
            a, b = a or int(m.group(1)) > 12, b or int(m.group(2)) > 12
    if not slash:
        return "iso", False
    if a != b:
        return ("dmy" if a else "mdy"), False
    return ("dmy" if region in ("uk", "other") else "mdy"), True


def parse(text, region="ca", order=None, flip=None):
    """flip: True when money out is positive in this file (many credit cards). None = decide from the numbers."""
    text = (text or "").replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    empty = {"lines": [], "kind": "csv", "unread": 0, "order": "iso", "ambiguous": False, "flip": False, "error": ""}
    if not text.strip():
        return dict(empty, error="That file is empty.")
    if "<STMTTRN>" in text.upper():
        return _ofx(text, empty, flip)
    rows = csv_rows(text)
    if len(rows) < 1:
        return dict(empty, error="No lines found in that file.")
    cols, body = _columns(rows)
    if cols is None:
        return dict(empty, error="This doesn't look like a bank statement: no dates and amounts found. Choose CSV, OFX or QFX in your bank's download screen.")
    cells = [r[cols["date"]] for r in body if len(r) > cols["date"]]
    guessed, ambiguous = _order(cells, region)
    order = order or guessed
    lines, unread = [], 0
    for r in body:
        def cell(i):
            return r[i] if i is not None and i < len(r) else ""
        day = read_date(cell(cols["date"]), order)
        if "amount" in cols:
            amount = number(cell(cols["amount"]))
            if amount is None and ("debit" in cols or "credit" in cols):
                amount = _two(cell(cols.get("debit")), cell(cols.get("credit")))
        else:
            amount = _two(cell(cols.get("debit")), cell(cols.get("credit")))
        if day is None or amount is None:
            unread += 1
            continue
        if amount == 0:
            continue
        bits = []
        for i in cols["text"]:
            if cell(i) and cell(i) not in bits:
                bits.append(cell(i))
        lines.append({"date": day, "text": re.sub(r"\s+", " ", " ".join(bits))[:160] or "No description", "amount": round(amount, 2)})
    if not lines:
        return dict(empty, unread=unread, error="No dated amounts found in that file. Choose CSV, OFX or QFX in your bank's download screen.")
    if flip is None:
        flip = "amount" in cols and not any(x["amount"] < 0 for x in lines) and len(lines) > 1
    return _done(lines, dict(empty, unread=unread, order=order, ambiguous=ambiguous), flip)


def _two(out, inn):
    o, i = number(out), number(inn)
    if o is None and i is None:
        return None
    return abs(i or 0) - abs(o or 0)


def _done(lines, reply, flip):
    if flip:
        for x in lines:
            x["amount"] = -x["amount"]
    lines.sort(key=lambda x: x["date"])
    return dict(reply, lines=lines, flip=bool(flip))


def _ofx(text, reply, flip):
    """OFX / QFX / QBO: the format banks make for Quicken and QuickBooks (tags, often without closing ones)."""
    lines, unread, seen = [], 0, set()
    for block in re.split(r"<STMTTRN>", text, flags=re.I)[1:]:
        block = re.split(r"</STMTTRN>|</BANKTRANLIST>", block, flags=re.I)[0]

        def tag(name):
            m = re.search(r"<" + name + r">([^<\n]*)", block, re.I)
            return m.group(1).strip() if m else ""
        day, amount, fid = read_date(tag("DTPOSTED")[:8]), number(tag("TRNAMT")), tag("FITID")
        if day is None or amount is None:
            unread += 1
            continue
        if fid and fid in seen:
            continue
        seen.add(fid)
        bits = [b for b in (tag("NAME"), tag("MEMO")) if b]
        if len(bits) == 2 and bits[1].startswith(bits[0]):
            bits = bits[1:]
        lines.append({"date": day, "text": " ".join(bits).replace("&amp;", "&")[:160] or "No description", "amount": round(amount, 2)})
    if not lines:
        return dict(reply, kind="ofx", unread=unread, error="No transactions found in that file.")
    return _done(lines, dict(reply, kind="ofx", unread=unread), bool(flip))


# ------------------------------------------------------------------------------------------------ sorting
def _day(iso):
    y, m, d = iso[:10].split("-")
    return dt.date(int(y), int(m), int(d)).toordinal()


def _months_near(iso):
    """The rent months a payment on this day can be for: its own, the next one from the 20th, then the one before."""
    y, m, d = int(iso[:4]), int(iso[5:7]), int(iso[8:10])

    def ym(k):
        n = y * 12 + m - 1 + k
        return "%04d-%02d" % (n // 12, n % 12 + 1)
    return [ym(1), ym(0), ym(-1)] if d >= 25 else [ym(0), ym(-1), ym(1)] if d >= 20 else [ym(0), ym(-1)]


def _names(t):
    skip = ("the", "and", "mr", "mrs", "ms")
    return [w for w in re.split(r"[^A-Z]+", plain(t.get("tenant_name")).upper()) if len(w) > 2 and w.lower() not in skip]


def spread(t, first, amount, paid):
    """One deposit over the months it pays: [(month, dollars)], from `first` on, the rest of a month before the next one; up to
    six months. None when it is more than that. paid = {(tenancy, month): received so far}."""
    rent, left, out = int(round((t["rent"] or 0) * 100)), int(round(amount * 100)), []
    if not rent:
        return [(first, amount)]
    y, m = int(first[:4]), int(first[5:7])
    for k in range(6):
        n = y * 12 + m - 1 + k
        ym = "%04d-%02d" % (n // 12, n % 12 + 1)
        room = rent - int(round(paid.get((t["id"], ym), 0) * 100))
        if room > 0:
            out.append((ym, min(room, left) / 100.0))
            left -= min(room, left)
        if left <= 0:
            return out
    return None


def paid_map(pf, items=()):
    """What each tenant has paid per month: the ledger plus the lines already sorted in this file."""
    paid = {}
    for e in pf["ledger"]:
        if e["category"] == "rent" and e.get("tenancy_id"):
            k = (e["tenancy_id"], e.get("rent_month"))
            paid[k] = paid.get(k, 0) + e["amount"]
    for x in items:
        if x["group"] == "ready" and x["category"] == "rent" and x["tenancy_id"]:
            for ym, v in x.get("parts") or [(x["rent_month"], x["amount"])]:
                paid[(x["tenancy_id"], ym)] = paid.get((x["tenancy_id"], ym), 0) + v
    return paid


def sort(lines, pf):
    """pf = get_portfolio's reply (gl.data()). Pure sorting: nothing is saved."""
    props = [p for p in pf["properties"] if not p.get("archived")]
    only = props[0]["id"] if len(props) == 1 else None
    tens = [t for t in pf["tenancies"] if t["status"] == "active"]
    rules = dict((r["needle"], r) for r in (pf.get("books") or {}).get("rules", []))
    regular = list((pf.get("books") or {}).get("regular", []))
    free = {}      # (kind, cents) -> ledger entries nobody matched yet, so two equal charges need two equal entries
    paid = paid_map(pf)      # (tenancy, month) -> received so far
    payers = dict((k, v.get("tenancy_id")) for k, v in ((pf.get("plan") or {}).get("payer") or {}).items())   # who sends whose rent, learned from earlier files
    several = {}   # (tenancy, day, cents) -> rent entries of one deposit that paid several months
    for e in pf["ledger"]:
        free.setdefault((e["kind"], int(round(e["amount"] * 100))), []).append({"day": _day(e["date"]), "e": e})
        if e["category"] == "rent" and e.get("tenancy_id"):
            several.setdefault((e["tenancy_id"], e["date"]), []).append(e)
    several = [(es, _day(es[0]["date"]), int(round(sum(e["amount"] for e in es) * 100))) for es in several.values() if len(es) > 1]
    places = [(p, [w for w in re.split(r"[^A-Z0-9]+", plain(p["name"] + " " + (p.get("address") or "")).upper()) if len(w) > 3 and not w.isdigit()
                   and w not in ("STREET", "AVENUE", "ROAD", "LANE", "HOUSE", "DUPLEX", "TRIPLEX", "CONDO", "COTTAGE", "UNIT")]) for p in props]
    out = []
    for ln in lines:
        kind, cents = ("income" if ln["amount"] > 0 else "expense"), int(round(abs(ln["amount"]) * 100))
        up = plain(ln["text"]).upper()
        low = up.lower()
        words = re.split(r"[^A-Z]+", up)
        s = dict(ln, needle=needle_of(ln["text"]), kind=kind, group="ask", category="", property_id=only, tenancy_id=None, rent_month=None,
                 regular_id=None, why="", parts=None)
        out.append(s)
        # already there?
        day = _day(ln["date"])
        near = sorted([x for x in free.get((kind, cents), []) if abs(x["day"] - day) <= 5], key=lambda x: abs(x["day"] - day))
        if near:
            free[(kind, cents)].remove(near[0])
            e = near[0]["e"]
            s.update(group="have", category=e["category"], property_id=e.get("property_id"), tenancy_id=e.get("tenancy_id"), rent_month=e.get("rent_month"), why="In your ledger on " + e["date"])
            continue
        whole = next((x for x in several if kind == "income" and x[2] == cents and abs(x[1] - day) <= 5), None)
        if whole:
            several.remove(whole)
            for e in whole[0]:
                rest = free.get(("income", int(round(e["amount"] * 100))), [])
                rest[:] = [x for x in rest if x["e"] is not e]
            e = whole[0][0]
            s.update(group="have", category="rent", property_id=e.get("property_id"), tenancy_id=e.get("tenancy_id"), rent_month=e.get("rent_month"),
                     why="In your ledger on %s, as %d months" % (e["date"], len(whole[0])))
            continue
        needle = str(s["needle"] or "")
        rule = rules.get(needle) if len(needle) >= 3 else None
        if rule and rule["category"] == "skip":
            s.update(group="out", category="skip", why="You left this out before")
            continue
        if kind == "income":
            _income(s, tens, paid, words, cents, payers.get(needle) if len(needle) >= 3 else None)
            if s["group"] == "ready" or s["tenancy_id"]:
                continue
            if rule and rule["category"] != "skip":
                s.update(category=rule["category"], property_id=rule.get("property_id") or s["property_id"], why="Sorted like last time")
                s["group"] = "ready" if s["property_id"] and s["category"] != "rent" else "ask"
            continue
        # money out: a regular cost, then what you chose last time, then the words on the line
        reg = next((r for r in regular if int(round(r["amount"] * 100)) == cents and abs(_day(r["next_due"]) - day) <= 12), None)
        if reg:
            regular.remove(reg)
            s.update(group="ready", category=reg["category"], property_id=reg["property_id"], regular_id=reg["id"], why="Regular cost: " + reg["memo"])
            continue
        if rule:
            s.update(category=rule["category"], property_id=rule.get("property_id") or s["property_id"], why="Sorted like last time")
        else:
            for keys, cat, why in WORDS:
                if any(re.search(r"(^|[^a-z])" + re.escape(k) + (r"(?![a-z])" if len(k) <= 4 else ""), low) for k in keys):
                    s.update(category=cat, why=why or "Recognised from the description")
                    break
        if s["category"] == "skip":
            s["group"] = "out"
            continue
        if not s["property_id"]:
            hit = [p["id"] for p, ws in places if any(w in up for w in ws)]
            if len(hit) == 1:
                s["property_id"] = hit[0]
        s["group"] = "ready" if s["category"] and s["property_id"] else "ask"
    return out


def _income(s, tens, paid, words, cents, payer=None):
    """Whose rent is it? The sender you matched before, the full (or remaining) amount for an open month, a name on the line, or both."""
    best = []
    known = [t for t in tens if t["id"] == payer]
    for t in known or tens:
        rent = int(round((t["rent"] or 0) * 100))
        if not rent:
            continue
        named = bool(known) or any(w in words for w in _names(t))
        for i, ym in enumerate(_months_near(s["date"])):
            if t.get("start_date") and ym < t["start_date"][:7]:
                continue
            got = int(round(paid.get((t["id"], ym), 0) * 100))
            left = rent - got
            if left <= 0:
                continue
            if cents == left or named:
                best.append(((4 if cents == left else 0) + (5 if named else 0) - i, t, ym, named, cents == left))
                break
    if not best:
        return
    best.sort(key=lambda b: -b[0])
    score, t, ym, named, full = best[0]
    tie = len(best) > 1 and best[1][0] == score
    s.update(category="rent", property_id=t["property_id"], tenancy_id=t["id"], rent_month=ym,
             why=(("Rent: same sender as before" if known else "Rent: name and amount match") if named and full else "Part of the rent: " + ("same sender as before" if known else "the name matches")
                  if named else "Same amount as the rent"))
    if tie:
        s.update(tenancy_id=None, property_id=None, why="Two tenants pay this amount: whose rent is it?")
        return
    parts = spread(t, ym, cents / 100.0, paid)
    if parts is None:
        s.update(why="More than six months of rent from this tenant: what is it?", tenancy_id=None, category="", rent_month=None)
        return
    if len(parts) > 1:
        s.update(parts=parts, why="More than one month: " + ("same sender as before" if known else "the name matches"))
    s["group"] = "ready"
    for m, v in parts:
        paid[(t["id"], m)] = paid.get((t["id"], m), 0) + v


def totals(items):
    out = {"n": len(items), "in": 0, "out": 0}
    for g in ("ready", "ask", "have", "out"):
        out["n_" + g] = len([1 for x in items if x["group"] == g])
    out["in"] = sum(x["amount"] for x in items if x["amount"] > 0)
    out["out"] = -sum(x["amount"] for x in items if x["amount"] < 0)
    return out


SAMPLE = """Date,Description,Withdrawals,Deposits,Balance
"""


def sample(pf):
    """An example statement for the sample portfolio (and anyone who wants to see it work first): real tenants and
    amounts from what is on the page, invented shops."""
    today = pf["today"][:10]
    y, m = int(today[:4]), int(today[5:7])
    days = [dt.date(y, m, 1) + dt.timedelta(days=k) for k in range(0, 28)]
    days = [d for d in days if d.isoformat() <= today] or [dt.date(y, m, 1)]
    pick = lambda k: days[min(k, len(days) - 1)].isoformat()  # noqa: E731
    rows = []
    for t in [t for t in pf["tenancies"] if t["status"] == "active"][:4]:
        rows.append([pick(t["due_day"] - 1), "INTERAC E-TRANSFER FROM " + (t["tenant_name"] or "").upper(), "", "%.2f" % t["rent"]])
    for r in (pf.get("books") or {}).get("regular", [])[:2]:
        if r["next_due"] <= today:
            rows.append([r["next_due"], "PREAUTHORIZED DEBIT " + r["memo"].upper(), "%.2f" % r["amount"], ""])
    rows += [[pick(5), "POS PURCHASE HOME DEPOT #7123", "84.17", ""], [pick(5), "POS PURCHASE HOME DEPOT #7123", "84.17", ""],
             [pick(8), "HYDRO BILL PAYMENT", "112.40", ""], [pick(9), "MORTGAGE PAYMENT NORTHBANK", "1951.22", ""],
             [pick(11), "CHQ 0218", "260.00", ""], [pick(12), "MONTHLY ACCOUNT FEE", "11.95", ""]]
    rows.sort(key=lambda r: r[0])
    return SAMPLE + "\n".join(",".join(['"%s"' % c if "," in c else c for c in r] + [""]) for r in rows) + "\n"
