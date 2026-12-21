# Log

Every batch ingested into `data/mentions.csv`. Rows are appended automatically by `scripts/ingest.py`.

| Date | Batch | File | Rows received | Added | Duplicates skipped | Rejected | Total after |
|---|---|---|---|---|---|---|---|
| 2026-12-21 | vox-exchange-01a | `data/raw/vox-exchange-01-part1-fixed.csv` | 40 | 40 | 0 | 0 | 40 |
| 2026-12-21 | vox-exchange-01b | `data/raw/vox-exchange-01-part2-fixed.csv` | 18 | 18 | 0 | 0 | 58 |
| 2026-12-21 | vox-exchange-02 | `data/raw/vox-exchange-02-fixed.csv` | 62 | 62 | 0 | 0 | 120 |
| 2026-12-21 | staveley-01 | `data/raw/staveley-01.csv` | 26 | 26 | 0 | 0 | 146 |

2026-12-21: gemini-fav-01 removed. Gemini's first answer ("Jamie Ward": Focusrite, QXO, Rosebank, Melrose) was made up. Asked again, Gemini said the video was John Chinery (the Oak Bloke), with Nvidia and SDCL near the end, which matches batch vox-exchange-01. Rule from now on: a Gemini favourite counts only with a short quote and timestamp that we can check.
2026-12-21: CORRECTION to the line above. Gemini was right: the Jamie Ward answer came from a different video, The Exchange with Jamie Ward (Wonder Stocks, MoneyWeek contributor), streamed live 2026-12-21. Picks restored to data/watchlist.csv. The Oak Bloke episode was streamed live on 2026-12-14 (exact date, from the user).
