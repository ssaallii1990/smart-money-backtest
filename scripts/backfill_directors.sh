#!/usr/bin/env bash
# Load directors' deal notices month by month, oldest first, saving to GitHub after each month.
# Usage: scripts/backfill_directors.sh 2021-12 2026-11
set -u
cd "$(dirname "$0")/.."
start=$1; end=$2; m=$start
while [[ "$m" < "$end" || "$m" == "$end" ]]; do
  first="$m-01"; last=$(date -d "$first +1 month -1 day" +%F)
  if grep -qx "$m" data/rns/months_done_directors.txt 2>/dev/null; then m=$(date -d "$first +1 month" +%Y-%m); continue; fi
  echo "== $m"; python3 scripts/rns_directors.py "$first" "$last" && echo "$m" >> data/rns/months_done_directors.txt
  git add data/rns/directors.csv data/rns/months_done_directors.txt
  git -c user.name="$(git config user.name || echo Claude)" -c user.email="$(git config user.email || echo noreply@anthropic.com)" commit -q -m "Backfill directors' deals: $m

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_011syTrRzCvw64QAJhB63z3N" && \
  for i in 1 2 3 4; do git -c push.negotiate=true push -q origin main && break; sleep $((2**i)); done
  m=$(date -d "$first +1 month" +%Y-%m)
done
echo "backfill finished"
