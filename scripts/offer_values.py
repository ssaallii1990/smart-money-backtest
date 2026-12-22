"""Final offer value (£m) for AIM companies that were taken over, from the firm-offer announcements.

Usage: python3 scripts/offer_values.py
Reads data/rns/bids.csv (scheme / offer announcements), downloads their text (cached, git-ignored),
and looks for "values the entire ... share capital of X at approximately £N million".
The latest value found per company wins (raised offers replace earlier ones).
Writes data/rns/offer_values.csv: company, published, value_m, url.
"""
import csv, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rns_holdings import text_of, ART
from takeover_study import norm

R = Path(__file__).resolve().parent.parent
RX = re.compile(r"(?:valu(?:es|ing)\s+(?:the\s+)?(?:entire|whole|fully diluted|existing)|equity value|valu(?:es|ing) [A-Z][^£.]{0,60}? at)"
                r"[^£]{0,160}?£\s?([\d,]+(?:\.\d+)?)\s*(million|m\b|billion|bn\b)", re.I)

def value_in(link):
    """(offer value £m, normalised heading text) or None."""
    try:
        t = text_of(link)
    except Exception:
        return None
    m = RX.search(t)
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return (v * 1000 if m.group(2).lower().startswith("b") else v), " " + norm(t[:4000]) + " "

def main():
    rows = [r for r in csv.DictReader((R / "data" / "rns" / "bids.csv").open(encoding="utf-8"))
            if r["type_code"] in ("SOA", "OFF", "OFB") and r["published"] >= "2023-06-01"]
    links = [r["url"].replace(ART, "") for r in rows]
    with ThreadPoolExecutor(3) as ex:
        vals = list(ex.map(value_in, links))
    # Offers are often filed under the buyer's name: the target is the company that left AIM
    # whose name appears in the heading (longest match wins).
    names = sorted({norm(r["company"]) for r in csv.DictReader((R / "data" / "lse" / "leavers.csv").open(encoding="utf-8"))
                    if r["market"] == "AIM"} | {norm(r["company"]) for r in rows}, key=len, reverse=True)
    best = {}
    for r, got in zip(rows, vals):
        if not got:
            continue
        v, head = got
        hl = " " + norm(r["headline"]) + " "
        tgt = (next((n for n in names if len(n) >= 2 and f" {n} " in hl), None)  # headline first
               or next((n for n in names if len(n) >= 2 and f" {n} " in head), None))
        if tgt and (tgt not in best or r["published"] >= best[tgt][0]):
            best[tgt] = (r["published"], v, r["url"])
    with (R / "data" / "rns" / "offer_values.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["company", "published", "value_m", "url"])
        for c, (d, v, u) in sorted(best.items()):
            w.writerow([c, d, f"{v:g}", u])
    print(f"{len(rows)} announcements read; offer value found for {len(best)} companies")

if __name__ == "__main__":
    main()
