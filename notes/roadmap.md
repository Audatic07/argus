# Roadmap

Things I'd build next, roughly in order of how much they'd improve the tool.
Most of these are the flip side of an entry in `limitations.md`.

1. **Sort history by a recorded timestamp, not the run-id string.** Removes the
   "run-ids must sort chronologically" assumption (the one the evaluation
   caught). Small change to `history.record`/`load`; big correctness win.
2. **Time-decay weighting.** Weight recent runs more than old ones so a test
   that's been fixed for 200 runs stops being punished for one ancient flake.
   Probably an exponential decay on the flip contribution.
3. **Order-shuffle detection.** Drive the runner with `pytest-randomly` and flag
   tests whose outcome correlates with position — the order-dependent flakes
   Argus is currently blind to.
4. **More report formats.** Parse TAP and JSON reporters, and GitLab CI's native
   test format, not just JUnit XML.
5. **GitLab CI artifact fetcher.** A sibling to the GitHub Actions recipe in
   `scripts/fetch_gh_junit.py`.
6. **A statistical flake score** (fun, not urgent). The current thresholds are
   hand-tuned and readable; a small model over run history could catch patterns
   the flip-rate heuristic misses — worth prototyping, not worth shipping until
   it beats the simple version on `notes/evaluation.md`.
