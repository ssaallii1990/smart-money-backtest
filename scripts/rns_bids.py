"""Takeover announcements from the FCA National Storage Mechanism (headlines only, no downloads).

Usage: python3 scripts/rns_bids.py 2021-06-01 2026-12-31
Writes data/rns/bids.csv: published, type_code, type, company, headline, url
Codes: OFD Statement re Possible Offer, SOA Scheme of Arrangement, OFF Offer for, OFB Offer by,
       OLA Offer Lapsed, OTT Offer Talks Terminated.
Then writes data/rns/bid_targets.csv: one row per company that was the subject of a bid:
  company, first_seen (first announcement), last_seen, codes, lapsed (OLA/OTT seen), example headline.
"company" is the filer: for OFD and SOA that is usually the target; OFF/OFB can be the bidder.
"""
import csv, json, sys, time, urllib.request
from collections import defaultdict
from pathlib import Path
from rns_holdings import API, ART, HEAD

R = Path(__file__).resolve().parent.parent
OUT = R / "data" / "rns" / "bids.csv"
CODES = ["OFD", "SOA", "OFF", "OFB", "OLA", "OTT"]

def search_all(code, lo, hi):
    out, start = [], 0
    while True:
        body = {"from": start, "size": 100, "sortorder": "asc", "sort": "publication_date",
                "criteriaObj": {"criteria": [{"name": "latest_flag", "value": "Y"}, {"name": "type_code", "value": code}],
                                "dateCriteria": [{"name": "publication_date", "value": {"from": f"{lo}T00:00:00Z", "to": f"{hi}T23:59:59Z"}}]}}
        req = urllib.request.Request(API, data=json.dumps(body).encode(), headers=HEAD)
        hits = json.load(urllib.request.urlopen(req, timeout=60))["hits"]
        out += [h["_source"] for h in hits["hits"]]
        start += 100; time.sleep(0.3)
        if start >= hits["total"]["value"] or not hits["hits"] or start >= 10000:
            return out

def main(lo, hi):
    rows = []
    for code in CODES:
        # one year at a time keeps each search under the API's 10,000-result window
        y = int(lo[:4])
        while y <= int(hi[:4]):
            a, b = max(lo, f"{y}-01-01"), min(hi, f"{y}-12-31")
            for s in search_all(code, a, b):
                rows.append(dict(published=s["publication_date"][:10], type_code=code, type=s["type"],
                                 company=s["company"].strip(" ;"), headline=s["headline"][:150],
                                 url=ART + s["download_link"]))
            y += 1
        print(code, sum(r["type_code"] == code for r in rows))
    rows = sorted({r["url"]: r for r in rows}.values(), key=lambda r: (r["published"], r["company"]))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    t = defaultdict(lambda: dict(first_seen="9999", last_seen="", codes=set(), headline=""))
    for r in rows:
        if r["type_code"] in ("OFF", "OFB"):
            continue  # filer may be the bidder; the target files its own OFD / SOA
        c = t[r["company"].upper()]
        c["first_seen"] = min(c["first_seen"], r["published"]); c["last_seen"] = max(c["last_seen"], r["published"])
        c["codes"].add(r["type_code"]); c["headline"] = c["headline"] or r["headline"]
    for r in rows:  # lapses filed by bidders: match on the headline
        if r["type_code"] in ("OLA", "OTT"):
            for name, c in t.items():
                if name.split(" PLC")[0][:18] in r["headline"].upper():
                    c["codes"].add(r["type_code"])
    with (R / "data" / "rns" / "bid_targets.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["company", "first_seen", "last_seen", "codes", "lapsed", "headline"])
        for name, c in sorted(t.items(), key=lambda x: x[1]["first_seen"]):
            w.writerow([name, c["first_seen"], c["last_seen"], " ".join(sorted(c["codes"])),
                        "yes" if c["codes"] & {"OLA", "OTT"} else "", c["headline"]])
    print(f"{len(rows)} bid announcements; {len(t)} companies named as filer of OFD/SOA/OLA/OTT")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
