"""Keep, sell or refinance: one rental, three roads, the same number of years (Pages/Deal). Pure Python, month by month.

compare(i) -> {"keep": road, "sell": road, "refi": road}, road = {now, cash, end, invested, total, rows: [(label, amount)], points}
  now       cash in hand today (sale or refinance money)          cash      rent minus costs and loan over the years
  end       what a sale would leave at the end, after the loan    invested  growth on money that was put aside
  total     what you would have at the end, before income tax; points = the same number year by year (for the chart)
Money put aside grows at `invest` % a year; months that cost money are paid from the same pot, so all three roads are
measured the same way. No tax, no inflation, no empty months unless they are in the costs: the page says so.
"""


def month_rate(year_pct, compounding="semiannual"):
    r = float(year_pct or 0) / 100.0
    return (1 + r / 2) ** (1 / 6.0) - 1 if compounding == "semiannual" else r / 12.0


def payment(loan, year_pct, years, compounding="semiannual"):
    n, i = int(round(years * 12)), month_rate(year_pct, compounding)
    if loan <= 0 or n <= 0:
        return 0.0
    return loan / n if not i else loan * i / (1 - (1 + i) ** -n)


def _road(i, now, loan, pay, rate, own=True):
    years, inv = int(i["years"]), (1 + i["invest"] / 100.0) ** (1 / 12.0) - 1
    mr = month_rate(rate, i.get("compounding") or "semiannual")
    pot, cash, bal, points = now, 0.0, loan, []

    def left(y):
        if not own:
            return 0.0
        v = i["value"] * (1 + i["growth"] / 100.0) ** y
        return v * (1 - i["sell_pct"] / 100.0) - bal
    points.append(pot + left(0))
    for m in range(years * 12):
        pot *= 1 + inv
        if own:
            y = m // 12
            due = min(pay, bal * (1 + mr)) if bal > 0.005 else 0.0
            net = i["rent"] * (1 + i["rent_growth"] / 100.0) ** y - i["costs"] * (1 + i["cost_growth"] / 100.0) ** y - due
            bal = max(0.0, bal * (1 + mr) - due)
            pot += net
            cash += net
        if m % 12 == 11:
            points.append(pot + left((m + 1) // 12))
    end = left(years)
    return {"now": now, "cash": cash, "end": end, "invested": pot - now - cash, "total": pot + end, "points": points, "pay": pay, "balance": bal,
            "monthly": (i["rent"] - i["costs"] - pay) if own else 0.0}


def compare(i):
    """i: value, balance, pay (loan a month), rate, rent, costs (a month), sell_pct, growth, rent_growth, cost_growth, invest, years, compounding,
    loan_pct, new_rate, new_years, refi_costs, penalty."""
    out = {"keep": _road(i, 0.0, i["balance"], i["pay"], i["rate"])}
    out["sell"] = _road(i, i["value"] * (1 - i["sell_pct"] / 100.0) - i["balance"] - i["penalty"], 0.0, 0.0, 0.0, own=False)
    loan = i["value"] * i["loan_pct"] / 100.0
    out["refi"] = _road(i, loan - i["balance"] - i["penalty"] - i["refi_costs"], loan, payment(loan, i["new_rate"], i["new_years"], i.get("compounding") or "semiannual"), i["new_rate"])
    out["refi"]["loan"] = loan
    return out
