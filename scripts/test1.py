"""First test: £1,000 in every bullish London pick from batch vox-exchange-02, held to today.

Entry: close on the first trading day after the episode. Return uses adjusted closes
(dividends included) where Yahoo has the history; delisted companies use data/exits.csv.
Costs: 3% in and 3% out (RULES.md). Cash from takeovers is held at 0%.
Benchmark: the same £1,000 on the same day in the FTSE AIM All-Share (^FTAI) and
FTSE All-Share (^FTAS) price indices (no dividends, so slightly flattering to us).
"""
import csv, statistics as st
from pathlib import Path
R = Path(__file__).resolve().parent.parent
COST = 0.97 * 0.97

def series(sym):
    p = R / "data" / "prices" / f"{sym.replace('^','_')}.csv"
    return [(r["date"], float(r["close"]), float(r["adjclose"])) for r in csv.DictReader(p.open())]

def after(s, d):
    return next(x for x in s if x[0] > d)

picks = [  # company, yahoo symbol (None = use exits.csv), episode date, speaker, strict (owns or top pick)
 ("Augean",None,"2020-08-18","Staveley",1),("Pressure Technologies","CSC.L","2020-08-18","Hulse",1),
 ("Van Elle",None,"2020-08-18","Staveley",1),("Fulcrum Utility Services",None,"2020-08-18","Hulse",1),
 ("Flowtech Fluidpower","FLO.L","2020-08-18","Staveley",1),("ULS Technology (Smoove)",None,"2020-08-18","Staveley",1),
 ("Avacta","AVCT.L","2020-08-28","G Williams",1),("Kape Technologies",None,"2020-08-28","G Williams",1),
 ("Kromek","KMK.L","2020-08-28","G Williams",1),("Corero","CNS.L","2020-08-28","G Williams",1),
 ("Simec Atlantis Energy",None,"2020-08-28","G Williams",1),("AO World","AO.L","2020-08-28","G Williams",1),
 ("Prudential","PRU.L","2020-09-08","Gilbert",1),("JD Sports","JD.L","2020-09-08","Gilbert",1),
 ("Unilever","ULVR.L","2020-09-08","Gilbert",1),("Dunelm","DNLM.L","2020-09-08","Gilbert",1),
 ("AstraZeneca","AZN.L","2020-09-08","Gilbert",1),
 ("Bonhill Group",None,"2020-12-01","Staveley",1),("Centaur Media",None,"2020-12-01","Staveley",1),
 ("Northbridge Industrial (Crestchic)",None,"2020-12-01","Hulse",1),("Infrastrata (Harland & Wolff)",None,"2020-12-01","Staveley",1),
 ("RPS Group",None,"2020-12-01","Staveley",1),("Ted Baker",None,"2020-12-01","Staveley",1),
 ("Venture Life","VLG.L","2020-12-18","MacKenzie",1),("Digitalbox","DBOX.L","2020-12-18","MacKenzie",1),
 ("EKF Diagnostics","EKF.L","2020-12-18","MacKenzie",1),("Volex","VLX.L","2020-12-18","MacKenzie",1),
 ("DX Group",None,"2020-12-18","MacKenzie",1),("FireAngel Safety Technology",None,"2020-12-18","MacKenzie",1),
 ("Wizz Air","WIZZ.L","2021-01-05","McLean",1),("Ryanair (Dublin, EUR)","RYA.IR","2021-01-05","McLean",1),
 ("Ocado","OCDO.L","2021-01-05","McLean",1),("Ceres Power","CWR.L","2021-01-05","McLean",1),
 ("Taylor Wimpey","TW.L","2021-01-05","McLean",0),("Barratt (now Barratt Redrow)","BTRW.L","2021-01-05","McLean",0),
]
exits = {r["company"]: r for r in csv.DictReader((R / "data" / "exits.csv").open())}
aim, fta = series("^FTAI"), series("^FTAS")
out = []
for name, sym, d, who, strict in picks:
    if sym:
        s = series(sym); e = after(s, d); last = s[-1]
        mult, note, entry, exitp = last[2] / e[2], "priced (Yahoo, dividends in)", e[1], last[1]
    else:
        x = exits[name]; entry, exitp = float(x["entry_price_p"]), float(x["exit_price_p"])
        mult, note = exitp / entry, f"left market {x['exit_date']} ({x['confidence']})"
    val = 1000 * COST * mult
    b = lambda ser: 1000 * COST * ser[-1][1] / after(ser, d)[1]
    out.append(dict(company=name, speaker=who, date=d, entry_p=round(entry, 2), now_or_exit_p=round(exitp, 2),
                    value_now=round(val), aim_benchmark=round(b(aim)), allshare_benchmark=round(b(fta)), strict=strict, note=note))
(R / "results").mkdir(exist_ok=True)
with (R / "results" / "test1-vox-exchange-02.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=out[0].keys()); w.writeheader(); w.writerows(out)
for r in sorted(out, key=lambda r: -r["value_now"]):
    print(f"{r['company'][:30]:30} {r['speaker']:11} £{r['value_now']:>6,}  {r['note']}")
def summary(rows, label):
    n = len(rows); tot = sum(r["value_now"] for r in rows)
    print(f"\n{label}: {n} bets, £{n*1000:,} in -> £{tot:,} now ({(tot/(n*1000)-1)*100:+.0f}%)"
          f" | AIM index same bets £{sum(r['aim_benchmark'] for r in rows):,} | FTSE All-Share £{sum(r['allshare_benchmark'] for r in rows):,}"
          f" | median bet £{st.median(r['value_now'] for r in rows):,.0f} | winners {sum(r['value_now']>1000 for r in rows)}/{n}")
    best = max(rows, key=lambda r: r["value_now"])
    print(f"   without best pick ({best['company']}): £{tot-best['value_now']:,} from £{(n-1)*1000:,}")
summary(out, "ALL bullish London picks")
summary([r for r in out if r["strict"]], "STRICT rules (owns it or top pick)")
for who in sorted({r["speaker"] for r in out}):
    rs = [r for r in out if r["speaker"] == who]
    print(f"   {who:11} {len(rs):2} bets -> £{sum(r['value_now'] for r in rs):,}")
