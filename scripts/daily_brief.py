"""What happened yesterday: masters' stake changes, director buying, bid news, takeover-watch companies.

Usage: python3 scripts/daily_brief.py [--date 2026-12-22] [--watch "TRI,LSL,SRB"]
--date defaults to yesterday (UK). Covers notices published that day (a Monday brief also covers the weekend).
--watch: tickers to check by name; that section is printed only, never saved (keep holdings out of the public repo).
Writes results/daily-<date>.md (without the watch section). Personal research, not investment advice.
"""
import argparse, csv, datetime as dt, re, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from takeover_study import norm

R = Path(__file__).resolve().parent.parent

def load(p):
    p = R / p
    return list(csv.DictReader(p.open(encoding="utf-8"))) if p.exists() else []

def f(s):
    try: return float(s)
    except (TypeError, ValueError): return None

def link(r):
    return f" ([notice]({r['url']}))" if r.get("url") else ""

def doubt(d, aim):
    """Sense checks on a director deal: reasons to open the notice before believing the number."""
    p, v, n = f(d.get("price_gbp")), f(d.get("value_gbp")), f(d.get("volume"))
    why = []
    if p and p > 50 and d["isin"] in aim: why.append(f"£{p:,.2f} a share is high for AIM: pence read as pounds?")
    if v and v >= 1_000_000: why.append("over £1m")
    if n is not None and 0 < n < 10: why.append(f"only {n:g} shares: price and volume swapped?")
    return why

