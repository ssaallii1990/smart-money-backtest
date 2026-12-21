"""Official London Stock Exchange lists: which companies are on AIM, how big they are, and who left.

Usage: python3 scripts/lse_lists.py [--from-year 2020]
Downloads (into data/lse/raw/, git-ignored) the LSE's public "Instrument list" and monthly
"Issuer list" archives from docs.londonstockexchange.com, then writes:
  data/lse/shares.csv      every listed share now: tidm, issuer, isin, market, sector, country
  data/aim_companies.csv   the AIM ones (isin, tidm, issuer) - signals.py uses this as the AIM filter
  data/lse/monthly.csv     month, company, market, mcap_m (company value in £m), sector, country
  data/lse/leavers.csv     companies that dropped off the list: last month seen, market, last value
Leaving the list can mean a takeover, a move abroad, a reverse takeover or going bust: the list
doesn't say which. Source: London Stock Exchange reports (public).
"""
import argparse, csv, datetime as dt, json, re, urllib.request, zipfile
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent.parent
RAW = R / "data" / "lse" / "raw"
BASE = "https://docs.londonstockexchange.com/reports/"
UA = {"User-Agent": "smart-money-backtest research script"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

def get_json(path):
    return json.load(urllib.request.urlopen(urllib.request.Request(BASE + path, headers=UA), timeout=60))["Data"]

def download(url):
    f = RAW / urllib.parse.unquote(url.rsplit("/", 1)[1])
    if not f.exists() or url.endswith(("Issuer%20list.xlsx", "Instrument%20list.xlsx", "archive%202026.zip")):
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read())
    return f

def rows_after_header(ws, first):
    head = None
    for row in ws.iter_rows(values_only=True):
        cells = [str(c).strip() if c is not None else "" for c in row]
        if head is None:
            if first in cells:
                head = cells
            continue
        if any(cells):
            yield dict(zip(head, cells))

def clean(name):
    return re.sub(r"\s+", " ", name.upper().replace("P.L.C.", "PLC")).strip()

def main():
    import openpyxl, urllib.parse, warnings
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(); ap.add_argument("--from-year", type=int, default=2020); a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    links = [d["downloadLink"] for d in get_json("instruments/latest.json") + get_json("issuers/latest.json")]
    links += [d["downloadLink"] for d in get_json("issuers/historic.json")
              if int(re.search(r"(\d{4})", d["fileName"]).group(1)) >= a.from_year]
    files = [download(u) for u in links]
    # 1. Shares listed now, with ISIN and market
    inst = next(f for f in files if f.name == "Instrument list.xlsx")
    wb = openpyxl.load_workbook(inst, read_only=True)
    shares = []
    for sheet in ("1.1 Shares", "1.2 Depository Receipts"):
        for r in rows_after_header(wb[sheet], "TIDM"):
            if r.get("ISIN"):
                shares.append(dict(tidm=r["TIDM"], issuer=r["Issuer Name"], isin=r["ISIN"], market=r["LSE Market"],
                                   sector=r.get("ICB Industry", ""), country=r.get("Country of Incorporation", "")))
    write(R / "data" / "lse" / "shares.csv", shares)
    write(R / "data" / "aim_companies.csv", [dict(isin=s["isin"], tidm=s["tidm"], issuer=s["issuer"])
                                             for s in shares if s["market"].strip() == "AIM"])
    # 2. Monthly company lists with market value (each sheet's own "As at <date>" line gives the month)
    monthly = []
    def read_book(xl):
        wbm = openpyxl.load_workbook(xl, read_only=True)
        for ws in wbm.worksheets:
            month = None
            for row in ws.iter_rows(max_row=8, values_only=True):
                for c in row:
                    m = re.search(r"As at (\d{1,2}) (\w+) (\d{4})", str(c or ""))
                    if m:
                        month = f"{m.group(3)}-{MONTHS[m.group(2)[:3].lower()]:02d}"
            if not month:
                continue
            for r in rows_after_header(ws, "Company Name"):
                cap = next((v for k, v in r.items() if "Market Cap" in k), "")
                if r.get("Company Name"):
                    monthly.append(dict(month=month, company=clean(r["Company Name"]),
                                        market=r.get("Market", "").strip(), mcap_m=cap,
                                        sector=r.get("ICB Industry", "").strip(),
                                        country=r.get("Country of Incorporation", "")))
    for f in sorted(files):
        if f.suffix == ".zip":
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith(".xlsx"):
                        z.extract(n, RAW); read_book(RAW / n)
        elif f.name == "Issuer list.xlsx":
            read_book(f)
    monthly = list({(r["month"], r["company"]): r for r in monthly}.values())
    monthly.sort(key=lambda r: (r["month"], r["company"]))
    write(R / "data" / "lse" / "monthly.csv", monthly)
    # 3. Leavers: seen in a month, absent from the last month we have
    last = max(r["month"] for r in monthly)
    seen = defaultdict(list)
    for r in monthly:
        seen[r["company"]].append(r)
    leavers = []
    for name, rs in seen.items():
        end = rs[-1]
        if end["month"] < last:
            leavers.append(dict(company=name, last_month=end["month"], market=end["market"], last_mcap_m=end["mcap_m"],
                                first_month=rs[0]["month"], sector=end["sector"]))
    leavers.sort(key=lambda r: (r["last_month"], r["company"]))
    write(R / "data" / "lse" / "leavers.csv", leavers)
    print(f"{len(shares)} shares listed now ({sum(s['market'].strip()=='AIM' for s in shares)} on AIM); "
          f"{len(monthly)} company-months {monthly[0]['month']} to {last}; {len(leavers)} companies left the list.")

def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_MINIMAL); w.writeheader(); w.writerows(rows)

if __name__ == "__main__":
    main()
