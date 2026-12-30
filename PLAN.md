# Plan

## Goal

Find out, on five years of history, whether following UK small-cap fund managers' public picks with fixed £1k bets beats the market after costs. Only go live if it does.

## Stages

### Stage 0: Set-up ✅
- Public repository, folder structure, extraction prompt, ingest script, rules.

### Stage 1: Pilot (about 10–20 episodes)
- Source: Vox Markets *The Exchange* with Christopher and Nick Mills (Harwood Capital), oldest episode first.
- First, run `prompts/notebooklm_list_sources.txt` so every episode is registered in `data/episodes.csv` as "listed".
- Then run `prompts/notebooklm_extract.txt`, save each batch in `data/raw/`, ingest it. Each episode moves to "ingested".
- Check that dates, speakers and quotes come through cleanly. Fix the prompt if not.
- **Done when:** one full batch is ingested with no rejected rows, and 5 random rows have been checked against the audio or transcript.

### Stage 2: Load the history (2021 to today)
- **First, all fund manager interviews** (the main test), one manager at a time: Harwood Capital, Rockwood Strategic (Richard Staveley), Premier Miton (Gervais Williams), Oberon and others.
- **Then *2 P's on a Pod*** (Paul Scott and Paul Hill, weekly) as the commentator control group. It has many more episodes, so it comes last; if time is short, a sample of every fourth episode is enough for the comparison.
- Use the same `source` name every time, for example "Vox Markets - The Exchange", "Rockwood presentations", "2 P's on a Pod", so status counts stay accurate.
- **Done when:** every available episode for each source is ingested and logged.

### Stage 3: Verify the picks
- Filter to picks that qualify under [`RULES.md`](RULES.md).
- For each, confirm against company announcements: the stake, and what happened next (takeover and price, delisting, administration, fundraises).
- Fix misheard names (for example "Palmania" is Parmenion, "Facilitus" is Facilisgroup).

### Stage 4: Prices
- Get daily closing prices for every qualifying pick and for the AIM All-Share index.
- Record takeover cash prices and delisting outcomes by hand where price sites have dropped the company.

### Stage 5: Score
- Run the backtest script exactly as `RULES.md` describes.
- Report per manager, per group (managers vs commentators), and overall.
- Run the robustness checks: without the single best pick, median as well as average, by year.

### Stage 6: Decision
- **Pass:** start live with real £1k bets, recorded in `private/` (not in this public repository), and keep scoring every month.
- **Fail:** stop, and write up what we learned.

## Known risks
- **Hindsight:** NotebookLM must use only what was said on the episode date. Every row carries its episode date.
- **Survivorship:** shares that were taken over or went bust must stay in the test.
- **Extraction errors:** misheard names and invented numbers. Every pick is checked against announcements before it counts.
- **Small sample:** the result needs at least 50 qualifying bets before it means much.

