# Argus — a white-box test-automation framework

Argus is a testing framework built around a small brokerage web app
(**MiniExchange**) that serves as its system under test. It demonstrates the
practices a Software Development Engineer in Test actually owns: a layered
test pyramid, cross-browser UI automation with zero `sleep()` calls, a
**flake-detection engine** that tells a flaky test apart from a real
regression, and a **fault-injection harness** that proves the suite catches
bugs instead of just being green.

> White-box by design: the tests assert on internal accounting identities
> (net-worth conservation, commission flooring, no negative positions), not
> just on what the UI happens to show.

```
                       ┌─────────────────────────────┐
                       │  MiniExchange (Flask app)    │   system under test
                       │  pure logic ◂ HTTP API ◂ UI  │
                       └──────────────┬──────────────┘
                                      │ exercised by
        ┌───────────────┬────────────┼────────────┬──────────────┐
        ▼               ▼             ▼            ▼              ▼
     unit (20)      property (5)   api (13)     ui (5)     fault injection
     Decimal        Hypothesis     requests    Selenium    5 seeded mutants
     accounting     invariants     JSON API    + POM       (all killed)
        └───────────────┴─────────────┴────────────┴──────────────┘
                                      │ every run recorded by
                                      ▼
                            ┌──────────────────┐
                            │    FlakeGuard    │  flip-rate scoring,
                            │  health report + │  Markdown report,
                            │   quarantine     │  auto-quarantine
                            └──────────────────┘
```

## Why this design

**Pass rate cannot tell a flake from a bug.** A test that fails its last 3 of
10 runs and a test that fails randomly 30% of the time have identical pass
rates, but they need opposite responses: fix the first, quarantine the
second. FlakeGuard scores each test by its **flip rate** — how often
consecutive runs disagree — which separates the two cleanly. A genuine
regression flips once; a flake flips constantly.

**A green suite is worthless if it has never caught a bug.** The
fault-injection tool patches known defects into the business logic one at a
time (drop the commission floor, skip the funds check, an off-by-one on
overselling) and asserts the suite goes red for each — then restores the
file. Surviving mutants are reported as coverage gaps.

## The test pyramid (43 tests)

| Layer | Count | Tooling | What it proves |
|---|---:|---|---|
| **Unit** | 20 | pytest, `Decimal` | Commission rounding, order validation, boundary conditions |
| **Property** | 5 | Hypothesis | Invariants over *any* order sequence: cash never negative, net worth conserved minus commission |
| **API** | 13 | requests | HTTP contract: auth, quotes, order fills, rejections, reset isolation |
| **UI** | 5 | Selenium + Page Objects | End-to-end trading through the browser against an async-rendering form |

The UI layer automates a form that **re-renders asynchronously on purpose**
(`RENDER_DELAY_MS` in [`app/static/app.js`](app/static/app.js)). It is
reliable only because every interaction goes through an explicit
expected-condition wait in
[`framework/pages/base_page.py`](framework/pages/base_page.py) — there is not
a single fixed `sleep()` in the codebase. The same tests written with sleeps
would flake.

## Quick start

```bash
pip install -r requirements.txt          # Flask, Selenium, pytest, Hypothesis

# run the fast layers (no browser needed)
python -m pytest tests/unit tests/api tests/property

# run the browser layer (Selenium Manager auto-fetches the driver;
# skips cleanly if no browser is present)
python -m pytest tests/ui

# everything, in parallel across CPU cores
python -m pytest -n auto
```

### See the flake detector work

```bash
python -m framework.flakeguard demo      # runs a seeded suite 10x, scores it
```

Produces `.flakeguard-demo/report.md`:

| Test | Pass rate | Flip rate | Last 10 | Verdict |
|---|---:|---:|---|---|
| `test_flaky_timeout` | 50% | 1.00 | `✓✗✓✗✓✗✓✗✓✗` | **flaky** |
| `test_regressed_at_run_6` | 60% | 0.11 | `✓✓✓✓✓✓✗✗✗✗` | **likely-regression** |
| `test_broken_feature` | 0% | 0.00 | `✗✗✗✗✗✗✗✗✗✗` | **consistently-failing** |
| `test_healthy_login` | 100% | 0.00 | `✓✓✓✓✓✓✓✓✓✓` | **healthy** |

Only `test_flaky_timeout` is quarantined. The 0%-passing
`test_broken_feature` is a real bug and is deliberately **not** hidden — a
lower pass rate than the regression, yet correctly left to fail the build.

### Prove the suite catches regressions

```bash
python -m framework.fault_injection      # injects 5 mutants, expects all killed
```

```
  ✓ drop-commission-floor  killed    (tests/unit)     -- remove the $1.00 minimum-commission floor
  ✓ skip-funds-check       killed    (tests/api)      -- stop checking buying power on buy orders
  ✓ off-by-one-oversell    killed    (tests/unit)     -- allow selling one more share than held
  ✓ wrong-rounding         killed    (tests/unit)     -- round commission down instead of half-up
  ✓ buy-skips-commission   killed    (tests/property) -- debit only notional on buys
  killed 5/5 mutants
```

## FlakeGuard internals

Every pytest run appends per-test outcomes to an append-only JSONL history
(one shard per worker, so parallel `-n auto` runs never corrupt it). The CLI
analyzes that history:

```bash
python -m framework.flakeguard report --fail-on-flaky   # CI gate
```

Verdicts (full logic in
[`framework/flakeguard/scoring.py`](framework/flakeguard/scoring.py)):

- `healthy` — every run passed
- `flaky` — flips ≥ 2 times at a rate above threshold → **quarantined**
- `likely-regression` — exactly one flip, currently failing → **fix it**
- `consistently-failing` — never passed; a bug, not a flake → **never quarantined**
- `recovered`, `suspect`, `insufficient-data` — the edges

## Cross-browser & CI

The driver factory ([`framework/browser.py`](framework/browser.py)) builds
Chrome, Edge, or Firefox from one `ARGUS_BROWSER` environment variable, so
the same suite runs across a browser matrix unchanged. On any UI failure the
`driver` fixture saves a screenshot, DOM snapshot, and browser console log
under `artifacts/`. A GitHub Actions matrix workflow is in
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Layout

```
app/                     MiniExchange: pure logic, Flask server, templates, JS
framework/
  browser.py             WebDriver factory (chrome/edge/firefox)
  pages/                 Page Object Model, explicit waits only
  flakeguard/            history store · flip-rate scoring · report · pytest plugin
  fault_injection.py     mutation-testing harness
tests/                   unit · property · api · ui  (shared fixtures in conftest.py)
demo/flaky_suite/        seeded suite with known-shape health for the demo
```

## Tech stack

Python · Flask · Selenium WebDriver · pytest · pytest-xdist · Hypothesis ·
requests · JavaScript · HTML/CSS
