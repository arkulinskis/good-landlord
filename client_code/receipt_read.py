"""What a receipt says: date, total, shop and a likely category from the letters a photo gave (gl-ocr.js). Pure Python.

    read(text, today, region) -> {shop, total, total_line, sure, date, dates, date_line, category, taxes, currency}
Everything is a suggestion next to the picture (Components/ReceiptReader); nothing is filled in without a tap on "Use these".
total is "sure" when it adds up (subtotal + taxes) or stands on two lines and fits the subtotal. A date like 03/04/2026 comes back with both readings.
French and English; amounts like 1 234,56 $, $1,234.56 and 1.234,56.
"""
import datetime as dt
import re

from . import statement

MONTHS = {"jan": 1, "janv": 1, "january": 1, "janvier": 1, "feb": 2, "fev": 2, "fevr": 2, "february": 2, "fevrier": 2, "mar": 3, "mars": 3, "march": 3, "apr": 4, "avr": 4, "april": 4,
          "avril": 4, "may": 5, "mai": 5, "jun": 6, "juin": 6, "june": 6, "jul": 7, "juil": 7, "july": 7, "juillet": 7, "aug": 8, "aou": 8, "aout": 8, "august": 8, "sep": 9, "sept": 9,
          "september": 9, "septembre": 9, "oct": 10, "october": 10, "octobre": 10, "nov": 11, "november": 11, "novembre": 11, "dec": 12, "december": 12, "decembre": 12}
_M = r"[a-z]{3,9}"


def _month(word):
    """'aug', 'AUGU' and 'august' are all 8; 'jui' could be June or July, so it is none."""
    if word in MONTHS:
        return MONTHS[word]
    hits = set(n for name, n in MONTHS.items() if name.startswith(word))
    return hits.pop() if len(hits) == 1 else 0


AMOUNT = re.compile(r"(?<![\w.,/:-])-?\$?\s?(\d{1,3}(?:[ ,.]\d{3})+[.,]\d{2}|\d+\s?[.,]\s?\d{2})(?![\w/:%]|[.,-]\d)")
TOTAL = [(re.compile(r"\b(grand total|total a payer|montant total|montant du|montant a payer|solde a payer|amount due|total due|balance due|total to pay)\b"), 5),
         (re.compile(r"(?<!sous.)(?<!sub.)(?<!sous)(?<!sub)\btotal\b"), 4), (re.compile(r"\b(visa|mastercard|master card|interac|debit|credit card|amex|comptant|cash|montant|amount|paye|paid)\b"), 2)]
NOT_TOTAL = re.compile(r"sous.?total|sub.?total|total (?:des )?(?:taxes?|tax|items?|articles?|savings?|rabais|economies)|items? total|change|monnaie|rendu|points|epargne|rabais|remise due|cash back")
SUB = re.compile(r"sous.?total|sub.?total|montant avant taxes|before tax")
TAX = re.compile(r"\b(t\.?p\.?s|g\.?s\.?t|t\.?v\.?q|q\.?s\.?t|h\.?s\.?t|t\.?v\.?h|p\.?s\.?t|vat|tva|sales tax|taxe?s?)\b")
SKIP_SHOP = re.compile(r"bienvenue|welcome|merci|thank|facture|invoice|receipt|recu|tel|phone|www|http|@|\bno\b|caisse|cashier|date|client|customer|copie|copy|page|sold to|vendu a|bill to|rue|street|avenue|boul|"
                       r"\b(?:qc|on|h\d[a-z])\b")
EXTRA = [(["quincaill", "hardware", "lumber", "bois ", "tuyau", "faucet", "robinet", "chauffe", "furnace", "fournaise", "heater", "serrure", "peinture", "paint", "couvreur", "drain", "vitrier",
           "window repair", "menuis", "carpent", "electro", "repair", "reparation"], "repairs"),
         (["ramonage", "chimney", "extincteur", "conciergerie"], "wages"), (["taxe fonciere", "compte de taxes", "avis d'imposition", "tax bill"], "property_tax"),
         (["prime", "premium", "policy", "police no"], "insurance"), (["essence", "petro-canada", "esso", "ultramar", "couche-tard", "parking", "stationnement"], "travel")]


def flat(s):
    return statement.plain(s).lower().replace("\u2019", "'")


def value(text):
    """'1 234,56' / '1,234.56' / '1.234,56' -> 1234.56"""
    s = re.sub(r"[^\d.,]", "", text)
    cut = max(s.rfind("."), s.rfind(","))
    return float((re.sub(r"\D", "", s[:cut]) or "0") + "." + s[cut + 1:]) if cut >= 0 else float(s or 0)


def _tidy(line):
    """Letters a camera mistakes for digits, only inside something that is already half a number: '1O.5O' -> '10.50'."""
    def fix(m):
        w = m.group(0)
        return re.sub("[lI|]", "1", re.sub("[oO]", "0", w)).replace("S", "5") if sum(c.isdigit() for c in w) >= 2 else w
    return re.sub(r"(?<![A-Za-z])[\dOolI|S]+[.,]\s?[\dOolI|S]{2}(?![A-Za-z])", fix, line)


def _iso(y, m, d):
    try:
        return dt.date(y if y > 99 else 2000 + y, m, d).isoformat()
    except ValueError:
        return None


