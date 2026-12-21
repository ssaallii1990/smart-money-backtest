"""Download daily price history from Yahoo Finance into data/prices/<symbol>.csv.

Usage: python3 scripts/prices.py SYMBOL [SYMBOL ...]   (for example AO.L ^FTAI)
Columns: date, close, adjclose (adjclose includes dividends). Prices as Yahoo gives them
(London shares are in pence). Delisted companies are usually missing: their exit
prices go in data/exits.csv by hand, with the source.
"""
import csv, json, sys, time, urllib.request, datetime as dt
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "prices"

def fetch(sym: str) -> int:
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}"
           f"?period1=1577836800&period2={int(time.time())}&interval=1d&events=div,split")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        data = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print(f"{sym}: FAILED ({e})"); return 0
    res = (data.get("chart") or {}).get("result")
    if not res or not res[0].get("timestamp"):
        print(f"{sym}: no data"); return 0
    r = res[0]; q = r["indicators"]["quote"][0]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    rows = [(dt.datetime.utcfromtimestamp(t).date().isoformat(), c, a)
            for t, c, a in zip(r["timestamp"], q["close"], adj) if c is not None]
    with (OUT / f"{sym.replace('^','_')}.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "close", "adjclose"]); w.writerows(rows)
    print(f"{sym}: {len(rows)} days, {rows[0][0]} to {rows[-1][0]}, last {rows[-1][1]} {r['meta'].get('currency')}")
    return len(rows)

if __name__ == "__main__":
    import urllib.parse
    OUT.mkdir(parents=True, exist_ok=True)
    for s in sys.argv[1:]:
        fetch(s); time.sleep(0.5)
