"""Read "Director/PDMR Shareholding" notices (type DSH) from the FCA National Storage Mechanism.

Usage: python3 scripts/rns_directors.py 2026-12-14 2026-12-21 [--reparse]
Writes/updates data/rns/directors.csv (one row per notice; the first transaction in it).
Columns: published, issuer, isin, person, role, action, nature, price_gbp, volume, value_gbp,
         traded_on, place, aim, url
action is buy / sell / other. Grants, option exercises, share-plan and dividend shares and
"sold to pay tax" count as other: only a director choosing to put in or take out cash counts.
"""
import csv, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from rns_holdings import search, text_of, grab, ART, CACHE

R = Path(__file__).resolve().parent.parent
OUT = R / "data" / "rns" / "directors.csv"
FIELDS = ["published", "issuer", "isin", "person", "role", "action", "nature", "price_gbp", "volume",
          "value_gbp", "traded_on", "place", "aim", "url"]
OTHER = r"BAYE|sharesave|employee|exercis|grant|award|vest|option|share incentive|SIP|LTIP|plan|scheme|dividend|reinvest|transfer|gift|" \
        r"to cover|satisfy|tax|no change in beneficial|matching|partnership|free shares|bonus|conversion|subscription for|nil cost|nil-cost|lapse"

def action_of(nature):
    n = re.sub(r"\(?e\.g\.?[^)]*\)?", " ", nature.lower())     # form prompt "(e.g. whether acquisition or disposal)"
    if re.search(OTHER, n, re.I):
        return "other"
    # "Sale and purchase" at the same price is a move between the same person's accounts (e.g. into an ISA).
    if re.search(r"purchase|acquisition|bought|\bbuy\b", n) and re.search(r"\bsales?\b|disposal|sold|sell", n):
        return "other"
    if re.search(r"purchase|acquisition|acquire|bought|buy", n):
        return "buy"
    if re.search(r"\bsale\b|disposal|dispose|sold|sell", n):
        return "sell"
    return "other"

def price_gbp(s):
    """'£0.14' -> 0.14 ; '14.5p' / '14.5 pence' -> 0.145 ; 'GBP 1.2' -> 1.2 ; other currencies -> ''."""
    m = re.search(r"(£|GBP|GBX)?\s*(\d[\d,]*(?:\.\d+)?)\s*(p\b|pence|GBp|GBX)?", s, re.I)
    if not m or re.search(r"US\$|\$|USD|€|EUR|CAD|AUD|ZAR", s[:m.end()]):
        return ""
    v = float(m.group(2).replace(",", ""))
    if m.group(3) or (m.group(1) or "").upper() == "GBX":
        v /= 100
    return round(v, 6)

def price_and_volume(nums, pence_header=False):
    """Price/volume pairs from the "Price(s) and volume(s)" box. A notice often lists several
    purchases (one IMI notice was read as £31 instead of £313,880); add them all up and return the
    average price and total volume. Before 2026-12-29 only the first line was read."""
    # A price must carry a currency mark (£, GBP, p, pence); its volume is the next plain number.
    # Plain numbers in between (line numbers, dates, a "total" column) are skipped.
    marked = lambda s: re.search(r"£|GBP|GBX|\$|€|\d\s*(?:p\b|pence|GBp)", s, re.I)
    # Prices queue up, so "£1 £2 100 200" (all prices, then all volumes) pairs as (£1,100), (£2,200).
    pairs, waiting = [], []
    for s in nums:
        if marked(s):
            price = price_gbp(s)
            if price == "":
                return "", ""                       # not in pounds
            waiting.append(price)
        elif waiting:
            try: v = int(float(s.replace(",", "").strip()))
            except ValueError: v = 0
            if v:
                pairs.append((waiting.pop(0), v))
    if not pairs and pence_header:                  # unit only in the heading, e.g. "Price(s) (p)": price, volume, price, volume...
        for i in range(0, len(nums) - 1, 2):
            try: p, v = float(nums[i].replace(",", "")) / 100, int(float(nums[i + 1].replace(",", "")))
            except ValueError: break
            if v: pairs.append((p, v))
    if not pairs:                                   # no marked prices: read as before (first two numbers)
        p = price_gbp(nums[0]) if nums else ""
        try: v = int(float(re.sub(r"[^\d.]", "", nums[1]))) if len(nums) > 1 else ""
        except ValueError: v = ""
        return p, v
    vol = sum(v for _, v in pairs)
    return round(sum(p * v for p, v in pairs) / vol, 6), vol

