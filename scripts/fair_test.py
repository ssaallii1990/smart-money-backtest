"""The fair test: pick the winners on old years, then check them on years they never saw.

Usage: python3 scripts/fair_test.py [--pick 2021-12-01:2023-12-31] [--check 2024-01-01:2025-12-31]
                                    [--hold 365] [--min-buys 6] [--top 15]
Every "buy" in data/rns/holdings.csv (a holder's stake goes up, or first crosses 3%) is a bet:
enter at the close on the first trading day after the notice, hold --hold days, 3% cost in and
3% out (RULES.md). Excess = the bet's return minus the FTSE AIM All-Share (^FTAI) over the same days.
1. PICK period: rank every holder with at least --min-buys buys by median excess return.
2. CHECK period: the top --top holders' later buys, against all holders' buys and against our
   hand-picked masters (data/masters.csv), measured the same way.
Companies Yahoo no longer lists (delisted, taken over, bust) drop out, which flatters everyone.
Results: results/fair-test.md and results/fair-test-holders.csv. Personal research, not advice.
"""
import argparse, bisect, csv, datetime as dt, json, re, statistics as st, time, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent.parent
TICK = R / "data" / "tickers.csv"
PRICES = R / "data" / "prices"
UA = {"User-Agent": "Mozilla/5.0"}
COST = 0.03
NOISE = r"\b(limited|ltd|llp|plc|inc|lp|l\.p|llc|s\.a|ag|n\.v|group|holdings?|the|co|&|and|corporation|company|nominees|management|asset|investments?|capital|partners|\(uk\)|uk)\b"

def norm(name):
    n = re.sub(r"[.,()']", " ", name.lower())
    n = re.sub(NOISE, " ", n)
    return re.sub(r"\s+", " ", n).strip()[:40]

def tickers():
    have = {r["isin"]: r["symbol"] for r in csv.DictReader(TICK.open())} if TICK.exists() else {}
    return have

def lookup(isins):
    have = tickers()
    lse = R / "data" / "lse" / "shares.csv"  # official tickers first (scripts/lse_lists.py)
    if lse.exists():
        for s in csv.DictReader(lse.open(encoding="utf-8")):
            if s["isin"] in isins and not have.get(s["isin"]):
                have[s["isin"]] = s["tidm"].rstrip(".") + ".L"
    new = [i for i in isins if i and i not in have]
    for n, i in enumerate(new):
        sym = ""
        try:
            u = f"https://query1.finance.yahoo.com/v1/finance/search?q={i}&quotesCount=3&newsCount=0"
            qs = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30)).get("quotes", [])
            ls = [q["symbol"] for q in qs if q.get("symbol", "").endswith(".L")]
            sym = ls[0] if ls else ""
        except Exception as e:
            print("lookup failed", i, e)
        have[i] = sym; time.sleep(0.4)
        if n % 50 == 49:
            print(f"  looked up {n+1}/{len(new)} ISINs"); save_tickers(have)
    save_tickers(have)
    return have

def save_tickers(have):
    with TICK.open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["isin", "symbol"]); w.writerows(sorted(have.items()))

_cache = {}
def series(sym):
    if sym in _cache:
        return _cache[sym]
    f = PRICES / f"{sym.replace('^', '_')}.csv"
    if not f.exists():
        import prices; prices.OUT.mkdir(parents=True, exist_ok=True)
        if not prices.fetch(sym):
            _cache[sym] = None; return None
        time.sleep(0.4)
    rows = [(r["date"], float(r["adjclose"])) for r in csv.DictReader(f.open()) if r["adjclose"] not in ("", "None")]
    _cache[sym] = ([d for d, _ in rows], [p for _, p in rows]) if rows else None
    return _cache[sym]

def ret(sym, day, hold):
    """Return from the close of the first trading day after `day` to the close `hold` days later."""
    s = series(sym)
    if not s:
        return None
    ds, ps = s
    i = bisect.bisect_right(ds, day)
    if i >= len(ds):
        return None
    end = (dt.date.fromisoformat(ds[i]) + dt.timedelta(days=hold)).isoformat()
    j = bisect.bisect_right(ds, end) - 1
    if end > ds[-1] or j <= i or ps[i] <= 0:
        return None
    return ps[j] / ps[i] - 1

def buys(lo, hi):
    out = []
    for h in csv.DictReader((R / "data" / "rns" / "holdings.csv").open(encoding="utf-8")):
        if not (lo <= h["published"] <= hi) or not h["pct_now"] or not h["holder"] or h.get("reason") == "passive":
            continue
        now = float(h["pct_now"]); before = float(h["pct_before"]) if h["pct_before"] else None
        if (before is None and now > 0) or (before is not None and now > before):
            out.append(h)
    return out

