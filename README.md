# Argus — a QA platform for a reference web app

Argus is a quality-engineering platform built around one small brokerage web
app, **MiniExchange**. The philosophy is **one reference app, many quality
signals, one monitoring layer**: functional correctness, cross-tool UI
end-to-end, property-based invariants, load/performance, and a health monitor
that unifies results from all of them.

It exists to demonstrate what a Software Development Engineer in Test actually
owns — not just writing tests, but building the tooling, choosing the
frameworks, and proving the tests are worth trusting.

```
                          ┌───────────────────────────────┐
                          │   MiniExchange (Flask app)     │  system under test
                          │   pure logic ◂ HTTP API ◂ UI   │
                          └───────────────┬───────────────┘
                                          │ exercised by
     ┌──────────┬──────────┬─────────────┼───────────┬───────────┬──────────┐
     ▼          ▼          ▼             ▼           ▼           ▼          ▼
  unit      property     api        selenium     cypress     wdio       locust
  (30)       (5)         (13)       ui (5)        e2e (4)     e2e (4)    load
  Decimal   Hypothesis  requests   white-box    black-box   black-box   20 users
     └──────────┴──────────┴───────────┬─┴───────────┴───────────┘          │
                           JUnit XML    │  (every functional tool)          │ CSV
                                        ▼                                    ▼
                              ┌───────────────────┐              ┌──────────────────┐
                              │     FlakeGuard    │              │     PerfGuard    │
                              │ flip-rate scoring │              │ p95 SLA + trend  │
                              │ + auto-quarantine │              │ + regression gate│
                              └───────────────────┘              └──────────────────┘
                                        └───────── health monitoring ────────┘

  fault injection (mutation testing): 5 seeded bugs, all caught by the suites above
```

## The four ideas that make it more than "a folder of tests"

**1. One monitor, every tool.** pytest, Cypress, and WebdriverIO all emit the
same JUnit XML. FlakeGuard *ingests* that format, so a Selenium test and a
Cypress test land in the same health model
([`ingest.py`](framework/flakeguard/ingest.py)). That single decision is what
lets the repo carry three browser tools without fragmenting into three
disconnected islands.

**2. Flip rate beats pass rate.** A test that failed its last 3 of 10 runs and
one that fails randomly 30% of the time have identical pass rates but need
opposite responses — fix the first, quarantine the second. FlakeGuard scores
each test by how often consecutive runs *disagree*
([`scoring.py`](framework/flakeguard/scoring.py)), which separates a genuine
regression (flips once) from a flake (flips constantly).

**3. Prove the tests catch bugs.** A green suite that has never failed is
untrustworthy. The fault-injection harness
([`fault_injection.py`](framework/fault_injection.py)) patches 5 real defects
into the business logic one at a time and asserts the suite goes red for each.

**4. Choosing a tool is a decision, not an accident.** The same UI journeys
exist in Selenium, Cypress, and WebdriverIO because standardizing on one is a
real engineering choice — [`docs/TOOLING.md`](docs/TOOLING.md) is the running,
evidence-backed comparison and recommendation.

## The quality signals (61 functional tests + load)

| Layer | Count | Tooling | What it proves |
|---|---:|---|---|
| **Unit** | 30 | pytest, `Decimal` | Commission rounding, validation, ingest & perf math |
| **Property** | 5 | Hypothesis | Invariants over *any* order sequence (cash ≥ 0, net worth conserved) |
| **API** | 13 | requests | HTTP contract: auth, quotes, fills, rejections, isolation |
| **UI — Selenium** | 5 | Selenium + POM | White-box browser journeys, explicit waits |
| **UI — Cypress** | 4 | Cypress | Black-box e2e, auto-retry assertions |
| **UI — WebdriverIO** | 4 | WebdriverIO | Black-box e2e, cross-browser-ready |
| **Load** | — | Locust | 20 concurrent traders; p95 latency & failure-rate SLA |

## Quick start

```bash
pip install -r requirements.txt

# fast layers, no browser
python -m pytest tests/unit tests/api tests/property

# Python UI layer (Selenium Manager auto-fetches the driver)
python -m pytest tests/ui

# everything Python, parallel across cores
python -m pytest -n auto
```

