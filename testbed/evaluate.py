"""Does Argus actually classify correctly? Measure it against labeled ground truth.

The scorer is only worth trusting if its verdicts match reality. This harness
builds test histories whose correct label is known *by construction* and checks
what Argus says about each:

  seeded shapes   -- the demo suite has four tests with designed outcome shapes
                     (always-pass, alternating, always-fail, pass-then-fail);
                     the labels are healthy / flaky / consistently-failing /
                     likely-regression respectively.
  injected bugs   -- for each real fault in testbed/faults.py: run the covering
                     suite clean, then with the bug patched in. A test that
                     passed clean and fails under the bug is, by design, a
                     *regression*; every untouched test must stay *healthy*.
  clean history   -- run the fast layers repeatedly with no bug at all: every
                     test must read *healthy* (the false-positive check).

The label is the experimental design (did we break this test?); the prediction
is Argus's flip-rate verdict. Agreement across many scenarios validates the
scorer's calibration -- a mis-tuned threshold that read "pass-then-fail" as
flaky, or "alternating" as a regression, would show up here as a wrong cell.

    python -m testbed.evaluate                 # run everything, write notes/evaluation.md
    python -m testbed.evaluate --quick         # seeded + clean only (fast)

Numbers are real and regenerable: this command *is* how notes/evaluation.md is
produced.
"""

import argparse
import os
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from argus import history, report, scoring
from testbed import faults

EVAL_DIR = Path(".argus-eval")
DEMO_SUITE = "demo/flaky_suite"
SUITE = "testbed/suites/pytest-selenium"

# The verdicts a correct scorer should ever emit in these designed scenarios.
CATEGORIES = [scoring.HEALTHY, scoring.FLAKY, scoring.REGRESSION, scoring.FAILING]

DEMO_LABELS = {
    "test_healthy_login": scoring.HEALTHY,
    "test_flaky_timeout": scoring.FLAKY,
    "test_broken_feature": scoring.FAILING,
    "test_regressed_at_run_6": scoring.REGRESSION,
}


@dataclass
class Row:
    scenario: str
    test: str
    label: str
    predicted: str
    spark: str

    @property
    def ok(self) -> bool:
        return self.label == self.predicted


def _force_utf8_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _short(nodeid: str) -> str:
    return nodeid.rsplit("::", 1)[-1]


def run_once(target: str, run_id: str, hist_dir: Path) -> None:
    """Run a suite once, recording outcomes to `hist_dir` via the Argus plugin.

    Relies on the installed pytest11 entry point to load the recorder, so the
    hypothesis/xdist plugins the testbed needs still autoload normally.
    """
    env = {**os.environ,
           "ARGUS_HISTORY_DIR": str(hist_dir),
           "ARGUS_RUN_ID": run_id,
           "HYPOTHESIS_PROFILE": "argus"}
    subprocess.run(
        [sys.executable, "-m", "pytest", *target.split(), "-q", "--no-header",
         "-p", "no:cacheprovider"],
        env=env, capture_output=True)


def fresh(name: str) -> Path:
    directory = EVAL_DIR / name
    directory.mkdir(parents=True, exist_ok=True)
    for shard in directory.glob("run-*.jsonl"):
        shard.unlink()
    return directory


def verdicts_and_history(hist_dir: Path):
    hist = history.load(hist_dir)
    stats = {s.test: s for s in scoring.analyze(hist)}
    return stats, hist


# --------------------------------------------------------------- scenarios ---

def scenario_seeded() -> list[Row]:
    """The four designed demo shapes."""
    hist = fresh("seeded")
    for i in range(10):
        run_once(DEMO_SUITE, f"seed-{i:03d}", hist)
    stats, _ = verdicts_and_history(hist)
    rows = []
    for nodeid, s in stats.items():
        label = DEMO_LABELS.get(_short(nodeid))
        if label is not None:
            rows.append(Row("seeded shapes", _short(nodeid), label, s.verdict,
                            report.sparkline(s.outcomes)))
    return rows


def scenario_clean(runs: int = 5) -> list[Row]:
    """Fast layers with no bug: everything must read healthy."""
    hist = fresh("clean")
    for i in range(runs):
        run_once(f"{SUITE}/unit {SUITE}/property {SUITE}/api", f"clean-{i:03d}", hist)
    stats, _ = verdicts_and_history(hist)
    return [Row("clean history", _short(t), scoring.HEALTHY, s.verdict,
                report.sparkline(s.outcomes)) for t, s in stats.items()]


