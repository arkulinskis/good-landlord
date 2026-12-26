"""How often is the receipt reader right? Judges the texts tools/ui/receipts.js read (a JSON file of its items) with client_code/receipt_read.py.
    python -I tools/testing/receipt_rate.py items.json
"right" = the suggestion is exact. "flagged" = wrong or two readings, and the page says so (check it / it can be read two ways)."""
import importlib
import json
import sys
import types
from pathlib import Path

sys.dont_write_bytecode = True
pkg = types.ModuleType("cc")
pkg.__path__ = [str(Path(__file__).resolve().parents[2] / "client_code")]
sys.modules["cc"] = pkg
rr = importlib.import_module("cc.receipt_read")
items = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
for lang in ("en", "fr"):
    mine = [i for i in items if i["want"]["lang"] == lang]
    n = {"total": 0, "total sure": 0, "sure but wrong": 0, "date": 0, "date two ways": 0, "shop": 0, "category": 0}
    for i in mine:
        w, g = i["want"], rr.read(i["text"], "2026-12-31", "qc")
        good = g["total"] is not None and abs(g["total"] - w["total"]) < 0.005
        n["total"] += good
        n["total sure"] += good and g["sure"]
        n["sure but wrong"] += g["sure"] and not good
        two = len(g["dates"]) > 1
        n["date"] += g["date"] == w["date"] and not two
        n["date two ways"] += two and w["date"] in g["dates"]
        plain = lambda s: "".join(c for c in rr.flat(s) if c.isalnum())  # noqa: E731
        n["shop"] += plain(g["shop"]) == plain(w["shop"])
        n["category"] += bool(g["category"])
        if not good or w["date"] not in g["dates"] or plain(g["shop"]) != plain(w["shop"]):
            print("  %s wanted %s %.2f %s | got %s %s %s %s" % (lang, w["shop"], w["total"], w["date"], g["shop"], g["total"], g["dates"], "sure" if g["sure"] else "unsure"))
    print(lang, "of %d:" % len(mine), ", ".join("%s %d" % x for x in n.items()), "| median %.1f s" % (sorted(i["ms"] for i in mine)[len(mine) // 2] / 1000))
