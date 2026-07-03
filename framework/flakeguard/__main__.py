"""FlakeGuard CLI.

    python -m framework.flakeguard report [--history-dir DIR] [--threshold F]
                                          [--min-runs N] [--fail-on-flaky]
    python -m framework.flakeguard demo   [--rounds N]

`report` analyzes the recorded run history, writes the Markdown health
report and the quarantine file, and prints a summary.

`demo` runs the seeded suite in demo/flaky_suite ten times and reports on
it -- a self-contained demonstration that the scorer separates flaky tests
from consistently-failing ones.
"""

import argparse
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from framework.flakeguard import history, report, scoring

DEMO_SUITE = Path("demo/flaky_suite")
DEMO_DIR = Path(".flakeguard-demo")


def write_report(history_dir: Path, threshold: float, min_runs: int) -> list[scoring.TestStats]:
    hist = history.load(history_dir)
    if not hist:
        print(f"no run history found in {history_dir}/ -- run pytest first")
        raise SystemExit(2)
    stats = scoring.analyze(hist, threshold=threshold, min_runs=min_runs)
    markdown = report.render_markdown(stats, runs=history.run_count(hist))
    report_path = history_dir / "report.md"
    report_path.write_text(markdown, encoding="utf-8")
    quarantine = scoring.quarantine_list(stats)
    quarantine_path = history_dir / "quarantine.txt"
    quarantine_path.write_text(
        "# FlakeGuard quarantine -- apply with: pytest --quarantine\n"
        + "".join(f"{test}\n" for test in quarantine),
        encoding="utf-8")

    counts = Counter(s.verdict for s in stats)
    print(f"runs analyzed : {history.run_count(hist)}")
    print(f"tests tracked : {len(stats)}")
    for verdict, count in sorted(counts.items(), key=lambda kv: scoring.SEVERITY[kv[0]]):
        print(f"  {verdict:<21} {count}")
    print(f"report        : {report_path}")
    print(f"quarantine    : {quarantine_path} ({len(quarantine)} test(s))")
    return stats


def cmd_report(args) -> int:
    stats = write_report(Path(args.history_dir), args.threshold, args.min_runs)
    if args.fail_on_flaky and any(s.verdict == scoring.FLAKY for s in stats):
        return 1
    return 0


def cmd_demo(args) -> int:
    for stale in DEMO_DIR.glob("run-*.jsonl"):
        stale.unlink()
    env = {**os.environ, "ARGUS_HISTORY_DIR": str(DEMO_DIR)}
    for round_number in range(args.rounds):
        env["ARGUS_RUN_ID"] = f"demo-{round_number:03d}"
        result = subprocess.run(
            [sys.executable, "-m", "pytest", str(DEMO_SUITE), "-q", "--no-header",
             "-p", "framework.flakeguard.plugin", "-p", "no:cacheprovider"],
            env=env, capture_output=True)
        outcome = "green" if result.returncode == 0 else "red"
        print(f"round {round_number + 1:>2}/{args.rounds}: {outcome}")
    print()
    write_report(DEMO_DIR, args.threshold, args.min_runs)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="flakeguard", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    report_cmd = sub.add_parser("report", help="analyze history and write the health report")
    report_cmd.add_argument("--history-dir", default=str(history.history_dir()))
    report_cmd.add_argument("--fail-on-flaky", action="store_true",
                            help="exit 1 if any test is classified flaky (for CI gates)")
    report_cmd.set_defaults(func=cmd_report)

    demo_cmd = sub.add_parser("demo", help="run the seeded demo suite and report on it")
    demo_cmd.add_argument("--rounds", type=int, default=10)
    demo_cmd.set_defaults(func=cmd_demo)

    for cmd in (report_cmd, demo_cmd):
        cmd.add_argument("--threshold", type=float, default=scoring.FLIP_THRESHOLD)
        cmd.add_argument("--min-runs", type=int, default=scoring.MIN_RUNS)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