## Status
- Stage 0 complete, including episode tracking (`data/episodes.csv`, `scripts/episodes.py`).
- Stage 1 pilot loaded: batch vox-exchange-01, 10 Vox Markets Exchange episodes (mixed managers), 58 rows. Review notes in `data/review/vox-exchange-01.md`.
- Dates: approximate (latest possible) dates set from the YouTube "ago" labels.
- First test run (2026-12-21) on batch vox-exchange-02 (35 bullish London picks, Aug 2020 to Jan 2021, held to today): £35,000 -> £33,743 (-4%). Same money in the AIM All-Share: £23,094. In the FTSE All-Share: £54,158. Median bet £539; 11 of 35 made money. Details in `results/test1-vox-exchange-02.csv`; 14 delisted companies use approximate entry prices (`data/exits.csv`). Too small a sample to decide.
- Test 2 (2026-12-21), Richard Staveley's picks from 2023 to early 2024 (batch staveley-01, not in test 1), held to today: 9 bets, £9,000 -> £23,300 to £26,200 depending on the Q&A episode's date. AIM £8,000; FTSE All-Share £11,700 to £12,000; his own fund (Rockwood Strategic) £11,500 to £12,300. Filtronic and Funding Circle drive most of it. Exact dates for the "Q&A" and "Fund Manager Series" episodes still needed. Gervais Williams sources returned no rows: rerun.
- THE MACHINE (started 2026-12-21): `scripts/rns_holdings.py` reads every "Holding(s) in Company" notice from the FCA National Storage Mechanism; `data/masters.csv` lists ~20 small-cap "masters". First week (14-21 Dec 2026): 273 notices, 246 parsed, 12 master moves. To do: (1) backfill 5 years, about 2 months per night; (2) AIM / market-cap filter; (3) directors' deals (type DSH); (4) consensus score and 5-year test; (5) nightly run at 00:01 UK.
- MACHINE PROGRESS (2026-12-21 evening): built `rns_directors.py` (directors' deals), `signals.py` (BUY-IDEA / WATCH / TRIM / WARNING, AIM only), `lse_lists.py` (official AIM list + monthly company values from the LSE), `rns_bids.py` (157 AIM bid targets since mid-2021), `takeover_study.py`, `takeover_returns.py`, `fair_test.py`, `nightly.sh`. Holdings backfill running (`backfill.sh`, done months in data/rns/months_done.txt); directors' backfill (`backfill_directors.sh`) to run after it.
- FIRST TAKEOVER RESULT (partial data, quarter-ends Jun 2022 - Sep 2023, 12-month holds, incl. delisted): all AIM median £1,000 -> £804, 23% lost over half, 5% got a bid. "A master adding" median £862, 13% lost over half, 12% got a bid. "3+ holders of 10%+ and worth £50-250m": median £992, 5% lost over half, 17% got a bid, but only 59 bets. Safer (fewer disasters), not yet shown to make more money. Rerun on full data, then fair test.
- PLAN AGREED with the user: (1) takeover returns incl. delisted [done, partial]; (2) finish history, full takeover study + fair test; (3) if it holds on unseen years, a "sitting ducks" list; (4) paper trade until March; decide on the £2k before 5 April 2027.
- 2026-12-22 HISTORY COMPLETE (holdings + directors Dec 2021-Nov 2026). UNSEEN-YEARS TEST: "master adding in last year" came before a bid 2.8x the base rate in 2022-12..2023-12 and 2.6x in 2024-03..2025-12 (held). Master adding + worth £50m-£250m: 4.2x then 3.6x; + over £250m: 3.9x then 5.0x. "3+ holders of 10%+" weakened (2.2x to 1.5x), "master with 10%+" faded (1.7x to 1.2x). Sitting-ducks list: results/takeover-watch.csv. NOT YET SHOWN: that buying them makes money in 2024-26 (company values stop Dec 2024). Next: returns test for 2024-26 via prices, then paper trade.
- 2026-12-22 RETURNS FOR 2024-26 BLOCKED: Yahoo deletes the prices of companies that were taken over, so a 2024-26 money test would leave out the very winners we are looking for (biased; not published). Company values (LSE) stop Dec 2024. scripts/offer_values.py (started) reads offer values from takeover announcements: only 17 of 74 AIM takeovers since 2024 found so far (firm offers are filed under the buyer, phrasing varies). 2022-23 money result stands: master-adding groups lose less (11-13% lost over half vs 23%) and get bids 2-3x as often, but the average did not beat the AIM index.
- 2026-12-22 USER FIX APPLIED: takeover exit = offer value from the firm-offer announcement (offer_values.py, matched by headline) or the last company value after the bid ("locked jump"). 2024 money test (results/takeover-returns-2024.md, T 2024-03..2024-12): master adding £845 per £1,000 vs AIM index £1,015 (12% got bids); master adding + over £250m £901 vs £1,016 (28% got bids, only 9% lost over half). Bids came 2-6x more often but did NOT make up for the rest falling. Same as 2022-23. Next: test buying on the bid-day signal instead, or paper trade.
- 2026-12-22 HOW SURE (2022-24 combined, results/takeover-bets-*.csv, resampled by company): master adding trails index by £82 per £1,000 (range -139 to -26) with 3% cost each way; only -46 with 1% each way (AIM has no stamp duty, so 3% is harsh for bigger companies). Best group only 33 companies. Typical (median) AIM share lagged the index by £136; master groups by £69-£102: better than a random AIM pick, not better than the index. Verdict: not convincing either way for beating the index; convincing as safer-than-random.
- 2026-12-22 RICHARD / HARWOOD LUCK CHECK (scripts/holder_record.py): Rockwood (Staveley) stakes are filed as Harwood Capital, mixed with Mills. 119 Harwood buy notices Dec 2021-Nov 2025, 81 priced, held 1 year: avg £924 vs AIM index £975, beat index 38%; without the best 2 (Filtronic, RM) £868. Staveley podcast picks (test 2): without Filtronic and Funding Circle, 6 picks £6,000 -> about £4,100. 38 taken-over companies unpriced (could lift it).
- 2026-12-22 ASHCROFT: only 3 companies in notices since Dec 2021, all held near (under) the 30% bid threshold: Jaywing 29.9% (left AIM Jan 2025, no bid in our data), Brave Bison ~24% (+13% since Feb 2023 vs AIM -17%), Optima Health 27.6% (+75% since Oct 2024 vs AIM -2%). BIG SHARES, £1,000 for 5 years with dividends: Shell £2,328, Centrica £2,356, BP £1,687, SSE £1,613, National Grid £1,150, global tracker VWRL £1,627; FTSE 100 £1,465 and AIM £610 are price only.
- 2026-12-22 PARSER BUG FIXED: an empty "previous position" box was read as 8% (the "8." of the next TR-1 section), so 5,308 new stakes looked like cuts. Fixed in rns_holdings.py; repaired with scripts/fix_before8.py; all studies rerun. Results nearly unchanged: master adding 2.4x the bid base rate in both periods; 2024 money test master adding £873 vs index £1,014, master adding + over £250m £907 vs £1,010 (24% bids, 8% lost over half). Also: one-year moves over 10x now dropped as bad price data (10 bets). Harwood buys: avg £974 vs index £977; without best 2 £904. GAP: some companies (e.g. Serabi) file TR-1s via GlobeNewswire as type MSCL, not HOL, so they are missing.
- 2026-12-23 MORNING BRIEF: scripts/daily_brief.py (masters moves, director buys £10k+ and clusters, director sells £100k+, bid news, takeover-watch names) added to nightly.sh; nightly scheduled task set for 00:01 UK. December notices loaded. NOTE: rns_bids.py rewrites bids.csv for the range given, so always run it from 2021-06-01.
- 2026-12-29 DIRECTORS' DEALS BUG FIXED: notices listing several trades were read from the first line only, and prices with the unit only in the column heading ("Price (p)") were read as pounds. rns_directors.py now adds up every line; scripts/fix_director_values.py re-read all 17,383 buys and sells (2,380 values corrected); signals rerun. Same-owner transfers ("no change in beneficial ownership") now count as other. KNOWN GAP: 269 AIM deals whose notice gives no unit at all may still be pence read as pounds or have price and volume swapped.
- 2026-12-30 STAKE NOTICES RE-READ (scripts/fix_holdings_reason.py, new 'reason' column in holdings.csv): 1,329 of 49,602 notices were passive (the company's share count changed, the holder bought or sold nothing). These no longer count as a holder adding, in signals, the takeover study, the fair test or the brief. 155 notices that said 'below 3%' had been read as blank and are now 0. Example: Octopus at Marwyn Value Investors (29 Dec 2026) is passive, not a new stake. Results barely moved: master adding 2.5x the bid base rate (was 2.4x), master adding + holder with 10-25% 2.9x (was 2.8x). Parser tests (tests/, run each night) pass.
