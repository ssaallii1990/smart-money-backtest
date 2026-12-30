#!/usr/bin/env bash
# The nightly run (scheduled for 00:01 UK). Reads the last few days of notices, rescores, saves to GitHub.
# Usage: [WATCH="TKR1,TKR2"] scripts/nightly.sh   (safe to re-run: notices already read are skipped)
set -u
cd "$(dirname "$0")/.."
today=$(TZ=Europe/London date +%F); from=$(date -d "$today -4 days" +%F)
python3 -m pytest -q tests >/dev/null 2>&1 && echo "parser tests passed" || echo "WARNING: PARSER TESTS FAILED: a reader is misreading known notices; check before trusting tonight's numbers"
python3 scripts/lse_lists.py --from-year 2020 || echo "LSE lists failed; using last copy if any"
python3 scripts/rns_holdings.py "$from" "$today"
python3 scripts/rns_directors.py "$from" "$today"
python3 scripts/rns_bids.py 2021-06-01 "$today"
python3 scripts/signals.py --asof "$today" --days 90
python3 scripts/takeover_study.py --from 2022-12-31 --to 2025-12-31 > /dev/null
yday=$(date -d "$today -1 day" +%F)
python3 scripts/daily_brief.py --date "$yday" ${WATCH:+--watch "$WATCH"}   # WATCH = private tickers, printed only
for f in data/rns/months_done.txt data/rns/months_done_directors.txt; do touch "$f"; done
git add data/rns/holdings.csv data/rns/directors.csv data/rns/bids.csv data/rns/bid_targets.csv \
        results/signals-"$today".csv results/daily-"$yday".md results/takeover-study.md results/takeover-watch.csv
git -c user.name="$(git config user.name || echo Claude)" -c user.email="$(git config user.email || echo noreply@anthropic.com)" \
    commit -q -m "Nightly run $today

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" || echo "nothing new"
for i in 1 2 3 4; do git -c push.negotiate=true push -q origin main && echo pushed && break; git pull -q --rebase origin main; sleep $((2**i)); done