def main():
    ap = argparse.ArgumentParser()
    uk_today = dt.datetime.now(dt.timezone.utc).astimezone().date()
    try:
        from zoneinfo import ZoneInfo
        uk_today = dt.datetime.now(ZoneInfo("Europe/London")).date()
    except Exception:
        pass
    ap.add_argument("--date", default=(uk_today - dt.timedelta(days=1)).isoformat())
    ap.add_argument("--watch", default="")
    a = ap.parse_args()
    day = dt.date.fromisoformat(a.date)
    lo = day - dt.timedelta(days=2) if day.weekday() == 0 else day  # Monday: include the weekend
    days = {(lo + dt.timedelta(days=i)).isoformat() for i in range((day - lo).days + 1)}
    on = lambda r: r["published"][:10] in days

    masters = [(re.compile(m["match_words"], re.I), m.get("name") or list(m.values())[0], m["tier"])
               for m in load("data/masters.csv") if m["tier"] != "C"]
    def master(h):
        return next((n.split(" (")[0] for rx, n, t in masters if rx.search(h)), None)
    aim = {r["isin"] for r in load("data/aim_companies.csv")}
    watch_rows = {r["company"]: r for r in load("results/takeover-watch.csv")}

    hold = [h for h in load("data/rns/holdings.csv") if on(h)]
    dirs_all = load("data/rns/directors.csv")
    dirs = [d for d in dirs_all if on(d)]
    bids = [b for b in load("data/rns/bids.csv") if on(b)]

    L = [f"# What happened {lo.isoformat() if lo != day else ''}{' to ' if lo != day else ''}{day.isoformat()}", ""]
    # 1. masters
    mm = []
    for h in hold:
        n = master(h["holder"])
        if not n: continue
        now, bef = f(h["pct_now"]), f(h["pct_before"])
        if now is None or h.get("reason") == "passive": continue   # share count changed, nobody traded
        move = "NEW stake" if bef is None else ("ADDING" if now > bef else ("CUTTING" if now < bef else "same"))
        chk = " ⚠ check: stake over 100%?" if now > 100 else (" ⚠ check: moved over 25 points" if bef is not None and abs(now - bef) > 25 else "")
        mm.append(f"- **{n}** {move}: {h['issuer']} {'' if bef is None else f'{bef:g}% -> '}{now:g}%"
                  f"{' (AIM)' if h['isin'] in aim else ''}{chk}{link(h)}")
    L += [f"## Masters' stake changes ({len(mm)})", ""] + (mm or ["- none"]) + [""]
    # 2. directors buying (own money, £10k+), and clusters over the last 30 days
    since = (day - dt.timedelta(days=30)).isoformat()
    recent = defaultdict(lambda: {"buy": set(), "sell": set()})
    for d in dirs_all:
        if since <= d["published"][:10] <= day.isoformat() and d["action"] in ("buy", "sell"):
            recent[norm(d["issuer"])][d["action"]].add(d["person"])
    db = []
    for d in dirs:
        v = f(d["value_gbp"])
        if d["action"] == "buy" and v and 10_000 <= v < 5_000_000:
            c = recent[norm(d["issuer"])]
            tag = f" — {len(c['buy'])} directors bought in 30 days" if len(c["buy"]) >= 2 and not c["sell"] else ""
            chk = "".join(f" ⚠ check: {w}" for w in doubt(d, aim))
            db.append(f"- {d['issuer']}{' (AIM)' if d['isin'] in aim else ''}: {d['person'] or 'a director'} ({d['role'][:30]}) bought £{v:,.0f}{tag}{chk}{link(d)}")
    ds = [f"- {d['issuer']}{' (AIM)' if d['isin'] in aim else ''}: {d['person'] or 'a director'} sold £{f(d['value_gbp']):,.0f}"
          + "".join(f" ⚠ check: {w}" for w in doubt(d, aim)) + link(d)
          for d in dirs if d["action"] == "sell" and f(d["value_gbp"]) and f(d["value_gbp"]) >= 100_000]
    L += [f"## Directors buying £10k+ ({len(db)})", ""] + (db or ["- none"]) + [""]
    L += [f"## Directors selling £100k+ ({len(ds)})", ""] + (ds or ["- none"]) + [""]
    # 3. bid news
    bn = [f"- {b['company']}: {b['type']} — {b['headline'][:90]}{link(b)}" for b in bids]
    L += [f"## Takeover news ({len(bn)})", ""] + (bn or ["- none"]) + [""]
    # 4. sitting ducks with news
    tw = sorted({h["issuer"] for h in hold + dirs if norm(h["issuer"]) in watch_rows})
    L += ["## Takeover-watch companies with notices", ""] + ([f"- {x}: {watch_rows[norm(x)]['patterns']}" for x in tw] or ["- none"])
    L += ["", "Each item links to the original notice. ⚠ marks a number that failed a sense check: open the notice before relying on it.",
          "", "Personal research, not investment advice."]
    (R / "results" / f"daily-{day.isoformat()}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    # 5. private watch list: printed only
    if a.watch:
        shares = {r["tidm"]: r["issuer"] for r in load("data/lse/shares.csv")}
        print("\n## Your holdings (not saved)\n")
        since90 = (day - dt.timedelta(days=90)).isoformat()
        for tk in [t.strip().upper() for t in a.watch.split(",") if t.strip()]:
            c = norm(shares.get(tk, tk))
            today_items = [f"{h['holder'][:35]} {h['pct_before'] or '<3'}->{h['pct_now']}%"
                           f"{' (passive: share count changed)' if h.get('reason') == 'passive' else ''}{link(h)}"
                           for h in hold if norm(h["issuer"]) == c]
            today_items += [f"director {d['action']} £{f(d['value_gbp']) or 0:,.0f}"
                            + "".join(f" ⚠ check: {w}" for w in doubt(d, aim)) + link(d) for d in dirs
                            if norm(d["issuer"]) == c and d["action"] in ("buy", "sell")]
            today_items += [f"BID NEWS: {b['headline'][:60]}{link(b)}" for b in bids if norm(b["company"]) == c]
            if today_items:
                print(f"- {tk}: " + "; ".join(today_items))
        print("- (holdings not listed had no notices)")

if __name__ == "__main__":
    main()
