"""Flakiness scoring.

Pass rate alone cannot separate a flaky test from a genuine regression: a
test that failed its last 3 of 10 runs and a test that fails randomly 30%
of the time have identical pass rates. The *flip rate* -- the fraction of
consecutive run pairs whose outcomes disagree -- separates them: a
regression flips once, a flaky test flips constantly.

Verdicts:
    healthy               every recorded run passed
    consistently-failing  every recorded run failed (a bug, not a flake)
    likely-regression     exactly one flip, currently failing
    recovered             exactly one flip, currently passing
    flaky                 2+ flips at a rate above the threshold
    suspect               2+ flips, but rare relative to history length
    insufficient-data     fewer runs than --min-runs
"""

from dataclasses import dataclass

FLIP_THRESHOLD = 0.2
MIN_RUNS = 3

HEALTHY = "healthy"
FLAKY = "flaky"
FAILING = "consistently-failing"
REGRESSION = "likely-regression"
RECOVERED = "recovered"
SUSPECT = "suspect"
INSUFFICIENT = "insufficient-data"

# Worst first: this is the order the report lists tests in.
SEVERITY = {FLAKY: 0, REGRESSION: 1, FAILING: 2, SUSPECT: 3,
            RECOVERED: 4, INSUFFICIENT: 5, HEALTHY: 6}


@dataclass
class TestStats:
    test: str
    outcomes: list[str]  # oldest -> newest, each "passed" or "failed"
    pass_rate: float
    flip_rate: float
    verdict: str


def flip_rate(outcomes: list[str]) -> float:
    if len(outcomes) < 2:
        return 0.0
    flips = sum(1 for a, b in zip(outcomes, outcomes[1:]) if a != b)
    return flips / (len(outcomes) - 1)


def classify(outcomes: list[str], *, threshold: float = FLIP_THRESHOLD,
             min_runs: int = MIN_RUNS) -> str:
    if len(outcomes) < min_runs:
        return INSUFFICIENT
    if all(outcome == "passed" for outcome in outcomes):
        return HEALTHY
    if all(outcome == "failed" for outcome in outcomes):
        return FAILING
    flips = sum(1 for a, b in zip(outcomes, outcomes[1:]) if a != b)
    if flips == 1:
        return REGRESSION if outcomes[-1] == "failed" else RECOVERED
    if flip_rate(outcomes) >= threshold:
        return FLAKY
    return SUSPECT


def analyze(history: dict[str, list[tuple[str, str]]], *,
            threshold: float = FLIP_THRESHOLD,
            min_runs: int = MIN_RUNS) -> list[TestStats]:
    stats = []
    for test, entries in history.items():
        outcomes = [outcome for _, outcome in entries]
        stats.append(TestStats(
            test=test,
            outcomes=outcomes,
            pass_rate=outcomes.count("passed") / len(outcomes),
            flip_rate=flip_rate(outcomes),
            verdict=classify(outcomes, threshold=threshold, min_runs=min_runs),
        ))
    stats.sort(key=lambda s: (SEVERITY[s.verdict], s.test))
    return stats


def quarantine_list(stats: list[TestStats]) -> list[str]:
    """Only verdict=flaky is quarantined: a consistently-failing test is a
    bug to fix, and skipping it would hide a real defect."""
    return [s.test for s in stats if s.verdict == FLAKY]
