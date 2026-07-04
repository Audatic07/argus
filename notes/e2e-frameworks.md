# Notes: the same UI journey in Selenium, Cypress, and WebdriverIO

Why does the testbed carry the *same four* browser journeys three times? Because
Argus ingests JUnit from any runner, and I wanted to actually feel where the
runners differ before trusting that "a Cypress flake and a Selenium flake land
in the same history" claim. These are my notes from writing the identical suite
in each — not a recommendation memo, just what I ran into.

The four journeys (identical across all three):

1. Valid login reaches the portfolio.
2. Invalid login shows an error.
3. A buy updates cash and holdings — *through the deliberately delayed re-render*.
4. Overselling is rejected by the server.

## The waiting model is the difference that actually bit me

MiniExchange re-renders the order result after a small delay (`RENDER_DELAY_MS`
in `static/app.js`). That one detail is where the three tools diverge most:

- **Selenium** makes waiting explicit. Every read goes through a
  `WebDriverWait` expected-condition (`support/pages/base_page.py`). It's more
  code, but the timing contract is written down — I can see exactly what the
  test is waiting for.
- **Cypress** and **WebdriverIO** retry assertions automatically, so the same
  journeys need no explicit wait at all. Less code; the timing is implicit.

Neither is "right." But the first version I wrote used a fixed `sleep()` against
that delayed render, and it flaked exactly the way you'd expect — which is the
whole reason Argus exists. A suite that mixes fixed sleeps with either waiting
model is how flaky tests get born.

## Smaller things I noticed

| | Selenium (Python) | Cypress | WebdriverIO |
|---|---|---|---|
| Language | Python — matches the app | JavaScript only | JS/TS |
| Setup | one driver factory | zero-config | a config file to learn |
| Waiting | explicit `WebDriverWait` | auto assertion retry | auto `waitFor*` |
| Debugging | screenshots/DOM I save on failure | time-travel, genuinely nice | verbose logs |
| Cross-browser | Chrome/Edge/Firefox | Chromium + Firefox | broadest, + Appium for mobile |

For *this* repo I lean on the Python Selenium suite (same language as everything
else, no Node needed for the core pyramid) and keep Cypress and WebdriverIO as
the proof that Argus's ingestion isn't secretly pytest-only. All three emit
JUnit; Argus tags each test with its source (`[cypress]`, `[wdio]`), so the same
journey is tracked per-tool and one can flake while another stays green.
