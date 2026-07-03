"""Append-only run history: one JSONL shard per (run, writer), grouped on read.

Writers never share a file handle -- each pytest process writes its own
shard and the reader groups by run_id -- so there is no interleaved-append
corruption to worry about on any platform, Windows included.
"""

import json
import os
from pathlib import Path

DEFAULT_DIR = Path(".flakeguard")


def history_dir() -> Path:
    return Path(os.getenv("ARGUS_HISTORY_DIR", str(DEFAULT_DIR)))


def record(run_id: str, results: list[dict], directory: Path | None = None,
           writer: str | None = None) -> Path:
    """Append one shard of results. `writer` names the producer so shards
    never collide: pytest passes its xdist worker id, the ingest CLI passes
    the source tool (cypress/wdio/...)."""
    directory = directory or history_dir()
    directory.mkdir(parents=True, exist_ok=True)
    writer = writer or os.getenv("PYTEST_XDIST_WORKER", "main")
    path = directory / f"run-{run_id}-{writer}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        for result in results:
            fh.write(json.dumps({"run_id": run_id, **result}) + "\n")
    return path


def load(directory: Path | None = None) -> dict[str, list[tuple[str, str]]]:
    """Map test nodeid -> [(run_id, outcome), ...] ordered oldest run first."""
    directory = directory or history_dir()
    rows = []
    for path in sorted(directory.glob("run-*.jsonl")):
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    by_test: dict[str, list[tuple[str, str]]] = {}
    for row in sorted(rows, key=lambda r: r["run_id"]):
        by_test.setdefault(row["test"], []).append((row["run_id"], row["outcome"]))
    return by_test


def run_count(history: dict[str, list[tuple[str, str]]]) -> int:
    return len({run_id for entries in history.values() for run_id, _ in entries})
