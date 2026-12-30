"""The machine's scorer: where do the masters agree, and where are they leaving?

Usage: python3 scripts/signals.py [--asof 2026-12-21] [--days 90] [--all-markets]
Reads data/rns/holdings.csv, data/rns/directors.csv, data/masters.csv (and data/aim_companies.csv
when present). Writes results/signals-<asof>.csv and prints the top of the list.

For each company, over the last --days days up to --asof:
  master buying  = a master's stake went up, or it crossed 3% for the first time (weight from masters.csv)
  master selling = a master's stake went down or fell below 3%
  director buy / sell = a director spent / took out their own cash (grants, options, share plans ignored)
  score = weights of masters buying - weights of masters selling + directors buying - directors selling
          (each director counted once, at most 3 a side)
Labels:
  BUY-IDEA  2+ masters buying and none selling, or a tier-A master buying plus a director buying
  WARNING   2+ masters selling, or a master selling plus a director selling
  WATCH     anything else with score > 0
  TRIM      a master cutting its stake (an early sell signal)
  (blank)   the rest
Only publicly announced holdings are used. Personal research, not investment advice.
"""
import argparse, csv, datetime as dt, re
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent.parent
FIELDS = ["company", "isin", "aim", "label", "score", "masters_buying", "masters_selling",
          "directors_buying", "directors_selling", "director_buy_gbp", "last_notice", "evidence"]

def load(p):
    return list(csv.DictReader(p.open(encoding="utf-8"))) if p.exists() else []

def masters():
    out = []
    for m in load(R / "data" / "masters.csv"):
        out.append((re.compile(m["match_words"], re.I), m["master"], m["tier"], float(m["weight"])))
    return out

def who(text, ms):
    for rx, name, tier, w in ms:
        if rx.search(text):
            return name, tier, w
    return None

def fnum(s):
    try: return float(s)
    except (TypeError, ValueError): return None

def aim_set():
    """ISINs known to be on AIM: the official list if we have it, else director trades on 'AIM'."""
    official = load(R / "data" / "aim_companies.csv")
    if official:
        return {r["isin"] for r in official}, "official AIM list"
    return {r["isin"] for r in load(R / "data" / "rns" / "directors.csv") if r["aim"] == "yes" and r["isin"]}, \
        "partial (director trades on AIM)"

def score(asof, days, all_markets=False):
    start = (dt.date.fromisoformat(asof) - dt.timedelta(days=days)).isoformat()
    ms = masters()
    co = defaultdict(lambda: dict(buy={}, sell={}, dbuy=set(), dsell=set(), dval=0.0, isin="", last="", ev=[]))
    for h in load(R / "data" / "rns" / "holdings.csv"):
        if not (start < h["published"] <= asof):
            continue
        m = who(h["holder"] + " " + h["shareholder"], ms)
        now, before = fnum(h["pct_now"]), fnum(h["pct_before"])
        if not m or now is None or m[1] == "C" or h.get("reason") == "passive":
            continue
        c = co[h["issuer"]]
        c["isin"] = c["isin"] or h["isin"]; c["last"] = max(c["last"], h["published"])
        up = (before is None and now > 0) or (before is not None and now > before)
        down = before is not None and now < before
        if up:
            c["buy"][m[0]] = m[1:]; c["sell"].pop(m[0], None)
        elif down:
            c["sell"][m[0]] = m[1:]; c["buy"].pop(m[0], None)
        c["ev"].append(f"{h['published']} {m[0].split(' (')[0]} {h['pct_before'] or '<3'}%->{h['pct_now']}%")
    for d in load(R / "data" / "rns" / "directors.csv"):
        if not (start < d["published"] <= asof) or d["action"] == "other":
            continue
        c = co[d["issuer"]]
        c["isin"] = c["isin"] or d["isin"]; c["last"] = max(c["last"], d["published"])
        person = d["person"] or d["url"]
        v = fnum(d["value_gbp"])
        if d["action"] == "buy":
            c["dbuy"].add(person)
            if v and v < 5e6:  # larger figures are usually a pence/pounds mix-up; checked against prices later
                c["dval"] += v
        else:
            c["dsell"].add(person)
        c["ev"].append(f"{d['published']} director {d['action']} {d['person'][:30]} £{d['value_gbp'] or '?'}")
    aims, aim_source = aim_set()
    rows = []
    for name, c in co.items():
        is_aim = "yes" if c["isin"] in aims else ""
        if not all_markets and aim_source == "official AIM list" and not is_aim:
            continue
        wb = sum(w for _, w in c["buy"].values()); ws = sum(w for _, w in c["sell"].values())
        db, dsl = min(len(c["dbuy"]), 3), min(len(c["dsell"]), 3)
        s = wb - ws + db - dsl
        if not c["buy"] and not c["sell"]:
            continue  # directors alone are not enough: the machine follows the masters
        tier_a = any(t == "A" and w >= 3 for t, w in c["buy"].values())
        if len(c["sell"]) >= 2 or (c["sell"] and c["dsell"]):
            label = "WARNING"
        elif (len(c["buy"]) >= 2 and not c["sell"]) or (tier_a and c["dbuy"]):
            label = "BUY-IDEA"
        elif s > 0:
            label = "WATCH"
        elif c["sell"]:
            label = "TRIM"
        else:
            label = ""
        rows.append(dict(company=name, isin=c["isin"], aim=is_aim, label=label, score=f"{s:g}",
                         masters_buying="; ".join(sorted(c["buy"])), masters_selling="; ".join(sorted(c["sell"])),
                         directors_buying=len(c["dbuy"]), directors_selling=len(c["dsell"]),
                         director_buy_gbp=f"{c['dval']:.0f}" if c["dval"] else "", last_notice=c["last"],
                         evidence=" | ".join(sorted(c["ev"]))[:600]))
    order = {"BUY-IDEA": 0, "WARNING": 1, "WATCH": 2, "TRIM": 3, "": 4}
    rows.sort(key=lambda r: (order[r["label"]], -float(r["score"]), r["company"]))
    return rows, aim_source

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=dt.date.today().isoformat())
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--all-markets", action="store_true")
    a = ap.parse_args()
    rows, aim_source = score(a.asof, a.days, a.all_markets)
    out = R / "results" / f"signals-{a.asof}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    print(f"As of {a.asof}, last {a.days} days. AIM data: {aim_source}. {len(rows)} companies -> {out.name}")
    for r in rows:
        if r["label"]:
            print(f"{r['label']:8} {r['score']:>4} {r['company'][:34]:34} aim={r['aim'] or '?':3} "
                  f"buy[{r['masters_buying'][:60]}] sell[{r['masters_selling'][:40]}] dir+{r['directors_buying']}/-{r['directors_selling']}")

if __name__ == "__main__":
    main()
