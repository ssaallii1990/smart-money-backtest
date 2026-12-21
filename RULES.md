# Backtest rules

These rules are fixed **before** any results are calculated. Any change must be recorded in the change log at the bottom, with the date and the reason, and must be made before the next scoring run, never to rescue a result.

## 1. Which picks count

A row in `data/mentions.csv` becomes a bet only if **all** of these are true:

1. `record_type` is `MENTION`.
2. `view` is `bullish`.
3. `owns_it` is `yes` **or** `top_pick` is `yes`.
4. `episode_date` is a real date (not "not stated"). If only YouTube's "X days/weeks/months ago" is known, use the **latest** date that phrase allows (so we never buy before the tip was public), and mark it approximate. "X years ago" is too vague: those episodes need the exact date.
5. The company was listed in London (AIM or Main Market) on that date.

Every qualifying pick counts: no leaving out the embarrassing ones. If the same speaker repeats the same company within 90 days, only the first mention counts.

## 2. Groups

- **Managers:** `speaker_role` is `manager` (for example Harwood, Rockwood, Premier Miton).
- **Commentators:** `speaker_role` is `commentator` (for example Paul Scott, Paul Hill). Scored separately as a control group.

## 3. Buying

- Stake: **£1,000** per pick.
- Price: the closing price on the **first trading day after** the episode date.
- Cost: **3%** taken off on entry and **3%** on exit, to cover the bid-offer spread and dealing fees.

## 4. Selling (two versions, both reported)

**Version A: hold.** Sell at the first of:
- 2 years after entry, at that day's close;
- a completed takeover, at the cash offer price;
- delisting or administration, at the last traded price, or **zero** if shareholders received nothing.

**Version B: sell half at 2x.** As version A, except that when the closing price first reaches twice the entry price, half the position is sold at that close and the rest follows version A.

## 5. Benchmark

The same £1,000, on the same entry and exit dates, invested in the **FTSE AIM All-Share index**, with the same costs.

## 6. Pass or fail

The strategy **passes** only if, for the managers group:
1. there are at least **50** qualifying bets;
2. total profit after costs beats the benchmark;
3. it still beats the benchmark with the **single best pick removed**;
4. the median bet is reported alongside the average, so one outlier can't hide a poor typical result.

Commentators are reported the same way, for comparison only.

## Change log

| Date | Change | Reason |
|---|---|---|
| 2026-12-20 | First version | Set-up |
| 2026-12-21 | Allow approximate dates from YouTube's "ago" labels, using the latest possible date; "years ago" still needs an exact date | The user asked; exact dates take time, and a few weeks' error matters little over a 2-year hold |
