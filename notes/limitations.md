# Known limitations

Written down on purpose. Argus is a small, honest tool; here is where it is
weak, so nobody trusts it further than it earns.

### It needs history — at least 3 runs (`--min-runs`)

Flip rate is defined over consecutive runs. On a single run Argus can only say
`insufficient-data`. It classifies confidently at ~5+ runs; below that it is
deliberately shy. This is a monitoring tool, not a one-shot linter.

### It can't see order-dependent flakes

If test B only fails when test A ran first, every run still records the same
outcome and the flip rate stays flat — Argus calls it healthy. Catching that
class needs run-to-run *order shuffling* (e.g. `pytest-randomly`), which Argus
doesn't drive yet. It scores the history you give it; it doesn't design the runs.

### No time decay — an old failure weighs like a fresh one

Every recorded outcome counts equally. A test that flaked heavily months ago but
has been solid for 200 runs since still carries that ancient flip in its rate.
Recency weighting is on the roadmap; today the honest move is to trim history
when a test is genuinely fixed.

### It trusts run-id order (found by the evaluation itself)

`history.load` orders a test's outcomes by sorting run-ids as strings, assuming
lexicographic order matches chronological order. That holds for the defaults
(nanosecond timestamps, or `demo-000`, `demo-001`, …) but not for arbitrary
ids: while building `testbed/evaluate.py` I named runs `…-clean-00x` and
`…-bug-00x`, and because `"bug" < "clean"` the failures sorted *before* the
passes — Argus then correctly-but-uselessly reported `recovered` instead of
`likely-regression`. The scorer was right about the (reversed) history it was
handed. The fix is to sort by a recorded timestamp rather than the id; until
then, use time-ordered run-ids.

### JUnit XML only

`ingest` parses JUnit XML — the one format pytest, Cypress (mocha-junit-reporter)
and WebdriverIO (@wdio/junit-reporter) all emit. TAP, JSON reporters, and
GitLab's native format aren't parsed yet.

### The verdict thresholds are simple and hand-tuned

The flaky/suspect boundary is a single flip-rate threshold (`--threshold`,
default 0.2) plus a min-runs gate. It's calibrated against the scenarios in
`notes/evaluation.md`, not learned. That's a feature at this size — you can read
`scoring.py` top to bottom — but it will misjudge exotic patterns a statistical
model would catch.
