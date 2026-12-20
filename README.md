# Smart money backtest

> **Personal research, not investment advice.** Everything here is built from public podcasts, interviews and company announcements. Nothing in this repository is a recommendation to buy or sell any security. Past results do not predict future returns.

## The idea

UK small-cap fund managers (Harwood Capital, Rockwood Strategic, Premier Miton and others) talk publicly about the shares they own and the "real-money triggers" they expect: takeovers, disposals, tender offers and break-ups. Most listeners never act on it, check it, or keep score.

**The question:** if you had put a fixed £1,000 into every share a manager said they owned or called a top pick, on the day they said it, would you have beaten simply buying the AIM index on the same dates, after costs?

- If **yes**, robustly and not because of one lucky winner, we run it live with small, fixed £1k bets.
- If **no**, we drop it, having risked nothing but time.

The "2 P's on a Pod" commentators (Paul Scott and Paul Hill) are tracked as a separate group, as a sanity check against the professionals.

## How it works

1. **Extract.** Podcast and interview episodes go into NotebookLM in batches of about 10. The prompt in [`prompts/notebooklm_extract.txt`](prompts/notebooklm_extract.txt) turns them into CSV rows: who said what, when, and the exact quote.
2. **Ingest.** Each batch is saved in `data/raw/` and appended to [`data/mentions.csv`](data/mentions.csv) by [`scripts/ingest.py`](scripts/ingest.py), which checks every row, removes duplicates and logs row counts in [`LOG.md`](LOG.md).
3. **Verify.** Picks that enter the test are checked against company announcements (RNS) for dates, stakes and outcomes (takeover price, delisting, administration).
4. **Price.** Historical prices are added for each pick, including companies that were taken over or went bust, so the result isn't flattered by survivors only.
5. **Score.** The rules in [`RULES.md`](RULES.md) are fixed **before** any results are seen. A script applies them the same way every time.

## Files

| Path | What it is |
|---|---|
| [`PLAN.md`](PLAN.md) | Roadmap and current status |
| [`RULES.md`](RULES.md) | Backtest rules, fixed in advance |
| [`LOG.md`](LOG.md) | Every batch added, with row counts |
| `data/mentions.csv` | Master table of every mention |
| `data/episodes.csv` | Every episode we know about and its status: listed, ingested, verified or skipped |
| [`CLAUDE.md`](CLAUDE.md) | Step-by-step workflow for adding batches |
| `data/raw/` | Each pasted batch, exactly as received |
| `prompts/` | The NotebookLM extraction prompt |
| `scripts/` | Python scripts (ingest now; backtest later) |
| `private/` | Ignored by git. Real bets stay out of this public repository |

## Run it

```bash
python3 scripts/episodes.py add data/raw/sources-<source>.csv        # register episodes
python3 scripts/ingest.py data/raw/<batch-file>.csv --batch <batch-id>  # add a batch
python3 scripts/episodes.py status                                    # what's done, what's next
```

Requires Python 3.10 or later; the ingest script uses only the standard library.
