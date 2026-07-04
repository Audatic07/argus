"""Argus: read the JUnit XML your CI already produces and say which tests are
flaky, which genuinely regressed, and which are just broken.

Records every test's pass/fail outcome per run, then classifies each test by
its inter-run *flip rate* -- because pass rate alone cannot distinguish a
flaky test from a genuine regression. See scoring.py for the model.
"""
