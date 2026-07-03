# UI suites — black-box e2e (Cypress & WebdriverIO)

These are the two dedicated end-to-end suites evaluated against the Python
Selenium suite in [`../docs/TOOLING.md`](../docs/TOOLING.md). Both drive the
**same four MiniExchange journeys** as [`../tests/ui/`](../tests/ui), and both
emit JUnit XML that FlakeGuard folds into one health history.

## Prerequisites

Start MiniExchange with test hooks enabled (so the suites can reset state):

```bash
MINIEXCHANGE_TEST_HOOKS=1 python -m app.server   # serves http://127.0.0.1:5000
```

## Cypress

```bash
cd ui-suites/cypress
npm install
npm test                                          # -> results/cypress-*.xml
```

## WebdriverIO

```bash
cd ui-suites/webdriverio
npm install
npm test                                          # -> results/wdio-*.xml
```

## Feed results into FlakeGuard

From the repo root, after either suite runs:

```bash
python -m framework.flakeguard ingest ui-suites/cypress/results     --source cypress
python -m framework.flakeguard ingest ui-suites/webdriverio/results --source wdio
python -m framework.flakeguard report
```

Each source is tagged (`[cypress]`, `[wdio]`) so the same journey is tracked
per-tool — a test can be healthy in one and flaky in another, and the report
will say so.
