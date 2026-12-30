"""Which notice patterns come before takeover bids on AIM? And which companies show them today?

Usage: python3 scripts/takeover_study.py [--from 2022-12-31] [--to 2025-12-31]
Needs: data/rns/holdings.csv, data/rns/directors.csv, data/rns/bid_targets.csv, data/lse/monthly.csv,
       data/masters.csv (run lse_lists.py and rns_bids.py first).
1. STUDY: at every quarter-end T, every company on AIM that month. Features from notices up to T.
   Outcome: did the company announce a possible offer or a scheme in the 12 months after T?
   For each feature: how often a bid followed, against the base rate for all AIM companies.
2. TODAY: the same features for AIM companies now, ranked by how many of the strong ones they show.
Writes results/takeover-study.md and results/takeover-watch.csv.
A pattern that came before bids in the past is a clue, not a forecast. Personal research, not advice.
"""
import argparse, bisect, csv, datetime as dt, re
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent.parent

def norm(n):
    n = n.upper().replace("P.L.C.", "PLC").replace("PUBLIC LIMITED COMPANY", "PLC")
    n = re.sub(r"[^A-Z0-9 ]", " ", n)
    n = re.sub(r"\b(PLC|LIMITED|LTD|GROUP|HOLDINGS|THE)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()

def load(p):
    return list(csv.DictReader(p.open(encoding="utf-8")))

def fnum(s):
    try: return float(s)
    except (TypeError, ValueError): return None

def quarter_ends(lo, hi):
    return [f"{y}-{md}" for y in range(int(lo[:4]), int(hi[:4]) + 1)
            for md in ("03-31", "06-30", "09-30", "12-31") if lo <= f"{y}-{md}" <= hi]

def build():
    ms = [(re.compile(m["match_words"], re.I), m["tier"]) for m in load(R / "data" / "masters.csv")]
    hold = defaultdict(list)  # company -> [(date, holder, now, before)]
    for h in load(R / "data" / "rns" / "holdings.csv"):
        now = fnum(h["pct_now"])
        if now is not None and h["holder"]:
            before = now if h.get("reason") == "passive" else fnum(h["pct_before"])   # passive: not adding
            hold[norm(h["issuer"])].append((h["published"], h["holder"].lower()[:60], now, before))
    for v in hold.values():
        v.sort(key=lambda x: x[0])
    dirs = defaultdict(list)
    for d in load(R / "data" / "rns" / "directors.csv"):
        if d["action"] in ("buy", "sell"):
            dirs[norm(d["issuer"])].append((d["published"], d["action"]))
    bids = {}
    for b in load(R / "data" / "rns" / "bid_targets.csv"):
        if "OFD" in b["codes"] or "SOA" in b["codes"]:
            bids[norm(b["company"])] = b["first_seen"]
    months = defaultdict(dict)  # month -> company -> (market, mcap)
    last_cap = {}  # carry each company's last published value forward (the LSE stopped after Dec 2024)
    for r in sorted(load(R / "data" / "lse" / "monthly.csv"), key=lambda r: r["month"]):
        c, cap = norm(r["company"]), fnum(r["mcap_m"])
        if cap is not None: last_cap[c] = cap
        months[r["month"]][c] = (r["market"], cap if cap is not None else last_cap.get(c))
    return ms, hold, dirs, bids, months

def master_tier(holder, ms):
    for rx, t in ms:
        if rx.search(holder):
            return t

def features(c, T, ms, hold, dirs, mcap):
    """Feature flags for company c using only notices published up to T."""
    yr = (dt.date.fromisoformat(T) - dt.timedelta(days=365)).isoformat()
    stake = {}  # latest known stake per holder up to T
    ups, big_up, master_up = set(), False, False
    for d, holder, now, before in hold.get(c, []):  # sorted by date in build()
        if d > T:
            break
        stake[holder] = now
        if d > yr and (before is None or now > before):
            ups.add(holder)
            if now >= 10: big_up = True
            if master_tier(holder, ms) in ("A", "B", "watch"): master_up = True
    top = max(stake.values(), default=0)
    big_holders = sum(1 for v in stake.values() if v >= 10)
    masters_10 = any(v >= 10 and master_tier(h, ms) in ("A", "B", "watch") for h, v in stake.items())
    dbuy = sum(1 for d, a in dirs.get(c, []) if yr < d <= T and a == "buy")
    dsell = sum(1 for d, a in dirs.get(c, []) if yr < d <= T and a == "sell")
    f = {
        "holder with 25%+": top >= 25,
        "holder with 10-25%": 10 <= top < 25,
        "3+ holders of 10%+": big_holders >= 3,
        "master with 10%+": masters_10,
        "a holder rose to 10%+ in last year": big_up,
        "2+ holders adding in last year": len(ups) >= 2,
        "3+ holders adding in last year": len(ups) >= 3,
        "master adding in last year": master_up,
        "directors buying, none selling": dbuy > 0 and dsell == 0,
        "worth under £50m": mcap is not None and mcap < 50,
        "worth £50m-£250m": mcap is not None and 50 <= mcap < 250,
        "worth over £250m": mcap is not None and mcap >= 250,
    }
    return f

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="lo", default="2022-12-31")
    ap.add_argument("--to", dest="hi", default="2025-12-31")
    a = ap.parse_args()
    ms, hold, dirs, bids, months = build()
    last_month = max(months)
    stats = defaultdict(lambda: [0, 0])  # feature -> [company-quarters, followed by bid]
    base = [0, 0]
    pair = defaultdict(lambda: [0, 0])
    for T in quarter_ends(a.lo, a.hi):
        mon = T[:7] if T[:7] in months else max(m for m in months if m <= T[:7])
        end = (dt.date.fromisoformat(T) + dt.timedelta(days=365)).isoformat()
        for c, (market, mcap) in months[mon].items():
            if market != "AIM":
                continue
            b = bids.get(c)
            if b and b <= T:
                continue  # already in a bid
            hit = 1 if b and T < b <= end else 0
            base[0] += 1; base[1] += hit
            f = features(c, T, ms, hold, dirs, mcap)
            on = [k for k, v in f.items() if v]
            for k in on:
                stats[k][0] += 1; stats[k][1] += hit
            for i in range(len(on)):
                for j in range(i + 1, len(on)):
                    pair[(on[i], on[j])][0] += 1; pair[(on[i], on[j])][1] += hit
    rate = base[1] / base[0] if base[0] else 0
    lines = [f"# Takeover study ({dt.date.today()})", "",
             f"Every AIM company at every quarter-end from {a.lo} to {a.hi}: {base[0]:,} company-quarters. "
             f"A bid (possible-offer statement or scheme) came within 12 months in {base[1]} of them: "
             f"**{rate:.1%}**, the base rate.", "",
             "| Pattern in the notices | Company-quarters | Bid within 12 months | Times the base rate |",
             "|---|---|---|---|"]
    lift = {}
    for k, (n, h) in sorted(stats.items(), key=lambda x: -(x[1][1] / x[1][0] if x[1][0] else 0)):
        if n:
            lift[k] = (h / n) / rate if rate else 0
            lines.append(f"| {k} | {n:,} | {h} ({h/n:.1%}) | {lift[k]:.1f}x |")
    lines += ["", "Strongest pairs (at least 40 company-quarters):", "",
              "| Pattern pair | Company-quarters | Bid within 12 months | Times the base rate |", "|---|---|---|---|"]
    best = sorted(((k, n, h) for k, (n, h) in pair.items() if n >= 40), key=lambda x: -x[2] / x[1])[:10]
    for (p, q), n, h in best:
        lines.append(f"| {p} + {q} | {n:,} | {h} ({h/n:.1%}) | {(h/n)/rate:.1f}x |" if rate else "")
    # TODAY
    strong = [k for k, v in lift.items() if v >= 1.5 and stats[k][1] >= 5]
    today = dt.date.today().isoformat()
    watch = []
    for c, (market, mcap) in months[last_month].items():
        if market != "AIM" or (bids.get(c) and bids[c] >= "2025-01-01"):
            continue
        f = features(c, today, ms, hold, dirs, mcap)
        on = [k for k in strong if f[k]]
        if on:
            sc = sum(lift[k] for k in on)
            watch.append(dict(company=c, signs=len(on), score=f"{sc:.1f}", patterns="; ".join(on)))
    watch.sort(key=lambda r: -float(r["score"]))
    with (R / "results" / "takeover-watch.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["company", "signs", "score", "patterns"]); w.writeheader(); w.writerows(watch)
    lines += ["", f"## Today: AIM companies showing the stronger patterns ({len(watch)})", "",
              f"Strong = at least 1.5x the base rate and at least 5 past bids. Top 25 of results/takeover-watch.csv:", "",
              "| Company | Signs | Score | Patterns |", "|---|---|---|---|"]
    for r in watch[:25]:
        lines.append(f"| {r['company'].title()} | {r['signs']} | {r['score']} | {r['patterns']} |")
    lines += ["", "Most companies on this list will NOT get a bid; the table above says how often one came in the past. "
              "Company values after Dec 2024 are the last published value (the LSE stopped publishing them). "
              "Personal research, not investment advice."]
    (R / "results" / "takeover-study.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
