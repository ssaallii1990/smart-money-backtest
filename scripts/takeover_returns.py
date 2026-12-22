"""Would buying the takeover-pattern companies have made money? (Not just: did a bid come?)

Usage: python3 scripts/takeover_returns.py [--from 2022-06-30] [--to 2023-09-30]
At each quarter-end T, put £1,000 into every AIM company in a group (patterns from
takeover_study.py, using only notices up to T) and hold 12 months; 3% cost in and out.
Price: Yahoo adjusted close when Yahoo still lists the share. Otherwise (taken over, delisted,
bust) the change in company value from the LSE monthly lists, up to the month it left the
market: a company bought out at 40p was worth about 40p a share in its last month, a company
that went bust was worth next to nothing. Company values stop after Dec 2024, so after 2023 only shares
with a Yahoo price count (for ones that left the market, the last traded price). Value changes also count new shares issued, which flatters a little.
Writes results/takeover-returns.md. Personal research, not investment advice.
"""
import argparse, bisect, csv, datetime as dt, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import takeover_study as t, fair_test as ft

R = Path(__file__).resolve().parent.parent
GROUPS = {
    "all AIM companies": lambda f: True,
    "a master adding": lambda f: f["master adding in last year"],
    "a master adding + worth £50m-£250m": lambda f: f["master adding in last year"] and f["worth £50m-£250m"],
    "a master adding + worth over £250m": lambda f: f["master adding in last year"] and f["worth over £250m"],
    "a master holding 10%+": lambda f: f["master with 10%+"],
    "3+ holders of 10%+": lambda f: f["3+ holders of 10%+"],
    "3+ holders of 10%+ + worth £50m-£250m": lambda f: f["3+ holders of 10%+"] and f["worth £50m-£250m"],
    "holder with 25%+": lambda f: f["holder with 25%+"],
}

def add_months(month, n):
    y, m = int(month[:4]), int(month[5:7]) + n
    return f"{y + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}"

LAST_CAP = "2024-12"  # the LSE stopped publishing company values after this month

def exit_value(c, mon, end, cap0, bid, months, offers):
    """Return from company values for a share with no price left.
    Up to Dec 2024: value in the last month the company was listed (within the 12 months).
    After that, only for companies that left the market: if a bid was announced by Dec 2024,
    the share price had already jumped towards the offer, so lock in the last value after the bid;
    otherwise the offer value from the takeover announcement if we have it. Else unknown."""
    last, left_in = None, None
    for k in range(1, 13):
        mm = add_months(mon, k)
        if mm > end[:7]:
            break
        if c in months.get(mm, {}):
            if mm <= LAST_CAP and months[mm][c][1]:
                last = (mm, months[mm][c][1])
        elif mm in months:
            left_in = mm; break  # first month it was no longer listed
    if end[:7] <= LAST_CAP or (left_in and left_in <= add_months(LAST_CAP, 1)):
        return (last[1] / cap0 - 1, "value") if last else (None, "")
    if not left_in:
        # Still listed at the end, but Yahoo has no price (it deletes companies taken over later).
        # If a bid was announced before the end, the price had jumped towards the offer: use it.
        if bid and bid <= end:
            if bid[:7] <= LAST_CAP and last and last[0] >= bid[:7]:
                return last[1] / cap0 - 1, "locked after bid"
            if c in offers:
                return offers[c] / cap0 - 1, "offer value"
            return None, "bid before end, no offer value"
        return None, "still listed, no price"
    if bid and bid[:7] <= LAST_CAP and last and last[0] >= bid[:7]:
        return last[1] / cap0 - 1, "locked after bid"
    if c in offers:
        return offers[c] / cap0 - 1, "offer value"
    return None, "left, no exit value (bid)" if bid else "left, no exit value (no bid: bust or moved)"