### JS end-to-end suites

```bash
MINIEXCHANGE_TEST_HOOKS=1 python -m app.server      # in one terminal

cd ui-suites/cypress      && npm install && npm test   # 4 e2e, ~3s
cd ui-suites/webdriverio  && npm install && npm test   # 4 e2e, ~2s
```

### Health monitoring

```bash
# see the flake detector separate flaky from broken (self-contained)
python -m framework.flakeguard demo

# fold any tool's JUnit results into one health history
python -m framework.flakeguard ingest ui-suites/cypress/results     --source cypress
python -m framework.flakeguard ingest ui-suites/webdriverio/results --source wdio
python -m framework.flakeguard report --fail-on-flaky

# load test with SLA + regression gate
python -m perf.run_perf --users 20 --run-time 15s
```

### Prove the suite catches regressions

```bash
python -m framework.fault_injection      # 5 mutants, expects all killed
```

```
  ✓ drop-commission-floor  killed    (tests/unit)     -- remove the $1.00 minimum-commission floor
  ✓ skip-funds-check       killed    (tests/api)      -- stop checking buying power on buy orders
  ✓ off-by-one-oversell    killed    (tests/unit)     -- allow selling one more share than held
  ✓ wrong-rounding         killed    (tests/unit)     -- round commission down instead of half-up
  ✓ buy-skips-commission   killed    (tests/property) -- debit only notional on buys
  killed 5/5 mutants
```

## FlakeGuard — test-health monitoring

Every run appends per-test outcomes to an append-only JSONL history (one shard
per producer, so parallel `-n auto` runs and multiple tools never collide).
The demo produces this, correctly quarantining only the true flake while
leaving the genuine bug red:

| Test | Pass rate | Flip rate | Last 10 | Verdict |
|---|---:|---:|---|---|
| `test_flaky_timeout` | 50% | 1.00 | `✓✗✓✗✓✗✓✗✓✗` | **flaky** → quarantined |
| `test_regressed_at_run_6` | 60% | 0.11 | `✓✓✓✓✓✓✗✗✗✗` | **likely-regression** |
| `test_broken_feature` | 0% | 0.00 | `✗✗✗✗✗✗✗✗✗✗` | **consistently-failing** |
| `test_healthy_login` | 100% | 0.00 | `✓✓✓✓✓✓✓✓✓✓` | **healthy** |

## PerfGuard — performance monitoring

`perf/run_perf.py` starts the app, drives Locust load, then judges the run two
ways ([`perf/analysis.py`](perf/analysis.py)): against a fixed **SLA** (p95
latency, failure rate) and against the **rolling baseline** of past runs, so a
gradual slowdown is caught even while still under SLA. It exits non-zero on a
breach, making it a CI gate.

## Cross-browser & CI

The Python driver factory ([`framework/browser.py`](framework/browser.py))
builds Chrome, Edge, or Firefox from one `ARGUS_BROWSER` variable; on any UI
failure the `driver` fixture saves a screenshot, DOM snapshot, and console log
to `artifacts/`. The GitHub Actions matrix
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs the Python
pyramid, both JS e2e suites, the load gate, and fault injection.

## Layout

```
app/                      MiniExchange: pure logic, Flask server, templates, JS
framework/
  browser.py              WebDriver factory (chrome/edge/firefox)
  pages/                  Page Object Model, explicit waits only
  flakeguard/             history · flip-rate scoring · JUnit ingest · report · pytest plugin
  fault_injection.py      mutation-testing harness
tests/                    unit · property · api · ui (Selenium)
ui-suites/
  cypress/                black-box e2e (Cypress)
  webdriverio/            black-box e2e (WebdriverIO)
perf/                     Locust load profile + PerfGuard analysis/gate
demo/flaky_suite/         seeded suite with known-shape health for the demo
docs/TOOLING.md           browser-tool evaluation & recommendation
```

## Tech stack

Python · Flask · Selenium · pytest · pytest-xdist · Hypothesis · requests ·
JavaScript · Cypress · WebdriverIO · Node.js · Locust · GitHub Actions
