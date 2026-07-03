"""Ingest JUnit XML into FlakeGuard history, so any tool feeds one monitor.

JUnit XML is the lingua franca of test reporting: pytest emits it with
`--junitxml`, Cypress via mocha-junit-reporter, WebdriverIO via
@wdio/junit-reporter. Parsing it here is what makes FlakeGuard
tool-agnostic -- a Cypress test and a Selenium test land in the same health
model and get scored by the same flip-rate logic.

Each ingested test is tagged with its source tool so a journey that is
stable in Selenium but flaky in Cypress shows up as two tracked tests, not
one averaged-away blur -- which is exactly the signal a tooling evaluation
wants.
"""

import xml.etree.ElementTree as ET
from pathlib import Path


def _node_id(classname: str, name: str, source: str | None) -> str:
    base = f"{classname}::{name}" if classname else name
    return f"[{source}] {base}" if source else base


def parse_junit(xml_text: str, source: str | None = None) -> list[dict]:
    """Return [{test, outcome, duration}, ...] for every non-skipped testcase.

    Skipped cases are dropped, matching the pytest plugin: only passed/failed
    outcomes feed the flip-rate model.
    """
    root = ET.fromstring(xml_text)
    results = []
    for case in root.iter("testcase"):
        # A <failure> or <error> child means the case did not pass; <skipped>
        # is ignored so it never counts as a pass or a fail.
        children = {child.tag for child in case}
        if "skipped" in children:
            continue
        outcome = "failed" if (children & {"failure", "error"}) else "passed"
        results.append({
            "test": _node_id(case.get("classname", ""), case.get("name", ""), source),
            "outcome": outcome,
            "duration": round(float(case.get("time", 0.0)), 3),
        })
    return results


def parse_paths(paths: list[Path], source: str | None = None) -> list[dict]:
    results = []
    for path in paths:
        results.extend(parse_junit(path.read_text(encoding="utf-8"), source=source))
    return results


def collect_xml(target: Path) -> list[Path]:
    """A single .xml file, or every .xml under a directory tree."""
    if target.is_dir():
        return sorted(target.glob("**/*.xml"))
    return [target] if target.exists() else []
