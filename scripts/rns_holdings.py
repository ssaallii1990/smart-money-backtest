"""Read "Holding(s) in Company" notices (TR-1) from the FCA National Storage Mechanism.

Usage: python3 scripts/rns_holdings.py 2026-12-14 2026-12-21
Writes/updates data/rns/holdings.csv (one row per notice). Raw text is cached in
data/rns/cache/ (git-ignored) so re-runs don't download again.
Columns: published, issuer, isin, holder, shareholder, crossed_on, pct_now, pct_before, change, url, reason
pct_now "0" = fell below 3%. pct_before "" = none given or below 3% (a new stake).
reason "passive" = the notice says only "an event changing the breakdown of voting rights": the
percentage moved because the company's share count changed, not because the holder traded.
"""
import csv, json, re, sys, time, html, urllib.request, urllib.error
from pathlib import Path

R = Path(__file__).resolve().parent.parent
OUT = R / "data" / "rns" / "holdings.csv"
CACHE = R / "data" / "rns" / "cache"
API = "https://api.data.fca.org.uk/search?index=nsm-search"
ART = "https://data.fca.org.uk/artefacts/"
FIELDS = ["published", "issuer", "isin", "holder", "shareholder", "crossed_on", "pct_now", "pct_before", "change", "url", "reason"]
HEAD = {"Content-Type": "application/json", "User-Agent": "smart-money-backtest research script"}

def search(day_from, day_to, type_code="HOL"):
    out, start = [], 0
    while True:
        body = {"from": start, "size": 100, "sortorder": "asc", "sort": "publication_date",
                "criteriaObj": {"criteria": [{"name": "latest_flag", "value": "Y"}, {"name": "type_code", "value": type_code}],
                                "dateCriteria": [{"name": "publication_date", "value": {"from": f"{day_from}T00:00:00Z", "to": f"{day_to}T23:59:59Z"}}]}}
        req = urllib.request.Request(API, data=json.dumps(body).encode(), headers=HEAD)
        for wait in (30, 120, 300, 600, 0):
            try:
                hits = json.load(urllib.request.urlopen(req, timeout=60))["hits"]; break
            except urllib.error.HTTPError as e:
                if e.code not in (403, 429, 503) or not wait: raise
                print(f"FCA search refused ({e.code}), waiting {wait}s", flush=True); time.sleep(wait)
        time.sleep(0.5)
        out += [h["_source"] for h in hits["hits"]]
        start += 100
        if start >= hits["total"]["value"] or not hits["hits"]:
            return out

def text_of(link):
    f = CACHE / (link.replace("/", "_"))
    if f.exists():
        return f.read_text(encoding="utf-8")
    req = urllib.request.Request(ART + link, headers=HEAD)
    t = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    f.write_text(t, encoding="utf-8"); time.sleep(0.3)
    return t

def grab(pat, t):
    m = re.search(pat, t, re.I | re.S)
    return m.group(1).strip(" :") if m else ""

def parse(t):
    num = r"(\d{1,3}(?:\.\d+|,\d+(?=\s*%))?)"     # "5,71 %" is a European decimal comma = 5.71%
    city = r"\s*(?:City (?:and country )?of registered office|Country of registered office|4\.)"
    holder = grab(r"3\. Details of person subject to the notification obligation\s*\w*\s*Name\s*:?\s*(.*?)" + city, t)
    share = grab(r"4\. (?:Full name of shareholder\(s\)|Details of the shareholder).*?Name\s*:?\s*(.*?)" + city, t)
    isin = grab(r"\b(GB[0-9A-Z]{10}|JE[0-9A-Z]{10}|GG[0-9A-Z]{10}|IE[0-9A-Z]{10}|IM[0-9A-Z]{10}|VG[0-9A-Z]{10}|KY[0-9A-Z]{10})\b", t)
    crossed = grab(r"5\. Date on which the threshold was crossed or reached\s*v?i*\s*:?\s*(.{6,20}?)\s*6\.", t)
    now = grab(r"Resulting situation on the date on which threshold was crossed or reached\s*v?i*\s*" + num, t)
    if not now and re.search(r"Resulting situation on the date on which threshold was crossed or reached\s*v?i*\s*(?:Below|<\s*3|less than 3)", t, re.I):
        now = "0"  # fell below the 3% threshold (written "Below 3%", "<3.000%" or "less than 3%")
    # An empty "previous position" box is followed by "8. Notified details": don't read that 8 as 8%.
    before = grab(r"Position of previous notification \(if applicable\)\s*" + num + r"(?!\.?\s*Notified)", t)
    now, before = now.replace(",", "."), before.replace(",", ".")
    why = grab(r"Reason for (?:the )?notification\s*(.*?)\s*3\.\s*(?:Details|Full name)", t)[:400]
    passive = bool(re.search(r"event changing the breakdown of voting rights", why, re.I)) and \
        not re.search(r"acquisition or disposal", why, re.I)   # tick-box forms list every option: never passive
    return holder, share, isin, crossed, now, before, ("passive" if passive else "")

def main(day_from, day_to):
    CACHE.mkdir(parents=True, exist_ok=True)
    have = {}
    if OUT.exists() and "--reparse" not in sys.argv:
        have = {r["url"]: r for r in csv.DictReader(OUT.open(encoding="utf-8"))}
    docs = search(day_from, day_to)
    todo = [d for d in docs if ART + d["download_link"] not in have and d["download_link"].endswith(".html")]
    from concurrent.futures import ThreadPoolExecutor
    def fetch(d):  # 3 polite parallel downloads
        try:
            return d, text_of(d["download_link"])
        except Exception as e:
            print("skip", d["download_link"], e); return d, None
    new = 0
    with ThreadPoolExecutor(3) as ex:
        results = list(ex.map(fetch, todo))
    for d, t in results:
        url = ART + d["download_link"]
        if t is None:
            continue
        holder, share, isin, crossed, now, before, reason = parse(t)
        chg = f"{float(now) - float(before):+.2f}" if now and before else ""
        have[url] = dict(published=d["publication_date"][:10], issuer=d["company"].strip(" ;"), isin=isin,
                         holder=holder[:120], shareholder=share[:120], crossed_on=crossed, pct_now=now,
                         pct_before=before, change=chg, url=url, reason=reason)
        new += 1
    rows = sorted(have.values(), key=lambda r: (r["published"], r["issuer"]))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    parsed = sum(1 for r in rows if r["holder"] and r["pct_now"])
    print(f"Found {len(docs)} notices, {new} new. File now has {len(rows)} ({parsed} fully parsed).")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