def scenario_fault(fault: faults.Fault, clean_runs=4, bug_runs=4) -> list[Row]:
    """Clean history, then the same suite with a real bug patched in.

    A test that passed clean and fails under the bug is a regression by design;
    untouched tests must stay healthy. Run-ids are a single monotonic sequence
    so the recorded history is chronological.
    """
    hist = fresh(fault.name)
    original = faults.LOGIC_PATH.read_text(encoding="utf-8")
    seq = 0

    for _ in range(clean_runs):
        run_once(fault.target, f"{fault.name}-{seq:03d}", hist)
        seq += 1
    clean_passed = {t: ("passed" in [o for _, o in e])
                    for t, e in history.load(hist).items()}

    try:
        faults.LOGIC_PATH.write_text(faults.apply_fault(original, fault), encoding="utf-8")
        for _ in range(bug_runs):
            run_once(fault.target, f"{fault.name}-{seq:03d}", hist)
            seq += 1
    finally:
        faults.LOGIC_PATH.write_text(original, encoding="utf-8")

    stats, full = verdicts_and_history(hist)
    rows = []
    for nodeid, s in stats.items():
        outcomes = [o for _, o in full[nodeid]]
        broke = clean_passed.get(nodeid, False) and outcomes[-1] == "failed"
        label = scoring.REGRESSION if broke else scoring.HEALTHY
        rows.append(Row(f"bug: {fault.name}", _short(nodeid), label, s.verdict,
                        report.sparkline(s.outcomes)))
    return rows


# ----------------------------------------------------------------- reporting ---

def render(rows: list[Row]) -> str:
    total, correct = len(rows), sum(r.ok for r in rows)
    scenarios = []
    for name in dict.fromkeys(r.scenario for r in rows):
        group = [r for r in rows if r.scenario == name]
        scenarios.append((name, sum(r.ok for r in group), len(group)))

    lines = [
        "# Argus classifier evaluation",
        "",
        "Generated by `python -m testbed.evaluate`. Each row's label is the "
        "experimental design; the prediction is Argus's flip-rate verdict on the "
        "recorded run history.",
        "",
        f"**Overall: {correct}/{total} test verdicts correct ({correct / total:.0%}).**",
        "",
        "## Per-scenario",
        "",
        "| Scenario | Correct |",
        "|---|---|",
    ]
    lines += [f"| {name} | {c}/{n} |" for name, c, n in scenarios]

    preds = CATEGORIES + sorted({r.predicted for r in rows if r.predicted not in CATEGORIES})
    matrix = {c: Counter() for c in CATEGORIES}
    for r in rows:
        matrix.setdefault(r.label, Counter())[r.predicted] += 1
    lines += ["", "## Confusion matrix (design label → Argus verdict)", "",
              "| label \\ predicted | " + " | ".join(preds) + " |",
              "|---|" + "|".join("---" for _ in preds) + "|"]
    for label in CATEGORIES:
        cells = [str(matrix.get(label, Counter()).get(p, 0)) for p in preds]
        lines.append(f"| **{label}** | " + " | ".join(cells) + " |")

    misses = [r for r in rows if not r.ok]
    lines += ["", "## Misclassifications", ""]
    if misses:
        lines += ["| Scenario | Test | History | Label | Predicted |",
                  "|---|---|---|---|---|"]
        lines += [f"| {r.scenario} | `{r.test}` | `{r.spark}` | {r.label} | {r.predicted} |"
                  for r in misses]
    else:
        lines.append("None — every verdict matched its designed label.")

    lines += [
        "",
        "## What this measures (and what it doesn't)",
        "",
        "These are *designed, deterministic* scenarios: the check is whether the "
        "scorer is calibrated — a pass-then-fail history reads as a regression, an "
        "alternating one as flaky, a clean one as healthy, with no false "
        "quarantines. A perfect score here means the thresholds are sane, **not** "
        "that Argus is accurate on real CI. It says nothing about order-dependent "
        "flakes, time decay, or non-chronological run-ids — see "
        "`notes/limitations.md`.",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    _force_utf8_stdout()
    parser = argparse.ArgumentParser(prog="evaluate", description=__doc__)
    parser.add_argument("--quick", action="store_true",
                        help="skip the injected-bug matrix (seeded + clean only)")
    parser.add_argument("--out", default="notes/evaluation.md")
    args = parser.parse_args(argv)

    if not faults.LOGIC_PATH.exists():
        parser.error(f"run from the repo root; {faults.LOGIC_PATH} not found")

    rows: list[Row] = []
    print("seeded shapes (demo suite, 10 runs) ...")
    rows += scenario_seeded()
    print("clean history (fast layers, 5 runs) ...")
    rows += scenario_clean()
    if not args.quick:
        for fault in faults.FAULTS:
            print(f"injected bug: {fault.name} ...")
            rows += scenario_fault(fault)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(rows), encoding="utf-8")

    correct = sum(r.ok for r in rows)
    print(f"\nverdicts : {correct}/{len(rows)} correct")
    print(f"written  : {out}")
    return 0 if correct == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
