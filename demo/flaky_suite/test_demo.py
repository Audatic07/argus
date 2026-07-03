"""A seeded suite with known-shape health, used by `flakeguard demo`.

Each test's outcome is a deterministic function of the run index (parsed
from ARGUS_RUN_ID, which the demo sets to demo-000, demo-001, ...). Nothing
here is actually random -- that is the point. A flake detector should be
demonstrated on reproducible data so its verdicts can be checked by hand,
and so the demo is identical on every machine.

Expected verdicts after 10 rounds (see README):
    test_healthy_login      -> healthy               (always passes)
    test_flaky_timeout      -> flaky                 (flips most rounds)
    test_broken_feature     -> consistently-failing  (always fails)
    test_regressed_at_run_6 -> likely-regression     (passes then fails)
"""

import os


def run_index() -> int:
    run_id = os.getenv("ARGUS_RUN_ID", "demo-000")
    tail = run_id.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def test_healthy_login():
    assert True


def test_flaky_timeout():
    # Passes on even rounds, fails on odd rounds: flip rate ~1.0 -> flaky.
    assert run_index() % 2 == 0, "simulated timing-dependent timeout"


def test_broken_feature():
    # A genuine bug: fails every single round. High-severity, but NOT flaky,
    # so FlakeGuard must refuse to quarantine it.
    assert False, "feature is broken in every run"


def test_regressed_at_run_6():
    # Green for the first six rounds, red thereafter: exactly one flip while
    # currently failing -> likely-regression, distinct from flaky.
    assert run_index() < 6, "regression introduced at run 6"