def dates(line, region="qc"):
    """Every reading of every date on a line: [(iso, sure)]."""
    f, out = flat(line), []
    for m in re.finditer(r"(?<!\d)(20\d\d)\s?[-/.]\s?(\d{1,2})\s?[-/.]\s?(\d{1,2})(?!\d|[^\s\w.,;:)|-])", f):
        out.append([_iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))])
    for m in re.finditer(r"(?<!\d)(\d{1,2})(?:er|st|nd|rd|th)?[\s.-]*(?:de\s+)?(" + _M + r")\b\.?[\s,.-]*(20\d\d|\d\d)(?!\d)", f):
        if _month(m.group(2)):
            out.append([_iso(int(m.group(3)), _month(m.group(2)), int(m.group(1)))])
    for m in re.finditer(r"\b(" + _M + r")(?![a-z])\.?\s*(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(20\d\d)(?!\d)", f):
        if _month(m.group(1)):
            out.append([_iso(int(m.group(3)), _month(m.group(1)), int(m.group(2)))])
    if not out:
        for m in re.finditer(r"(?<![\d/.-])(\d{1,2})\s?([-/.])\s?(\d{1,2})\s?\2\s?(20\d\d|\d\d)(?![\d/-])", f):
            a, b, y = int(m.group(1)), int(m.group(3)), int(m.group(4))
            two = [_iso(y, b, a), _iso(y, a, b)] if region != "us" else [_iso(y, a, b), _iso(y, b, a)]
            if len(m.group(4)) == 2 and a > 12:
                two = [_iso(a, b, y)] + two    # 26/11/04 printed as year/month/day
            out.append(two)
    seen = []
    for opts in out:
        opts = [o for i, o in enumerate(opts) if o and o not in opts[:i]]
        if opts:
            seen.append(opts)
    return seen


def category(text):
    f = flat(text)
    for keys, cat in EXTRA:
        if any(re.search(r"(?<![a-z])" + re.escape(k), f) for k in keys):
            return cat
    for keys, cat, _ in statement.WORDS:
        if cat != "skip" and any(re.search(r"(?<![a-z])" + re.escape(k) + (r"(?![a-z])" if len(k) <= 4 else ""), f) for k in keys):
            return cat
    return ""


def read(text, today, region="qc"):
    lines = [_tidy(re.sub(r"\s+", " ", x)).strip() for x in (text or "").split("\n")]
    lines = [x for x in lines if x]
    out = {"shop": "", "total": None, "total_line": "", "sure": False, "date": "", "dates": [], "date_line": "", "category": "", "taxes": [], "currency": ""}
    # the total
    found, sub, taxes, every = [], None, [], []
    for n, ln in enumerate(lines):
        f = flat(ln)
        vals = [value(m.group(1)) for m in AMOUNT.finditer(ln)]
        words = f
        if not vals and n + 1 < len(lines) and re.search(r"total|montant|amount", f):
            nxt = [value(m.group(1)) for m in AMOUNT.finditer(lines[n + 1])]
            if nxt and not re.search(r"[a-z]{3}", flat(lines[n + 1])):
                vals = nxt[:1]
        if not vals:
            continue
        every += [(v, n) for v in vals]
        if SUB.search(words):
            sub = vals[-1]
            continue
        if NOT_TOTAL.search(words):
            continue
        hit = next((w for p, w in TOTAL if p.search(words)), 0)
        if hit < 4 and TAX.search(words):
            taxes.append(vals[-1])
            continue
        if hit:
            found.append((hit, vals[-1], ln))
    if found:
        found = [x for x in found if x[1] > 0] or found
        best = max(found, key=lambda x: (x[0], x[1]))
        adds = sub is not None and abs(sub + sum(taxes) - best[1]) < 0.03
        twice = len([1 for x in found if abs(x[1] - best[1]) < 0.005]) > 1
        if not adds and sub is not None:
            for x in found:
                if abs(sub + sum(taxes) - x[1]) < 0.03:
                    best, adds = x, True
                    break
        out.update(total=best[1], total_line=best[2], sure=bool(adds or (twice and (sub is None or sub - 0.005 <= best[1] <= sub * 1.25))))
    elif every:
        v, n = max(every)
        out.update(total=v, total_line=lines[n])
    out["taxes"] = taxes
    # the date: not in the future, not older than about three years; a sentence about returns or points is no purchase date
    late, old = today, (dt.date(int(today[:4]) - 3, 1, 1)).isoformat()
    cands = []
    for n, ln in enumerate(lines):
        for opts in dates(ln, region):
            opts = [o for o in opts if old <= o <= late]
            if opts:
                f = flat(ln)
                score = (2 if re.search(r"\bdate\b|achat|purchase|emis|issued|vente|sale", f) else 0) + (1 if re.search(r"\d{1,2}\s?[:h]\s?\d\d", f) else 0) - \
                    (3 if re.search(r"retour|return|expir|echeance|due|valid|avant le|before|until|jusqu", f) else 0) + (1 if len(opts) == 1 else 0)
                cands.append((score, -n, opts, ln))
    if cands:
        best = max(cands, key=lambda c: (c[0], c[1]))
        out.update(date=best[2][0], dates=best[2], date_line=best[3])
    # the shop: the first line that reads like a name
    for ln in lines[:7]:
        f = flat(ln)
        letters = sum(c.isalpha() for c in ln)
        if letters >= 4 and letters >= 0.6 * len(ln.replace(" ", "")) and re.search(r"[a-z]{3}", f) and not SKIP_SHOP.search(f) and not AMOUNT.search(ln):
            name = re.sub(r"^(?:\W+|\w{1,2}\]\s*|\d\s+)+|[^\w.)]+$", "", ln)
            out["shop"] = re.sub(r"\s\d{1,2}$", "", name)[:60]  # specks beside the name read as a digit or two
            break
    out["category"] = category(out["shop"]) or category("\n".join(lines))
    f = flat(text or "")
    out["currency"] = "EUR" if "\u20ac" in (text or "") else "GBP" if "\u00a3" in (text or "") else "CAD" if re.search(r"tps|tvq|gst|hst|\bqc\b|cad|quebec", f) else "USD" if "usd" in f else ""
    return out
