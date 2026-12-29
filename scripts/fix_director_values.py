"""One-off repair (2026-12-29): notices listing several purchases or sales were read from the
first line only (e.g. ProService, 20-21 July 2026: £3,455 recorded, £14,068 actually bought).
Re-reads every buy and sell notice with the fixed parser and updates price, volume, value and
action. Safe to re-run: notices already fetched come from data/rns/cache.
Usage: python3 scripts/fix_director_values.py"""
import csv, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rns_directors as rd
from rns_holdings import text_of, CACHE

CACHE.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader(rd.OUT.open(encoding="utf-8")))
todo = [r for r in rows if r["action"] in ("buy", "sell")]

def fetch(r):
    for wait in (0, 30, 120, 300):              # the FCA site sometimes refuses (403) for a while
        time.sleep(wait)
        try:
            return r, text_of(r["url"].replace(rd.ART, ""))
        except Exception:
            pass
    return r, None

changed = reclassed = missing = done = 0
with ThreadPoolExecutor(3) as ex:
    for r, t in ex.map(fetch, todo):
        done += 1
        if done % 1000 == 0:
            print(f"{done}/{len(todo)} read", flush=True)
        if t is None:
            missing += 1; continue
        n = rd.parse(t)
        if n["action"] != r["action"]:
            reclassed += 1
        if str(n["value_gbp"]) != r["value_gbp"] or n["action"] != r["action"]:
            changed += 1
        for k in ("action", "price_gbp", "volume", "value_gbp"):
            r[k] = n[k]
with rd.OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rd.FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
print(f"checked {len(todo)}: changed {changed} (of which {reclassed} no longer buy/sell), could not read {missing}")
