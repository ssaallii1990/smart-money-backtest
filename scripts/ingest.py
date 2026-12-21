#!/usr/bin/env python3
"""Check a NotebookLM CSV batch and append it to data/mentions.csv.

Usage:
    python3 scripts/ingest.py data/raw/<file>.csv --batch <batch-id> [--dry-run]

Every row is checked against the allowed values. Rows that fail are reported
and not added. Rows already in the master file (same record type, company,
episode, speaker and quote) are skipped. A line is appended to LOG.md with the
counts, so every batch can be audited.
"""

import argparse
import csv
import datetime as dt
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER = ROOT / "data" / "mentions.csv"
LOG = ROOT / "LOG.md"
EPISODES = ROOT / "data" / "episodes.csv"
EPISODE_FIELDS = ["source", "episode_title", "episode_date", "url",
                  "status", "batch_id", "rows", "notes"]

FIELDS = [
    "record_type", "company", "ticker", "episode_title", "episode_date",
    "speaker", "speaker_role", "owns_it", "action", "view", "trigger",
    "trigger_timing", "price_or_valuation", "risks", "top_pick", "exact_quote",
]
MASTER_FIELDS = FIELDS + ["batch_id"]

ALLOWED = {
    "record_type": {"MENTION", "SELL", "EVENT", "BEAR", "RULE"},
    "speaker_role": {"manager", "commentator", "not stated"},
    "owns_it": {"yes", "no", "not stated"},
    "action": {"buy", "add", "hold", "trim", "sell", "avoid", "watch", "not stated"},
    "view": {"bullish", "bearish", "mixed", "not stated"},
    "top_pick": {"yes", "no", "not stated"},
}
CITE = re.compile(r"\s*\[cite:[^\]]*\]")


def clean(value: str) -> str:
    """Strip whitespace and NotebookLM citation markers."""
    return CITE.sub("", value or "").strip()


def normalise(row: dict) -> dict:
    out = {f: clean(row.get(f, "")) for f in FIELDS}
    out["record_type"] = out["record_type"].upper()
    for f in ("speaker_role", "owns_it", "action", "view", "top_pick"):
        out[f] = out[f].lower()
    return out


def problems(row: dict) -> list[str]:
    errs = []
    for field, allowed in ALLOWED.items():
        if row[field] not in allowed:
            errs.append(f"{field}={row[field]!r}")
    if not row["company"]:
        errs.append("company is empty")
    date = row["episode_date"]
    if date != "not stated":
        try:  # YYYY-MM or YYYY alone is kept; scoring needs a fuller date later
            dt.date.fromisoformat({4: date + "-01-01", 7: date + "-01"}.get(len(date), date))
        except ValueError:
            errs.append(f"episode_date={date!r} is not YYYY-MM-DD, YYYY-MM or YYYY")
    return errs


def key(row: dict) -> tuple:
    return tuple(row[f].lower() for f in
                 ("record_type", "company", "episode_title", "speaker", "exact_quote"))


def read_batch(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    # Drop markdown fences and the CONTINUE marker NotebookLM may add.
    lines = [l for l in text.splitlines()
             if l.strip() and not l.strip().startswith("```")
             and l.strip().strip('"').upper() != "CONTINUE"]
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    header = [clean(h) for h in (reader.fieldnames or [])]
    missing = [f for f in FIELDS if f not in header]
    if missing:
        sys.exit(f"Header is missing columns: {', '.join(missing)}")
    reader.fieldnames = header
    return list(reader)


def update_episodes(added: list[dict], batch: str) -> None:
    """Mark every episode in this batch as ingested in data/episodes.csv.

    Episodes already tracked are updated; new ones are added with source
    "not stated" for a person to fill in. The same show title repeats across episodes, so episodes match on title
    and date; an undated tracked episode is matched on title only if unique.
    """
    with EPISODES.open(newline="", encoding="utf-8") as f:
        episodes = list(csv.DictReader(f))
    def find(title: str, date: str) -> dict | None:
        t = title.strip().lower()
        for e in episodes:  # exact title + date
            if e["episode_title"].strip().lower() == t and e["episode_date"] == date:
                return e
        undated = [e for e in episodes if e["episode_title"].strip().lower() == t
                   and e["episode_date"] in ("", "not stated")]
        return undated[0] if len(undated) == 1 else None

    counts: dict[tuple, int] = {}
    for row in added:
        k = (row["episode_title"], row["episode_date"])
        counts[k] = counts.get(k, 0) + 1
    for (title, date), n in counts.items():
        ep = find(title, date)
        if ep is None:
            ep = {"source": "not stated", "episode_title": title,
                  "episode_date": date, "url": "not stated",
                  "status": "", "batch_id": "", "rows": "0", "notes": ""}
            episodes.append(ep)
        ep["status"] = "ingested"
        ep["batch_id"] = ";".join(filter(None, {*ep["batch_id"].split(";"), batch}))
        ep["rows"] = str(int(ep["rows"] or 0) + n)
        if ep["episode_date"] in ("", "not stated"):
            ep["episode_date"] = date
    episodes.sort(key=lambda e: (e["source"], e["episode_date"], e["episode_title"]))
    with EPISODES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=EPISODE_FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(episodes)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("batch_file", type=Path)
    ap.add_argument("--batch", required=True, help="batch id, e.g. harwood-01")
    ap.add_argument("--dry-run", action="store_true", help="check only; change nothing")
    args = ap.parse_args()

    with MASTER.open(newline="", encoding="utf-8") as f:
        existing = list(csv.DictReader(f))
    seen = {key(r) for r in existing}

    received = read_batch(args.batch_file)
    added, dupes, rejected = [], 0, []
    for n, raw in enumerate(received, start=2):  # line 1 is the header
        row = normalise(raw)
        errs = problems(row)
        if errs:
            rejected.append((n, row["company"], errs))
            continue
        if key(row) in seen:
            dupes += 1
            continue
        seen.add(key(row))
        row["batch_id"] = args.batch
        added.append(row)

    total = len(existing) + len(added)
    print(f"Received {len(received)} | added {len(added)} | duplicates {dupes} "
          f"| rejected {len(rejected)} | total after {total}")
    for n, company, errs in rejected:
        print(f"  rejected line {n} ({company or 'no company'}): {'; '.join(errs)}")

    if args.dry_run:
        print("Dry run: nothing written.")
        return

    with MASTER.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MASTER_FIELDS, quoting=csv.QUOTE_ALL)
        w.writerows(added)
    update_episodes(added, args.batch)
    with LOG.open("a", encoding="utf-8") as f:
        rel = args.batch_file.resolve().relative_to(ROOT) if args.batch_file.resolve().is_relative_to(ROOT) else args.batch_file
        f.write(f"| {dt.date.today()} | {args.batch} | `{rel}` | {len(received)} | "
                f"{len(added)} | {dupes} | {len(rejected)} | {total} |\n")


if __name__ == "__main__":
    main()
