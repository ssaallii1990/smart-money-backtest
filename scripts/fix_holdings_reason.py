"""One-off repair (2026-12-30): re-read every stake notice to (1) fill the new "reason" column
("passive" when only the company's share count changed, e.g. after a buyback), and (2) read
"<3.000%" in the resulting position as 0 (fell below 3%), which was left blank before.
Example: Marwyn Value Investors, 23 Dec 2026: Octopus's stake "rose" to 3.39% while it held
fewer shares, because the company cancelled shares; its October cut to <3% was also missed.
Safe to re-run: notices already fetched come from data/rns/cache.
Usage: python3 scripts/fix_holdings_reason.py"""
import csv, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rns_holdings as rh

rh.CACHE.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader(rh.OUT.open(encoding="utf-8")))

def fetch(r):
    for wait in (0, 30, 120, 300):              # the FCA site sometimes refuses (403) for a while
        time.sleep(wait)
        try:
            return r, rh.text_of(r["url"].replace(rh.ART, ""))
        except Exception:
            pass
    return r, None

passive = below = missing = done = 0
with ThreadPoolExecutor(3) as ex:
    for r, t in ex.map(fetch, rows):
        done += 1
        if done % 5000 == 0:
            print(f"{done}/{len(rows)} read", flush=True)
        if t is None:
            missing += 1; r.setdefault("reason", ""); continue
        p = rh.parse(t)
        now, reason = p[4], p[6]
        if now == "0" and r["pct_now"] == "":
            r["pct_now"] = "0"; below += 1
            r["change"] = f"{-float(r['pct_before']):+.2f}" if r["pct_before"] else ""
        r["reason"] = reason
        passive += reason == "passive"
with rh.OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rh.FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
print(f"checked {len(rows)}: {passive} passive, {below} newly read as fell below 3%, could not read {missing}")
