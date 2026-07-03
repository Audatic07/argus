# Browser-automation tooling: evaluation & recommendation

Argus maintains the **same four MiniExchange journeys** in three browser
tools — Selenium (Python), Cypress, and WebdriverIO — on purpose. Choosing a
UI-automation standard is a real decision a QA/platform team makes once and
lives with for years, and the only honest way to make it is to build the
same suite in each and compare. This is that comparison; the running proof
is in [`tests/ui/`](../tests/ui) and [`ui-suites/`](../ui-suites).

## The journeys (identical across all three)

1. Valid login reaches the portfolio.
2. Invalid login shows an error.
3. A buy updates cash and holdings (through the deliberately delayed re-render).
4. Overselling is rejected by the server.

## What differs

| Dimension | Selenium (Python) | Cypress | WebdriverIO |
|---|---|---|---|
| Language | Python (any lang) | JavaScript only | JavaScript/TypeScript |
| Protocol | W3C WebDriver | In-browser (own run loop) | WebDriver + BiDi |
| Waiting model | **Explicit** `WebDriverWait` | Automatic assertion retry | Automatic `waitFor*` |
| Cross-browser | Chrome/Edge/Firefox/Safari | Chromium family, Firefox, WebKit(exp.) | Broadest; + real devices via Appium |
| Debugging | Screenshots/logs (built here) | Time-travel, best-in-class | Good; verbose logs |
| Setup cost | Low (one factory) | Very low (zero-config) | Higher (config file) |
| Best fit | White-box, in-process, polyglot | Frontend team, fast feedback | Cross-browser + mobile matrix |
| Observed here | part of pyramid, headless | 4 tests ~3s | 4 tests ~2.2s |

## The waiting model is the sharpest difference

MiniExchange re-renders order results after a deliberate delay
(`RENDER_DELAY_MS`). The three tools handle that very differently, and it is
the clearest illustration of their philosophies:

- **Selenium** makes waiting *explicit and visible*. Every read goes through
  an expected-condition wait ([`base_page.py`](../framework/pages/base_page.py)).
  More code, but the timing contract is spelled out — which is itself a
  white-box virtue.
- **Cypress** and **WebdriverIO** *retry assertions automatically*, so the
  same journeys need no explicit wait. Less code; the timing is implicit.

Neither is "correct" — but a team should know which trade it is making. A
suite that mixes fixed `sleep()` calls with either model is how flaky suites
are born, which is exactly what FlakeGuard exists to catch.

## Recommendation for this codebase

- **Keep Selenium in the test pyramid** as the white-box, in-process UI layer:
  it is Python (matching the app and the unit/property/API layers), needs no
  Node toolchain, and its explicit waits document the app's async timing.
- **Adopt Cypress for day-to-day frontend e2e**: the zero-config setup and
  time-travel debugging give the fastest feedback loop for UI work.
- **Hold WebdriverIO for the cross-browser / real-device matrix**: when
  coverage needs to span Safari or mobile, its Appium bridge is the reason to
  reach for it.

Crucially, this is not "pick one and delete the others." All three emit JUnit
XML, and **FlakeGuard ingests all of them into one health history** — so the
choice can stay plural without fragmenting the monitoring story. A journey
that is stable in Selenium but flaky in Cypress shows up as two separately
tracked tests, which is precisely the signal this evaluation needs.
