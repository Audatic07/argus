"""Performance-history analysis: the same idea as Argus's flake scoring, for latency.

A single load run tells you today's p95; it cannot tell you whether the app
is getting slower. So each run's headline metrics are appended to a history,
and a new run is judged two ways: against a fixed SLA, and against the
median of past runs (a regression even if still under SLA). That trend view
is the "monitoring" half of the job -- catching the slow drift before it
becomes an incident.
"""

import csv
import json
import statistics
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DIR = Path(".argus-perf")


@dataclass
class SLA:
    max_p95_ms: float = 400.0
    max_failure_rate: float = 0.01
    regression_tolerance: float = 0.25  # allow 25% drift over baseline before flagging


def parse_stats(stats_csv: Path) -> dict:
    """Pull the aggregated row out of a Locust `*_stats.csv`."""
    with stats_csv.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    aggregated = next((r for r in rows if r.get("Name") == "Aggregated"), None)
    if aggregated is None:
        raise ValueError(f"no Aggregated row in {stats_csv}")
    requests = int(aggregated["Request Count"])
    failures = int(aggregated["Failure Count"])
    return {
        "requests": requests,
        "failures": failures,
        "failure_rate": (failures / requests) if requests else 0.0,
        "median_ms": float(aggregated["Median Response Time"]),
        "p95_ms": float(aggregated["95%"]),
        "rps": float(aggregated["Requests/s"]),
    }


def record_perf(run_id: str, metrics: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"perf-{run_id}.jsonl"
    path.write_text(json.dumps({"run_id": run_id, **metrics}) + "\n", encoding="utf-8")
    return path


def load_perf(directory: Path) -> list[dict]:
    runs = []
    for path in sorted(directory.glob("perf-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                runs.append(json.loads(line))
    return sorted(runs, key=lambda r: r["run_id"])


def baseline_p95(history: list[dict]) -> float | None:
    """Median p95 across prior runs, or None if there is no history yet."""
    values = [r["p95_ms"] for r in history]
    return statistics.median(values) if values else None


def evaluate(metrics: dict, baseline: float | None, sla: SLA) -> dict:
    reasons = []
    if metrics["p95_ms"] > sla.max_p95_ms:
        reasons.append(f"p95 {metrics['p95_ms']:.0f}ms exceeds SLA {sla.max_p95_ms:.0f}ms")
    if metrics["failure_rate"] > sla.max_failure_rate:
        reasons.append(f"failure rate {metrics['failure_rate']:.2%} "
                       f"exceeds SLA {sla.max_failure_rate:.2%}")
    regression = (baseline is not None
                  and metrics["p95_ms"] > baseline * (1 + sla.regression_tolerance))
    if regression:
        reasons.append(f"p95 {metrics['p95_ms']:.0f}ms regressed against "
                       f"baseline {baseline:.0f}ms (+{sla.regression_tolerance:.0%} allowed)")
    return {"ok": not reasons, "regression": regression, "reasons": reasons}


def render_markdown(run_id: str, metrics: dict, baseline: float | None,
                    verdict: dict, history: list[dict]) -> str:
    trend = " ".join(f"{r['p95_ms']:.0f}" for r in history[-10:]) or "(first run)"
    status = "PASS" if verdict["ok"] else "FAIL"
    lines = [
        "# Argus latency report",
        "",
        f"Run `{run_id}` — **{status}**",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Requests | {metrics['requests']} |",
        f"| Failure rate | {metrics['failure_rate']:.2%} |",
        f"| Throughput | {metrics['rps']:.1f} req/s |",
        f"| Median latency | {metrics['median_ms']:.0f} ms |",
        f"| p95 latency | {metrics['p95_ms']:.0f} ms |",
        f"| Baseline p95 | {'n/a' if baseline is None else f'{baseline:.0f} ms'} |",
        "",
        f"p95 trend (last runs, ms): `{trend}`",
        "",
    ]
    if verdict["ok"]:
        lines.append("No SLA breach or regression detected.")
    else:
        lines.append("**Issues:**")
        lines += [f"- {reason}" for reason in verdict["reasons"]]
    return "\n".join(lines) + "\n"
