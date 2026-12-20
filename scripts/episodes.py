#!/usr/bin/env python3
"""Track which episodes are loaded and what to do next.

Usage:
    python3 scripts/episodes.py add data/raw/<sources-list>.csv
        Add episodes from a NotebookLM source list (prompts/notebooklm_list_sources.txt)
        with status "listed". Episodes already tracked are left as they are.

    python3 scripts/episodes.py status
        Show counts by status per source, and the next episodes to process.

Statuses, in order:
    listed    known to exist, not yet extracted
    ingested  its CSV rows are in data/mentions.csv
    verified  its qualifying picks have been checked against company announcements
    skipped   deliberately left out (say why in notes)
"""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPISODES = ROOT / "data" / "episodes.csv"
FIELDS = ["source", "episode_title", "episode_date", "url",
          "status", "batch_id", "rows", "notes"]
ORDER = ["listed", "ingested", "verified", "skipped"]


def load() -> list[dict]:
    with EPISODES.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(episodes: list[dict]) -> None:
    episodes.sort(key=lambda e: (e["source"], e["episode_date"], e["episode_title"]))
    with EPISODES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(episodes)


def add(path: Path) -> None:
    episodes = load()
    # The same show title repeats across episodes, so an episode is title + date.
    known = {(e["episode_title"].strip().lower(), e["episode_date"].strip()) for e in episodes}
    lines = [l for l in path.read_text(encoding="utf-8-sig").splitlines()
             if l.strip() and not l.strip().startswith("```")]
    new = 0
    for row in csv.DictReader(lines):
        title = (row.get("episode_title") or "").strip()
        date = (row.get("episode_date") or "not stated").strip()
        if not title or (title.lower(), date) in known:
            continue
        known.add((title.lower(), date))
        episodes.append({
            "source": (row.get("source") or "not stated").strip(),
            "episode_title": title,
            "episode_date": date,
            "url": (row.get("url") or "not stated").strip(),
            "status": "listed", "batch_id": "", "rows": "0", "notes": "",
        })
        new += 1
    save(episodes)
    print(f"Added {new} new episodes. Tracking {len(episodes)} in total.")


def status() -> None:
    episodes = load()
    if not episodes:
        print("No episodes tracked yet. Load a source list with: episodes.py add <file>")
        return
    by_source: dict[str, Counter] = defaultdict(Counter)
    for e in episodes:
        by_source[e["source"]][e["status"] or "listed"] += 1
    print(f"{'Source':40} " + " ".join(f"{s:>9}" for s in ORDER) + "    total")
    for source, c in sorted(by_source.items()):
        print(f"{source[:40]:40} " + " ".join(f"{c[s]:>9}" for s in ORDER)
              + f"{sum(c.values()):>9}")

    todo = [e for e in episodes if (e["status"] or "listed") == "listed"]
    todo.sort(key=lambda e: e["episode_date"])
    print(f"\nNext to extract ({len(todo)} waiting), oldest first:")
    for e in todo[:10]:
        print(f"  {e['episode_date']}  {e['source']}: {e['episode_title']}")
    check = [e for e in episodes if e["status"] == "ingested"]
    print(f"\nIngested but not yet verified: {len(check)}")
    undated = [e for e in episodes if e["episode_date"] in ("", "not stated")]
    if undated:
        print(f"Missing a date (fix before scoring): {len(undated)}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "status":
        status()
    elif len(sys.argv) == 3 and sys.argv[1] == "add":
        add(Path(sys.argv[2]))
    else:
        sys.exit(__doc__)