def parse(t):
    person = grab(r"Details of the persons? discharging managerial responsibilit.{0,80}?Name\s*:?\s*(.*?)\s*(?:\d\.?\s*)?Reason for the notification", t)
    role = grab(r"Position/status\s*:?\s*(.*?)\s*(?:b\)\s*)?Initial notification", t)
    isin = grab(r"\b((?:GB|JE|GG|IE|IM|VG|KY|BM|CA|US|AU)[0-9A-Z]{9}\d)\b", t)
    nature = grab(r"Nature of the transactions?\s*:?\s*(.*?)\s*(?:[a-h]\)\s*)?(?:Currency|Price)", t)
    pv = grab(r"Price\(s\) and volume\(s\)\s*(.*?)\s*(?:[a-h]\)\s*)?Aggregated", t)
    pv = re.sub(r"Price\(s\)(?: per share)?|Volume\(s\)|Partnership Shares", " ", pv, flags=re.I).strip()
    # Drop dates ("15 Dec 2026", "15/12/2026") and line numbers ("1)", "2. ") so they aren't read as prices or volumes.
    pv = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\b", " ", pv, flags=re.I)
    pv = re.sub(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b", " ", pv)
    pv = re.sub(r"(?<![\d.,])\d{1,2}[.)]\s", " ", pv)
    nums = re.findall(r"(?:£|GBP|US\$|\$|€)?\s*\d[\d,]*(?:\.\d+)?\s*(?:p\b|pence|GBp)?", pv)
    heading = re.split(r"\d", pv, maxsplit=1)[0]
    # Prices in another currency (e.g. "CNY 6.60", "Currency: USD") are not pounds: leave the value blank.
    FOREIGN = r"\b(?:CNY|RMB|HKD|USD|EUR|CAD|AUD|ZAR|SEK|NOK|DKK|CHF|JPY|SGD|NZD|ILS|INR)\b"
    cur = grab(r"Currency\s*:?\s*(.{0,40})", t)
    foreign = (re.search(FOREIGN, pv) and not re.search(r"£|GBP|GBX|pence|\d\s*p\b", pv)) or \
              (re.search(FOREIGN, cur) and not re.search(r"GBP|GBX|£|pence|Pound", cur, re.I))
    price, vol = ("", "") if foreign else price_and_volume(nums, bool(re.search(r"\(p\)|\(pence\)|pence|\bGBp\b|\bGBX\b", heading)))
    when = grab(r"Date of (?:the )?transactions?\s*:?\s*(.*?)\s*(?:[a-h]\)\s*)?Place", t)
    place = grab(r"Place of (?:the )?transactions?\s*:?\s*(.*?)\s*(?:This information is provided|END\b|-end-|Notes|For further|Name of (?:the )?officer|Contacts?:|$)", t)[:80]
    aim = "yes" if re.search(r"\bAIM\b|AIMX", place) else ("no" if re.search(r"XLON|Main Market", place, re.I) else "")
    value = round(price * vol, 2) if price != "" and vol else ""
    return dict(person=person[:80], role=role[:80], isin=isin, action=action_of(nature), nature=nature[:120],
                price_gbp=price, volume=vol, value_gbp=value, traded_on=when[:30], place=place, aim=aim)

def main(day_from, day_to):
    CACHE.mkdir(parents=True, exist_ok=True)
    have = {}
    if OUT.exists() and "--reparse" not in sys.argv:
        have = {r["url"]: r for r in csv.DictReader(OUT.open(encoding="utf-8"))}
    docs = search(day_from, day_to, "DSH")
    todo = [d for d in docs if ART + d["download_link"] not in have and d["download_link"].endswith(".html")]
    def fetch(d):
        try:
            return d, text_of(d["download_link"])
        except Exception as e:
            print("skip", d["download_link"], e); return d, None
    with ThreadPoolExecutor(3) as ex:
        results = list(ex.map(fetch, todo))
    new = 0
    for d, t in results:
        if t is None:
            continue
        row = parse(t)
        row.update(published=d["publication_date"][:10], issuer=d["company"].strip(" ;"), url=ART + d["download_link"])
        have[row["url"]] = row; new += 1
    rows = sorted(have.values(), key=lambda r: (r["published"], r["issuer"]))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    print(f"Found {len(docs)} director notices, {new} new. File now has {len(rows)}; "
          f"{sum(r['action']=='buy' for r in rows)} buys, {sum(r['action']=='sell' for r in rows)} sells.")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
