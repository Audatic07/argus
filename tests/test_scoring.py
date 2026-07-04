"""Unit tests for the flip-rate scoring model -- the core of Argus."""

from argus import scoring

P, F = "passed", "failed"


def verdict(outcomes, **kw):
    return scoring.classify(outcomes, **kw)


def test_flip_rate_counts_disagreeing_neighbours():
    assert scoring.flip_rate([P, F, P, F]) == 1.0        # every pair flips
    assert scoring.flip_rate([P, P, P, P]) == 0.0
    assert scoring.flip_rate([P, P, P, F]) == 1 / 3      # one flip over three pairs
    assert scoring.flip_rate([P]) == 0.0                 # undefined -> 0


def test_all_passed_is_healthy():
    assert verdict([P, P, P, P]) == scoring.HEALTHY


def test_all_failed_is_consistently_failing_not_flaky():
    # A test that never passes is a bug to fix, not a flake to quarantine.
    assert verdict([F, F, F, F]) == scoring.FAILING


def test_single_flip_currently_failing_is_regression():
    assert verdict([P, P, P, P, F, F]) == scoring.REGRESSION


def test_single_flip_currently_passing_is_recovered():
    assert verdict([F, F, P, P, P]) == scoring.RECOVERED


def test_frequent_flips_is_flaky():
    assert verdict([P, F, P, F, P, F]) == scoring.FLAKY


def test_rare_flips_relative_to_history_is_suspect_not_flaky():
    # Two flips over a long, mostly-stable history: below the flip threshold.
    outcomes = [P] * 10 + [F, P] + [F] * 10
    assert scoring.flip_rate(outcomes) < scoring.FLIP_THRESHOLD
    assert verdict(outcomes) == scoring.SUSPECT


def test_below_min_runs_is_insufficient_data():
    assert verdict([P, F], min_runs=3) == scoring.INSUFFICIENT


def test_threshold_is_tunable():
    outcomes = [P, P, P, F, P]  # flip rate 0.5
    assert verdict(outcomes, threshold=0.6) == scoring.SUSPECT
    assert verdict(outcomes, threshold=0.4) == scoring.FLAKY


def test_only_flaky_is_quarantined():
    stats = scoring.analyze({
        "flaky_one": [("1", P), ("2", F), ("3", P), ("4", F)],
        "broken_one": [("1", F), ("2", F), ("3", F)],
        "healthy_one": [("1", P), ("2", P), ("3", P)],
    })
    assert scoring.quarantine_list(stats) == ["flaky_one"]


def test_analyze_sorts_worst_first():
    verdicts = [s.verdict for s in scoring.analyze({
        "a_healthy": [("1", P), ("2", P), ("3", P)],
        "z_flaky": [("1", P), ("2", F), ("3", P), ("4", F)],
    })]
    assert verdicts[0] == scoring.FLAKY and verdicts[-1] == scoring.HEALTHY
