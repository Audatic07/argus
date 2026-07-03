"""FlakeGuard: test-health monitoring built on per-run outcome history.

Records every test's pass/fail outcome per run, then classifies each test by
its inter-run *flip rate* -- because pass rate alone cannot distinguish a
flaky test from a genuine regression. See scoring.py for the model.
"""
