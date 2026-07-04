"""Self-contained performance run: start MiniExchange, drive load, gate on SLA.

    python -m testbed.perf.run_perf [--users N] [--run-time 15s] [--fail-on-regression]

Spins up the app on a free port, runs Locust headless against it, records
the run's metrics to the perf history, compares them to the SLA and the
rolling baseline, writes a Markdown report, and exits non-zero on a breach
so it can act as a CI gate.
"""

import argparse
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests
from werkzeug.serving import make_server

from testbed.app.server import create_app
from testbed.perf import analysis


def start_server():
    # Silence per-request access logs; under load they bury the real output.
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app = create_app(testing_hooks=True)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{server.server_port}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="run_perf", description=__doc__)
    parser.add_argument("--users", type=int, default=20)
    parser.add_argument("--spawn-rate", type=int, default=5)
    parser.add_argument("--run-time", default="15s")
    parser.add_argument("--perf-dir", default=str(analysis.DEFAULT_DIR))
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--max-p95", type=float, default=analysis.SLA.max_p95_ms)
    parser.add_argument("--max-failure-rate", type=float, default=analysis.SLA.max_failure_rate)
    parser.add_argument("--fail-on-regression", action="store_true",
                        help="exit non-zero on a baseline regression, not just an SLA breach")
    args = parser.parse_args(argv)

    perf_dir = Path(args.perf_dir)
    perf_dir.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or os.getenv("ARGUS_RUN_ID") or str(time.time_ns())
    sla = analysis.SLA(max_p95_ms=args.max_p95, max_failure_rate=args.max_failure_rate)

    server, thread, host = start_server()
    try:
        requests.post(f"{host}/api/testing/reset", timeout=5)
        csv_prefix = perf_dir / f"locust-{run_id}"
        print(f"driving load: {args.users} users, spawn {args.spawn_rate}/s, "
              f"{args.run_time}, against {host}")
        completed = subprocess.run(
            [sys.executable, "-m", "locust", "-f", "testbed/perf/locustfile.py", "--headless",
             "-u", str(args.users), "-r", str(args.spawn_rate), "-t", args.run_time,
             "--host", host, "--csv", str(csv_prefix), "--only-summary"],
            capture_output=True, text=True)
        if completed.returncode != 0:
            sys.stderr.write(completed.stderr)
            return completed.returncode
    finally:
        server.shutdown()
        thread.join(timeout=5)

    metrics = analysis.parse_stats(Path(f"{csv_prefix}_stats.csv"))
    prior = analysis.load_perf(perf_dir)
    baseline = analysis.baseline_p95(prior)
    analysis.record_perf(run_id, metrics, perf_dir)
    verdict = analysis.evaluate(metrics, baseline, sla)

    report = analysis.render_markdown(run_id, metrics, baseline, verdict,
                                      analysis.load_perf(perf_dir))
    (perf_dir / "report.md").write_text(report, encoding="utf-8")

    print(f"\nrequests     : {metrics['requests']} ({metrics['failure_rate']:.2%} failed)")
    print(f"throughput   : {metrics['rps']:.1f} req/s")
    print(f"p95 latency  : {metrics['p95_ms']:.0f} ms "
          f"(baseline {'n/a' if baseline is None else f'{baseline:.0f} ms'})")
    print(f"report       : {perf_dir / 'report.md'}")
    if verdict["ok"]:
        print("verdict      : PASS")
        return 0
    print("verdict      : FAIL")
    for reason in verdict["reasons"]:
        print(f"  - {reason}")
    # A pure baseline regression only fails the gate when asked; an SLA
    # breach always does.
    sla_breached = any("SLA" in r for r in verdict["reasons"])
    return 1 if (sla_breached or args.fail_on_regression) else 0


if __name__ == "__main__":
    raise SystemExit(main())
