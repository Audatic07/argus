# Trying Argus on real-world CI data

The seeded demo and `notes/evaluation.md` run on data I designed. To pressure-
test the tool on histories I *didn't* shape, I went looking for real CI output.

## What I found (a real finding about real CI)

`scripts/fetch_gh_junit.py` pulls JUnit artifacts from a repo's GitHub Actions
runs. The catch is that a repo has to actually *publish* JUnit XML as an
artifact, and most don't. Sampling a few active Python projects:

| Repo | What its Actions publish |
|---|---|
| pytest-dev/pytest | package builds, PyPI metadata — no JUnit |
| encode/httpx | (no downloadable artifacts on recent runs) |
| tiangolo/typer | a coverage artifact — no JUnit |
| pallets/flask | (none) |

That's the honest state of the world: most projects push coverage to a service
(Codecov et al.) and never expose per-test JUnit, so there's nothing for Argus
to ingest from their public artifacts. It's also why "more report formats" and a
"GitLab CI fetcher" sit on the roadmap — the raw material isn't uniformly there.

## Where the real data will actually come from: dogfooding

The tool doesn't need someone else's CI to prove itself on unshaped data — it can
watch its own. Argus's GitHub Actions run the testbed suites; with the pytest
plugin installed, every run appends to the history, and a scoring step reports on
it. Across enough runs on real (occasionally browser-driven, genuinely timing-
sensitive) tests, that history is exactly the unshaped signal I was after. This
is the truest real-world test and it accumulates automatically once the repo's
CI is running.

## The acid test that's already green

Independently of CI, the tool works on a project that isn't this one: install
`argus-flaky[pytest]`, run any pytest suite a few times, `argus report`. I ran
that against a throwaway project with a genuinely flaky test and it classified
it correctly on the first try — that's the whole zero-config promise, verified
from a directory that has nothing to do with this repo.
