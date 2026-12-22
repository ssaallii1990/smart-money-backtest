"""One-off repair (2026-12-22): re-read pct_before for notices where an empty "previous position"
box was read as 8% (the "8." of the next section). Uses the cached notice text.
Usage: python3 scripts/fix_before8.py"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rns_holdings as rh
rows = list(csv.DictReader(rh.OUT.open(encoding="utf-8")))
fixed = missing = 0
for r in rows:
    if r["pct_before"] not in ("8", "8.0"):
        continue
    try:
        t = rh.text_of(r["url"].replace(rh.ART, ""))
    except Exception:
        missing += 1; continue
    before = rh.parse(t)[5]
    if before != r["pct_before"]:
        r["pct_before"] = before
        r["change"] = f"{float(r['pct_now']) - float(before):+.2f}" if r["pct_now"] and before else ""
        fixed += 1
with rh.OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rh.FIELDS); w.writeheader(); w.writerows(rows)
print(f"fixed {fixed}, could not read {missing}")