def score(events, sym_of, hold):
    res = defaultdict(list)  # holder -> list of (excess, bet_multiple)
    for h in events:
        sym = sym_of.get(h["isin"])
        if not sym:
            continue
        r = ret(sym, h["published"], hold); b = ret("^FTAI", h["published"], hold)
        if r is None or b is None:
            continue
        bet = (1 - COST) * (1 + r) * (1 - COST)
        res[norm(h["holder"])].append((bet - (1 + b), bet))
    return res

def summary(vals):
    ex = [e for e, _ in vals]; bet = [b for _, b in vals]
    return dict(n=len(vals), median_excess=st.median(ex) if ex else None,
                avg_bet=st.mean(bet) if bet else None, win_rate=sum(e > 0 for e in ex) / len(ex) if ex else None)

def fmt(s):
    if not s["n"]:
        return "no bets"
    return (f"{s['n']} bets, £1,000 became £{s['avg_bet']*1000:,.0f} on average, beat AIM index "
            f"{s['win_rate']:.0%} of the time, median {s['median_excess']:+.0%} vs index")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pick", default="2021-12-01:2023-12-31")
    ap.add_argument("--check", default="2024-01-01:2025-12-31")
    ap.add_argument("--hold", type=int, default=365)
    ap.add_argument("--min-buys", type=int, default=6)
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    p_lo, p_hi = a.pick.split(":"); c_lo, c_hi = a.check.split(":")
    pick_ev, check_ev = buys(p_lo, p_hi), buys(c_lo, c_hi)
    print(f"{len(pick_ev)} buys in pick period, {len(check_ev)} in check period; looking up tickers...")
    sym_of = lookup({h["isin"] for h in pick_ev + check_ev})
    series("^FTAI")
    pick, check = score(pick_ev, sym_of, a.hold), score(check_ev, sym_of, a.hold)
    ranked = sorted(((h, summary(v)) for h, v in pick.items() if len(v) >= a.min_buys),
                    key=lambda x: -x[1]["median_excess"])
    top = [h for h, _ in ranked[:a.top]]
    with (R / "results" / "fair-test-holders.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["holder", "pick_bets", "pick_median_excess", "pick_avg_bet", "pick_win_rate",
                                       "check_bets", "check_median_excess", "check_avg_bet", "check_win_rate"])
        for h, s in ranked:
            c = summary(check.get(h, []))
            w.writerow([h, s["n"], f"{s['median_excess']:.3f}", f"{s['avg_bet']:.3f}", f"{s['win_rate']:.2f}",
                        c["n"], *(f"{c[k]:.3f}" if c[k] is not None else "" for k in ("median_excess", "avg_bet", "win_rate"))])
    ms = [(re.compile(m["match_words"], re.I), m["tier"]) for m in csv.DictReader((R / "data" / "masters.csv").open())]
    def tier_of(h):
        for rx, t in ms:
            if rx.search(h):
                return t
    every = [x for v in check.values() for x in v]
    top_vals = [x for h in top for x in check.get(h, [])]
    tiers = defaultdict(list)
    for h, v in check.items():
        t = tier_of(h)
        if t: tiers[t] += v
    lines = [f"# Fair test ({dt.date.today()})", "",
             f"Pick period {p_lo} to {p_hi}; check period {c_lo} to {c_hi}; each bet held {a.hold} days; "
             f"3% cost in and out; compared with the FTSE AIM All-Share index over the same days.", "",
             "## 1. Winners chosen on the pick period only", "",
             "| Holder | Bets | £1,000 became (avg) | Beat index | Then, in the check period |", "|---|---|---|---|---|"]
    for h, s in ranked[:a.top]:
        c = summary(check.get(h, []))
        later = f"£{c['avg_bet']*1000:,.0f} avg, beat index {c['win_rate']:.0%} ({c['n']} bets)" if c["n"] else "no bets"
        lines.append(f"| {h} | {s['n']} | £{s['avg_bet']*1000:,.0f} | {s['win_rate']:.0%} | {later} |")
    lines += ["", "## 2. The check period (years the ranking never saw)", "",
              f"- Top {a.top} from the pick period: {fmt(summary(top_vals))}",
              f"- Every holder's buys: {fmt(summary(every))}"]
    for t in ("A", "B", "watch", "watch-individual", "C"):
        if tiers.get(t):
            lines.append(f"- Our hand-picked tier {t} masters: {fmt(summary(tiers[t]))}")
    lines += ["", "If the top group does not beat 'every holder' in the check period, picking winners from "
              "the past does not work and the machine should not be trusted with money.", "",
              "Caveats: delisted companies are missing (this flatters results); holder names are grouped by "
              "simple name cleaning; notices arrive a few days after the trade. Personal research, not investment advice."]
    (R / "results" / "fair-test.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    import sys; sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
