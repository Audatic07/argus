# Argus — tell flaky tests from real regressions in your CI

Contributing to open source, I kept hitting the same thing: CI goes red on a
test that has nothing to do with my change, I re-run it, it goes green. "Re-run
until green" had quietly become my triage strategy, and I didn't actually know
*which* tests were flaky or how bad it was.

The blocker is that **pass rate can't tell a flake from a regression.** A test
that failed its last 3 of 10 runs and one that fails randomly 30% of the time
have the same pass rate but need opposite responses — fix the first, quarantine
the second. Argus reads the JUnit XML your test runner already produces and
scores each test by its **flip rate** (how often consecutive runs disagree),
which *does* separate them: a regression flips once, a flake flips constantly.

```
your test runner  →  JUnit XML  →  argus  →  a verdict per test
```

## Quickstart (on your own project, ~30 seconds)

```bash
pip install -e ".[pytest]"     # from a clone; PyPI name is argus-flaky
pytest                         # run your suite — a few times, or just let CI do it
argus report                   # writes .argus/report.md: a verdict for every test
```

Installing registers a pytest plugin that appends each run's outcomes to an
append-only history under `.argus/` (one JSONL shard per run, so parallel
`-n auto` workers never collide). `argus report` scores that history. That's it
— no server, no database, no config file.

Already have JUnit from Cypress, WebdriverIO, or anything else? Fold it into the
same history:

```bash
argus ingest path/to/results --source cypress
argus report --fail-on-flaky          # exit 1 if anything is flaky (a CI gate)
```

## What a verdict looks like

`argus demo` runs a seeded, deterministic suite ten times and scores it — the
outcomes are a function of the run index, so the verdicts are checkable by hand:

| Test | Pass rate | Flip rate | Last 10 | Verdict |
|---|---:|---:|---|---|
| `test_flaky_timeout` | 50% | 1.00 | `✓✗✓✗✓✗✓✗✓✗` | **flaky** → quarantined |
| `test_regressed_at_run_6` | 60% | 0.11 | `✓✓✓✓✓✓✗✗✗✗` | **likely-regression** |
| `test_broken_feature` | 0% | 0.00 | `✗✗✗✗✗✗✗✗✗✗` | **consistently-failing** |
| `test_healthy_login` | 100% | 0.00 | `✓✓✓✓✓✓✓✓✓✓` | **healthy** |

Only the true flake is quarantined. The genuine bug stays red on purpose —
skipping a `consistently-failing` test would hide a real defect. The full
verdict model is in [`argus/scoring.py`](argus/scoring.py) and it fits on one
screen.

## Does it actually work?

I didn't want to just assert the scorer is right, so I measured it. The repo
bundles a small trading app (`testbed/`) with test suites in pytest+Selenium,
Cypress, and WebdriverIO — a corpus with failures I can trigger on demand.
[`testbed/evaluate.py`](testbed/evaluate.py) builds histories whose correct
label is known by construction and checks Argus against them:

- **seeded shapes** — the four demo verdicts above;
- **injected real bugs** — patch each of five actual logic bugs into the app
  mid-history; the tests they break must read as `likely-regression`, and every
  untouched test must stay `healthy` (no false quarantines);
- **clean history** — no bug at all; everything must read `healthy`.

Latest run: **144/144 verdicts correct, zero false quarantines**
([`notes/evaluation.md`](notes/evaluation.md), regenerate with
`python -m testbed.evaluate`). Getting there also caught a real ordering
assumption in the tool — written up in
[`notes/limitations.md`](notes/limitations.md).

## Limitations (read these first)

Argus is small and deliberately honest about where it's weak — full list in
[`notes/limitations.md`](notes/limitations.md):

- **Needs history.** With fewer than `--min-runs` (default 3) runs it only says
  `insufficient-data`. It's a monitor, not a one-shot linter.
- **Can't see order-dependent flakes** without run shuffling — it scores the
  history you give it, it doesn't design the runs.
- **No time decay** — an old failure weighs the same as a fresh one.
- **Assumes run-ids sort chronologically** (fine for the timestamp/`demo-000`
  defaults; not for arbitrary ids).
- **JUnit XML only** for now.

## Layout

```
argus/                     the tool (installable, pure standard library)
  scoring.py               flip-rate model + verdicts
  history.py               append-only JSONL run history
  ingest.py                JUnit XML -> history (any runner)
  report.py  cli.py        Markdown report; the `argus` command
  plugin.py                pytest plugin: record outcomes + apply quarantine
tests/                     the tool's own unit tests
testbed/                   validation corpus — honest about being one
  app/                     MiniExchange: a small trading app with sharp edges
  suites/                  the same journeys in pytest+Selenium, Cypress, WebdriverIO
  perf/                    Locust load profile + a latency gate
  faults.py                inject real bugs (mutation testing in miniature)
  evaluate.py              classifier evaluation against labeled ground truth
demo/flaky_suite/          the seeded suite behind `argus demo`
notes/                     engineering notes, evaluation results, limitations
```

See [`testbed/README.md`](testbed/README.md) for why the corpus exists and how
to run it.

## Tech stack

Python (standard library for the tool itself) · pytest · JUnit XML · Selenium ·
Cypress · WebdriverIO · Hypothesis · Locust · GitHub Actions
