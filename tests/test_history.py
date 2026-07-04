"""Unit tests for the append-only run history: recording, grouping, ordering."""

from argus import history

P, F = "passed", "failed"


def results(*pairs):
    return [{"test": t, "outcome": o, "duration": 0.0} for t, o in pairs]


def test_record_then_load_groups_by_test_in_run_order(tmp_path):
    history.record("001", results(("a", P), ("b", F)), directory=tmp_path)
    history.record("002", results(("a", F)), directory=tmp_path)
    loaded = history.load(tmp_path)
    assert loaded["a"] == [("001", P), ("002", F)]   # oldest run first
    assert loaded["b"] == [("001", F)]


def test_separate_writers_do_not_collide(tmp_path):
    # Same run, two producers (e.g. a pytest worker and a Cypress ingest).
    history.record("001", results(("a", P)), directory=tmp_path, writer="pytest")
    history.record("001", results(("b", P)), directory=tmp_path, writer="cypress")
    loaded = history.load(tmp_path)
    assert set(loaded) == {"a", "b"}
    assert len(list(tmp_path.glob("run-*.jsonl"))) == 2   # one shard each


def test_run_count_is_distinct_run_ids(tmp_path):
    history.record("001", results(("a", P)), directory=tmp_path)
    history.record("002", results(("a", P)), directory=tmp_path)
    history.record("002", results(("b", P)), directory=tmp_path, writer="other")
    assert history.run_count(history.load(tmp_path)) == 2


def test_missing_directory_loads_empty(tmp_path):
    assert history.load(tmp_path / "nope") == {}
