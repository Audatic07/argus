"""Argus CLI.

    argus report [--history-dir DIR] [--threshold F] [--min-runs N] [--fail-on-flaky]
    argus ingest PATH --source cypress [--run-id ID]
    argus demo   [--rounds N]

(also runnable as `python -m argus ...`)

`report` analyzes the recorded run history, writes the Markdown health
report and the quarantine file, and prints a summary.

`ingest` reads JUnit XML from any tool (Cypress, WebdriverIO, pytest, ...)
and appends it to the shared history, so one monitor watches every suite.

`demo` runs the seeded suite in demo/flaky_suite ten times and reports on
it -- a self-contained demonstration that the scorer separates flaky tests
from consistently-failing ones.
"""

import argparse
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from argus import history, ingest, report, scoring

DEMO_SUITE = Path("demo/flaky_suite")
DEMO_DIR = Path(".argus-demo")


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
        "# Argus quarantine -- apply with: pytest --quarantine\n"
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


def cmd_ingest(args) -> int:
    target = Path(args.path)
    xml_files = ingest.collect_xml(target)
    if not xml_files:
        print(f"no JUnit XML found at {target}")
        return 2
    results = ingest.parse_paths(xml_files, source=args.source)
    if not results:
        print(f"parsed {len(xml_files)} file(s) but found no test cases")
        return 2
    run_id = args.run_id or os.getenv("ARGUS_RUN_ID") or str(time.time_ns())
    directory = Path(args.history_dir)
    history.record(run_id, results, directory=directory, writer=args.source)
    passed = sum(1 for r in results if r["outcome"] == "passed")
    print(f"ingested {len(results)} test(s) from {len(xml_files)} file(s) "
          f"[source={args.source}, run={run_id}]")
    print(f"  passed {passed} · failed {len(results) - passed}")
    print(f"  appended to {directory}/")
    return 0


def cmd_demo(args) -> int:
    for stale in DEMO_DIR.glob("run-*.jsonl"):
        stale.unlink()
    # Disable entry-point autoload and load the recorder explicitly, so the
    # demo behaves identically whether or not argus-flaky is pip-installed and
    # never double-registers the plugin.
    env = {**os.environ, "ARGUS_HISTORY_DIR": str(DEMO_DIR),
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    for round_number in range(args.rounds):
        env["ARGUS_RUN_ID"] = f"demo-{round_number:03d}"
        result = subprocess.run(
            [sys.executable, "-m", "pytest", str(DEMO_SUITE), "-q", "--no-header",
             "-p", "argus.plugin", "-p", "no:cacheprovider"],
            env=env, capture_output=True)
        outcome = "green" if result.returncode == 0 else "red"
        print(f"round {round_number + 1:>2}/{args.rounds}: {outcome}")
    print()
    write_report(DEMO_DIR, args.threshold, args.min_runs)
    return 0


def main(argv=None) -> int:
    try:  # Windows consoles default to cp1252 and choke on report glyphs.
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(prog="argus", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    report_cmd = sub.add_parser("report", help="analyze history and write the health report")
    report_cmd.add_argument("--history-dir", default=str(history.history_dir()))
    report_cmd.add_argument("--fail-on-flaky", action="store_true",
                            help="exit 1 if any test is classified flaky (for CI gates)")
    report_cmd.set_defaults(func=cmd_report)

    ingest_cmd = sub.add_parser("ingest", help="append JUnit XML from any tool to the history")
    ingest_cmd.add_argument("path", help="a JUnit .xml file or a directory of them")
    ingest_cmd.add_argument("--source", required=True,
                            help="producer tool, e.g. cypress / wdio / pytest")
    ingest_cmd.add_argument("--run-id", default=None,
                            help="run id to group under (default: ARGUS_RUN_ID or a timestamp)")
    ingest_cmd.add_argument("--history-dir", default=str(history.history_dir()))
    ingest_cmd.set_defaults(func=cmd_ingest)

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