def last_price(sym, T, end, c, months):
    """For a share that stopped trading before `end` because the company left the market
    (taken over, delisted, bust): return to its last traded price."""
    sr = ft.series(sym)
    if not sr:
        return None
    ds, ps = sr
    i = bisect.bisect_right(ds, T)
    if i >= len(ds) or ds[-1] >= end or ps[i] <= 0 or len(ds) - i < 5:
        return None
    gone = add_months(ds[-1][:7], 2)
    if gone > max(months) or c in months.get(gone, {}):
        return None  # still listed: price history is just short, skip
    return ps[-1] / ps[i] - 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="lo", default="2022-06-30")
    ap.add_argument("--to", dest="hi", default="2023-09-30")
    a = ap.parse_args()
    ms, hold, dirs, bids, months = t.build()
    offers = {}
    ovf = R / "data" / "rns" / "offer_values.csv"
    if ovf.exists():
        offers = {r["company"]: float(r["value_m"]) for r in csv.DictReader(ovf.open(encoding="utf-8"))}
    missing = {}
    isin_of = {}
    for h in csv.DictReader((R / "data" / "rns" / "holdings.csv").open(encoding="utf-8")):
        if h["isin"]:
            isin_of.setdefault(t.norm(h["issuer"]), h["isin"])
    sym = ft.lookup(set(isin_of.values()))
    by_name = {}  # still-listed companies: official ticker by name (LSE share list)
    for x in csv.DictReader((R / "data" / "lse" / "shares.csv").open(encoding="utf-8")):
        by_name.setdefault(t.norm(x["issuer"]), x["tidm"].rstrip(".") + ".L")
    ft.series("^FTAI")
    res = {g: [] for g in GROUPS}
    rows = []
    for T in t.quarter_ends(a.lo, a.hi):
        mon = T[:7]
        end = (dt.date.fromisoformat(T) + dt.timedelta(days=365)).isoformat()
        ix = ft.ret("^FTAI", T, 365)
        for c, (market, cap0) in months[mon].items():
            if market != "AIM":
                continue
            b = bids.get(c)
            if b and b <= T:
                continue
            f = t.features(c, T, ms, hold, dirs, cap0)
            r, how = None, ""
            s = sym.get(isin_of.get(c, "")) or by_name.get(c)
            if s:
                r = ft.ret(s, T, 365); how = "price"
                if r is None:
                    r = last_price(s, T, end, c, months); how = "last price"
            if r is None and cap0:
                r, how = exit_value(c, mon, end, cap0, b, months, offers)
            if r is not None and r > 9:
                r, how = None, "suspect price data (over 10x in a year)"
            if r is None or ix is None:
                if how:
                    missing[how] = missing.get(how, 0) + 1
                    if f["master adding in last year"]:
                        missing["  of which a master adding: " + how] = missing.get("  of which a master adding: " + how, 0) + 1
                continue
            bet = (1 - ft.COST) * (1 + r) * (1 - ft.COST)
            got_bid = bool(b and T < b <= end)
            for g, fn in GROUPS.items():
                if fn(f):
                    res[g].append((bet, 1 + ix, got_bid, how))
            rows.append(dict(T=T, company=c, bet=f"{bet:.4f}", index=f"{1+ix:.4f}", bid=int(got_bid), how=how,
                             groups="|".join(g for g, fn in GROUPS.items() if fn(f))))
    lines = [f"# Would buying them have made money? ({dt.date.today()})", "",
             f"£1,000 in every AIM company in the group at each quarter-end, {a.lo} to {a.hi}, held 12 months, "
             f"3% cost in and out. Includes companies that were later taken over or went bust.", "",
             "| Group | Bets | Average | Median | AIM index (same days) | Beat index | Lost over half | Bid came |",
             "|---|---|---|---|---|---|---|---|"]
    for g, v in res.items():
        if not v:
            continue
        bets = [x[0] for x in v]
        lines.append(f"| {g} | {len(v):,} | £{st.mean(bets)*1000:,.0f} | £{st.median(bets)*1000:,.0f} | "
                     f"£{st.mean(x[1] for x in v)*1000:,.0f} | {sum(x[0] > x[1] for x in v)/len(v):.0%} | "
                     f"{sum(b < 0.5 for b in bets)/len(v):.0%} | {sum(x[2] for x in v)/len(v):.0%} |")
    for k in ("locked after bid", "offer value"):
        lines.append(f"{sum(x[3] == k for x in res['all AIM companies'])} bets used: {k} "
                     f"({sum(x[3] == k for x in res['a master adding'])} of them a master adding).")
    for k, n in missing.items():
        lines.append(f"Left out ({k}): {n} bets.")
    n_val = sum(x[3] == "value" for x in res["all AIM companies"])
    n_last = sum(x[3] == "last price" for x in res["all AIM companies"])
    lines += ["", f"{n_last} bets used the last traded price of a company that left the market. {n_val} of {len(res['all AIM companies'])} bets used company value (no share price left). "
              "Dividends are left out of those. The same company counts once per quarter it qualifies, so bets overlap. "
              "Personal research, not investment advice."]
    with (R / "results" / f"takeover-bets-{a.lo[:4]}.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (R / "results" / "takeover-returns.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
