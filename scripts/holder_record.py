"""One holder's announced buys (holding notices), each held 365 days, vs the AIM index; and how much rests on the best few.
Usage: python3 scripts/holder_record.py harwood
Taken-over companies have no Yahoo price and are left out. Personal research, not investment advice."""
import sys, csv, statistics as st
from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent))
import fair_test as ft
who = sys.argv[1]
bs = [h for h in ft.buys("2021-12-01", "2025-11-30") if who in h["holder"].lower()]
# one bet per company per 6 months (first buy notice)
seen, bets = {}, []
for h in sorted(bs, key=lambda x: x["published"]):
    k = h["isin"]; d = h["published"][:10]
    if k in seen and d < seen[k]: continue
    seen[k] = d[:4] + ("-12-31" if d[5:7] > "06" else "-06-30")
    bets.append(h)
sym = ft.lookup({h["isin"] for h in bets if h["isin"]})
ft.series("^FTAI")
out = []
for h in bets:
    s = sym.get(h["isin"])
    d = h["published"][:10]
    r = ft.ret(s, d, 365) if s else None
    ix = ft.ret("^FTAI", d, 365)
    if r is None or ix is None: continue
    out.append((h["issuer"][:28], d, (1 - ft.COST) ** 2 * (1 + r), 1 + ix))
print(f"{who}: {len(bets)} buy notices kept, {len(out)} priced (taken-over ones missing)")
vals = [o[2] for o in out]; ix = [o[3] for o in out]
print(f"£1,000 -> avg £{st.mean(vals)*1000:.0f}, median £{st.median(vals)*1000:.0f}; index avg £{st.mean(ix)*1000:.0f}; beat index {sum(a>b for a,b in zip(vals,ix))/len(out):.0%}")
srt = sorted(out, key=lambda o: -o[2])
for n in (2, 5):
    rest = [o[2] for o in srt[n:]]
    print(f"without the best {n}: avg £{st.mean(rest)*1000:.0f}")
print("best:", [(o[0], o[1], round(o[2]*1000)) for o in srt[:6]])
print("worst:", [(o[0], o[1], round(o[2]*1000)) for o in srt[-5:]])
