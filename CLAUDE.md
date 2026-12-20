# Working on this repository

This repository is the project's memory. Chat sessions don't remember earlier ones, so before doing anything, read `PLAN.md` (Status section) and run `python3 scripts/episodes.py status`.

## When the user pastes a CSV batch from NotebookLM

1. Save it exactly as received to `data/raw/<source>-<NN>.csv` (for example `harwood-03.csv`). Never edit raw files.
2. Dry run first: `python3 scripts/ingest.py data/raw/<file>.csv --batch <source>-<NN> --dry-run`.
3. If rows are rejected, tell the user which lines and why. Fix only formatting that is unambiguous (for example a stray space), in a copy under `data/raw/` with a `-fixed` suffix, and say so. Never invent missing values.
4. Ingest for real (without `--dry-run`). Report the counts: received, added, duplicates, rejected, total.
5. Run `python3 scripts/episodes.py status` and tell the user what to load next.
6. Commit and push with a message naming the batch and the counts.

## When the user pastes a NotebookLM source list

Save it to `data/raw/sources-<source>.csv` and run `python3 scripts/episodes.py add <file>`.

## Rules

- `RULES.md` is fixed. Change it only when the user asks, before scoring, and add a dated line to its change log.
- Keep real bets, amounts and holdings out of this public repository. They go in `private/`, which git ignores.
- Every claim about a company must come from the sources or a company announcement, with a date.
- Update the Status section of `PLAN.md` when a stage finishes.
