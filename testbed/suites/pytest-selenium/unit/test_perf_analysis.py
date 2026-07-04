"""Unit tests for the performance regression math (testbed/perf)."""

from testbed.perf.analysis import SLA, baseline_p95, evaluate

WITHIN = {"p95_ms": 100.0, "failure_rate": 0.0}


def test_within_sla_and_no_history_passes():
    verdict = evaluate(WITHIN, baseline=None, sla=SLA())
    assert verdict["ok"] is True
    assert verdict["regression"] is False


def test_p95_over_sla_fails():
    verdict = evaluate({"p95_ms": 500.0, "failure_rate": 0.0}, baseline=None, sla=SLA())
    assert verdict["ok"] is False
    assert any("SLA" in reason for reason in verdict["reasons"])


def test_failure_rate_over_sla_fails():
    verdict = evaluate({"p95_ms": 50.0, "failure_rate": 0.05}, baseline=None, sla=SLA())
    assert verdict["ok"] is False


def test_regression_against_baseline_flagged_even_under_sla():
    # 200ms is under the 400ms SLA but 2x the 100ms baseline -> regression.
    verdict = evaluate({"p95_ms": 200.0, "failure_rate": 0.0}, baseline=100.0, sla=SLA())
    assert verdict["regression"] is True
    assert verdict["ok"] is False


def test_small_drift_within_tolerance_is_ok():
    verdict = evaluate({"p95_ms": 110.0, "failure_rate": 0.0}, baseline=100.0, sla=SLA())
    assert verdict["regression"] is False
    assert verdict["ok"] is True


def test_baseline_is_median_of_history():
    assert baseline_p95([]) is None
    assert baseline_p95([{"p95_ms": 10}, {"p95_ms": 20}, {"p95_ms": 30}]) == 20
