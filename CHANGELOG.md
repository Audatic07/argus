# Changelog

All notable changes to Argus. Dates are when the work landed, not backdated.

## [0.2.0] — 2026-07-04

The project became a tool. Previously it was a "QA platform" with the flake
detector buried inside; now the flake detector *is* the project and everything
else is the corpus it's validated against.

### Added
- Installable package `argus-flaky` with an `argus` console script and a pytest
  plugin that auto-registers on install (records run history with zero config).
- `testbed/evaluate.py`: measures the classifier against labeled ground truth
  (seeded shapes, five injected real bugs, clean history) → `notes/evaluation.md`.
- `notes/limitations.md`: documented known gaps, including a run-id ordering
  assumption surfaced by the evaluation itself.
- Tool unit tests for the scoring model and history store.

### Changed
- `framework/flakeguard/` → the top-level `argus/` package (pure standard
  library; no runtime dependencies).
- App, UI/API/property suites, perf, and fault injection → `testbed/`.
- `docs/TOOLING.md` → `notes/e2e-frameworks.md` (first-person notes).
- README rewritten problem-first; dropped the platform framing.
- Retired the "FlakeGuard" / "PerfGuard" sub-brands — it's all just Argus now.

## [0.1.0] — earlier

The framework era: a white-box test-automation framework built around the
MiniExchange app, with flip-rate flake detection, JUnit ingestion, a pytest
quarantine plugin, fault injection, cross-tool UI suites (Selenium, Cypress,
WebdriverIO), and a Locust load gate.

[0.2.0]: https://github.com/Audatic07/argus/releases/tag/v0.2.0
[0.1.0]: https://github.com/Audatic07/argus/releases/tag/v0.1.0
