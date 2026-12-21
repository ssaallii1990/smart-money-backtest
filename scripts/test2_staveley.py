"""Test 2: Richard Staveley's picks from about 3 years ago (batch staveley-01), held to today.

Episode dates are estimates (see results note): "Fund Manager Series: Richard Staveley of
Rockwood Strategic" = March 2023 (Vox article date); "Q&A with fund manager Richard Staveley"
undated, run at two ends of the plausible window (Sep 2023 and Feb 2024).
Costs 3% in and out. Compared with AIM All-Share, FTSE All-Share and his own fund (RKW.L).
"""
import csv
from pathlib import Path
R = Path(__file__).resolve().parent.parent
COST = 0.97 * 0.97
def series(sym):
    return [(r["date"], float(r["close"]), float(r["adjclose"])) for r in csv.DictReader((R/"data"/"prices"/f"{sym.replace('^','_')}.csv").open())]
def after(s, d): return next(x for x in s if x[0] > d)
def ret(sym, d, total=True):
    s = series(sym); e = after(s, d); i = 2 if total else 1
    return s[-1][i] / e[i]
# fixed outcomes for companies no longer listed: (entry price p or None if total loss, exit p, note)
fixed = {"City Pub Group": (83.6, 145.0, "Young's takeover Mar 2024: 108.75p cash + Young's shares (~145p implied); entry ~83.6p buyback 2 Mar 2023"),
         "Argentex": (None, 0, "administration Jul 2025, shareholders wiped out"),
         "Hostmore": (None, 0, "administration 2023, shareholders wiped out")}
episodes = {
 "FMS Mar 2023": (["2023-03-31"], [("City Pub Group", None), ("Funding Circle", "FCH.L")]),
 "Q&A late 2023": (["2023-09-01", "2024-02-05"], [("Capita","CPI.L"),("Filtronic","FTC.L"),("Trifast","TRI.L"),
                   ("RM","RM.L"),("Funding Circle","FCH.L"),("Argentex",None),("Hostmore",None)]),
}
rows = []
for ep, (dates, picks) in episodes.items():
    for d in dates:
        for name, sym in picks:
            m = ret(sym, d) if sym else (fixed[name][1] / fixed[name][0] if fixed[name][0] else 0)
            rows.append(dict(episode=ep, assumed_date=d, company=name, value=round(1000*COST*m),
                aim=round(1000*COST*ret("^FTAI", d, False)), ftse=round(1000*COST*ret("^FTAS", d, False)),
                fund=round(1000*COST*ret("RKW.L", d))))
with (R/"results"/"test2-staveley.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
for scen in ("2023-09-01", "2024-02-05"):
    rs = [r for r in rows if r["assumed_date"] in ("2023-03-31", scen)]
    print(f"\nScenario: Q&A dated {scen}")
    for r in rs: print(f"  {r['assumed_date']} {r['company']:15} £{r['value']:>6,}")
    n=len(rs); print(f"  TOTAL {n} bets £{n*1000:,} -> picks £{sum(r['value'] for r in rs):,} | AIM £{sum(r['aim'] for r in rs):,}"
          f" | FTSE £{sum(r['ftse'] for r in rs):,} | his fund RKW £{sum(r['fund'] for r in rs):,} | winners {sum(r['value']>1000 for r in rs)}/{n}")
