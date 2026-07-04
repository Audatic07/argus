# testbed — the corpus Argus is validated against

This is not the product. It's a small trading app (**MiniExchange**) with
deliberately sharp edges — an asynchronous order re-render, exact-decimal money
math — plus the same handful of journeys written in **pytest+Selenium, Cypress,
and WebdriverIO**. It exists so Argus can be exercised against runners from
different ecosystems, with failures I can trigger on demand and ground truth I
control. Three frameworks aren't a checklist; they're the compatibility matrix —
the reason a linter's repo is full of weird sample code.

```
testbed/
  app/                  MiniExchange: pure logic, Flask server, templates, JS
  support/              WebDriver factory + page objects (explicit waits only)
  suites/
    pytest-selenium/    unit · property (Hypothesis) · api · ui (Selenium)
    cypress/            black-box e2e
    webdriverio/        black-box e2e
  perf/                 Locust load profile + a latency/SLA gate
  faults.py             inject real logic bugs and prove the suites catch them
  evaluate.py           score Argus's verdicts against labeled ground truth
```

Everything below assumes `pip install -e ".[testbed]"` from the repo root (that
installs Argus, so its pytest plugin auto-records history — no manual wiring).

## Python suites

```bash
# fast layers, no browser
pytest testbed/suites/pytest-selenium/unit testbed/suites/pytest-selenium/property testbed/suites/pytest-selenium/api

# the Selenium UI layer (Selenium Manager fetches the driver; skips if none)
pytest testbed/suites/pytest-selenium/ui
```

The property layer is white-box: it asserts internal accounting identities
(cash never negative, net worth conserved) over *any* order sequence Hypothesis
throws at it.

## JS end-to-end suites

Start MiniExchange with the test-reset hook enabled, then run either suite:

```bash
MINIEXCHANGE_TEST_HOOKS=1 python -m testbed.app.server      # http://127.0.0.1:5000

cd testbed/suites/cypress      && npm install && npm test   # -> results/*.xml
cd testbed/suites/webdriverio  && npm install && npm test   # -> results/*.xml
```

Fold their JUnit output into the same history Argus scores:

```bash
argus ingest testbed/suites/cypress/results     --source cypress
argus ingest testbed/suites/webdriverio/results --source wdio
argus report
```

Each source is tagged (`[cypress]`, `[wdio]`), so the same journey is tracked
per-tool — one can flake while another stays green.

## Prove the suites catch bugs

```bash
python -m testbed.faults          # patch 5 real bugs into the logic; expect all killed
```

## Score the classifier

```bash
python -m testbed.evaluate        # writes ../notes/evaluation.md
```

This is the interesting one — it uses `faults.py` to generate labeled ground
truth (injected bug → should read as a regression) and checks Argus against it.

## Load / latency gate

```bash
python -m testbed.perf.run_perf --users 20 --run-time 15s
```

Starts the app, drives Locust load, and judges the run against a fixed SLA and
the rolling baseline of past runs — exits non-zero on a breach, so it works as a
CI gate.
