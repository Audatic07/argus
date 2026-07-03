"""Unit tests for the JUnit ingestion that makes FlakeGuard tool-agnostic."""

from framework.flakeguard import ingest

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="trading" tests="3" failures="1" skipped="1">
    <testcase classname="trading.cy.js" name="buy updates cash" time="1.20"/>
    <testcase classname="trading.cy.js" name="oversell rejected" time="0.80">
      <failure message="expected 400">AssertionError</failure>
    </testcase>
    <testcase classname="trading.cy.js" name="logout" time="0.10">
      <skipped/>
    </testcase>
  </testsuite>
</testsuites>"""


def test_parses_pass_and_fail_and_drops_skipped():
    results = ingest.parse_junit(JUNIT)
    outcomes = {r["test"]: r["outcome"] for r in results}
    assert outcomes == {
        "trading.cy.js::buy updates cash": "passed",
        "trading.cy.js::oversell rejected": "failed",
    }  # the skipped case is absent


def test_source_tag_namespaces_the_test_id():
    results = ingest.parse_junit(JUNIT, source="cypress")
    assert all(r["test"].startswith("[cypress] ") for r in results)


def test_duration_is_carried_through():
    passed = next(r for r in ingest.parse_junit(JUNIT) if r["outcome"] == "passed")
    assert passed["duration"] == 1.2


def test_error_child_counts_as_failed():
    xml = ('<testsuite><testcase classname="s" name="t" time="0">'
           '<error message="boom"/></testcase></testsuite>')
    assert ingest.parse_junit(xml)[0]["outcome"] == "failed"
