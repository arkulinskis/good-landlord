"""Divide one bill by a rule, to the cent (Dialogs/SplitCost). Pure Python: tools/testing/test_client.py runs it.

    shares(amount, weights) -> [cents]: always adds up to the bill; the cents left over after rounding down go to the
    shares that lost the most by rounding (then to the first in the list), so nobody is chosen by hand.
"""
MODES = [("equal", "The same for each"), ("own", "Shares I set"), ("size", "By floor area"), ("rent", "By rent")]
UNIT = {"equal": "", "own": "share", "size": "sq ft or m\u00b2", "rent": "rent a month"}


def cents(amount):
    return int(round(float(amount or 0) * 100))


def shares(amount, weights):
    total, ws = cents(amount), [max(0.0, float(w or 0)) for w in weights]
    s = sum(ws)
    if not ws or s <= 0:
        return [0 for _ in ws]
    exact = [total * w / s for w in ws]
    out = [int(x + 1e-9) for x in exact]
    left = total - sum(out)
    order = sorted([i for i in range(len(ws)) if ws[i] > 0], key=lambda i: (-(round(exact[i] - out[i], 9)), i))
    for k in range(left):
        out[order[k % len(order)]] += 1
    return out


def maths(amount, weights, money):
    """One line of working per share: '$1,240.00 x 60 / 100 = $744.00' (money(v) formats an amount)."""
    s = sum(max(0.0, float(w or 0)) for w in weights)
    out = []
    for w, c in zip(weights, shares(amount, weights)):
        if not s:
            out.append("")
            continue
        low = int(cents(amount) * max(0.0, float(w or 0)) / s + 1e-9)
        out.append("%s \u00d7 %s / %s = %s%s" % (money(amount), _n(w), _n(s), money(low / 100.0), " + %d\u00a2 of rounding" % (c - low) if c > low else ""))
    return out


def rounding(amount, weights):
    """How many cents were handed out after rounding down (shown under the table)."""
    s = sum(max(0.0, float(w or 0)) for w in weights)
    if s <= 0:
        return 0
    return cents(amount) - sum(int(cents(amount) * max(0.0, float(w or 0)) / s + 1e-9) for w in weights)


def _n(v):
    return ("%.2f" % float(v or 0)).rstrip("0").rstrip(".")
