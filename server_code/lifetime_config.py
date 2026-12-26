"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
The free unit is counted in Portfolio.units_used; accounts from before payments keep all their units (was_free).
"""
APP_NAME = "Good Landlord"
FREE = [
    "One rental unit with everything below included: rent, expenses, receipts, statement import, regular costs",
    "The sealed tenant record, repairs and the tenant's own page",
    "The Québec rent increase helper with its notice, reminders for late rent, and lease dates with a calendar file",
    "Move-in and move-out reports with photos, signed by both of you",
    "Repairs from request to bill, receipts read from a photo, and bills split between homes",
    "Tax summary, year-end checklist, keep, sell or refinance, CSV export and printing",
]
PAID = [
    "Every rental unit you own, now and later",
    "The accountant pack: one .zip for the year with a summary per property, all transactions, rent by tenant, loan interest and receipts",
    "A read-only page of the year for your accountant, behind a link you can end",
]
PRICE = 49
CAPS = {}
FREE_CAPS = {}
