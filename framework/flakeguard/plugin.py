"""pytest plugin: records per-test outcomes into the FlakeGuard history and
applies the quarantine list.

Wire-up: tests/conftest.py declares `pytest_plugins = ["framework.flakeguard.plugin"]`;
standalone suites (like the demo) pass `-p framework.flakeguard.plugin`.

Under pytest-xdist, workers forward their reports to the controller, so only
the controller records -- one shard per run, no duplicates.
"""

import os
import time
from pathlib import Path

import pytest

from framework.flakeguard import history

QUARANTINE_DEFAULT = ".flakeguard/quarantine.txt"

_results: list[dict] = []


def pytest_addoption(parser):
    group = parser.getgroup("flakeguard")
    group.addoption("--quarantine", action="store_true",
                    help="skip tests listed in the FlakeGuard quarantine file")
    group.addoption("--quarantine-file", default=QUARANTINE_DEFAULT,
                    help=f"path to the quarantine file (default: {QUARANTINE_DEFAULT})")


def pytest_configure(config):
    # One run id shared by every xdist worker: the controller sets it in the
    # environment before workers are spawned, so workers inherit it.
    if "ARGUS_RUN_ID" not in os.environ:
        os.environ["ARGUS_RUN_ID"] = str(time.time_ns())
    _results.clear()


def load_quarantine(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")}


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--quarantine"):
        return
    quarantined = load_quarantine(Path(config.getoption("--quarantine-file")))
    marker = pytest.mark.skip(reason="FlakeGuard quarantine: flagged flaky")
    for item in items:
        if item.nodeid in quarantined:
            item.add_marker(marker)


def pytest_runtest_logreport(report):
    if os.getenv("PYTEST_XDIST_WORKER"):
        return  # workers forward reports; the controller records them once
    if report.when == "call" and report.outcome in ("passed", "failed"):
        _results.append({"test": report.nodeid, "outcome": report.outcome,
                         "duration": round(report.duration, 3)})
    elif report.when == "setup" and report.outcome == "failed":
        # A fixture error is a failure for flake-tracking purposes.
        _results.append({"test": report.nodeid, "outcome": "failed",
                         "duration": round(report.duration, 3)})


def pytest_sessionfinish(session, exitstatus):
    if os.getenv("PYTEST_XDIST_WORKER") or not _results:
        return
    history.record(os.environ["ARGUS_RUN_ID"], _results)
