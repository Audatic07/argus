"""Shared fixtures: in-process app server, API client, WebDriver with
failure artifacts, plus the Argus recording plugin.

Isolation model: every test that touches the server gets a freshly reset
account world; every UI test gets a fresh browser. Each pytest-xdist worker
runs its own server on its own OS-assigned port, so workers share nothing.
"""

import os
import threading
from pathlib import Path

import pytest
import requests
from hypothesis import settings
from werkzeug.serving import make_server

from testbed.app.server import create_app
from testbed.support.browser import make_driver, try_console_logs

# The Argus recording plugin loads automatically once `argus-flaky` is
# installed (its pytest11 entry point), so this suite needs no manual wiring.

ARTIFACTS_DIR = Path("artifacts")

# Deterministic Hypothesis runs by default: a repo about flake detection
# should not have randomly-exploring CI. Use HYPOTHESIS_PROFILE=explore
# locally to hunt for new counterexamples.
settings.register_profile("argus", derandomize=True, deadline=None)
settings.register_profile("explore", deadline=None)
settings.load_profile(os.getenv("HYPOTHESIS_PROFILE", "argus"))


@pytest.fixture(scope="session")
def server_url():
    """A live MiniExchange server on an OS-assigned free port."""
    app = create_app(testing_hooks=True)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join(timeout=5)


class ApiClient:
    """Thin wrapper over requests.Session for the MiniExchange API."""

    def __init__(self, base_url: str):
        self.base_url = base_url
        self.http = requests.Session()

    def login(self, username="trader1", password="Passw0rd!"):
        return self.http.post(f"{self.base_url}/login",
                              data={"username": username, "password": password},
                              allow_redirects=False)

    def reset(self) -> None:
        self.http.post(f"{self.base_url}/api/testing/reset").raise_for_status()

    def portfolio(self):
        return self.http.get(f"{self.base_url}/api/portfolio")

    def quote(self, symbol):
        return self.http.get(f"{self.base_url}/api/quote/{symbol}")

    def place_order(self, symbol, side, qty):
        return self.http.post(f"{self.base_url}/api/orders",
                              json={"symbol": symbol, "side": side, "qty": qty})


@pytest.fixture
def api(server_url) -> ApiClient:
    """Anonymous API client against freshly reset server state."""
    client = ApiClient(server_url)
    client.reset()
    return client


@pytest.fixture
def trader(server_url) -> ApiClient:
    """API client already signed in as trader1, fresh server state."""
    client = ApiClient(server_url)
    client.reset()
    response = client.login()
    assert response.status_code == 302, "seed login must succeed"
    return client


# --- expose each phase's report on the item so fixtures can see failures ---
@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    setattr(item, f"rep_{report.when}", report)
    return report


@pytest.fixture
def driver(request, server_url):
    """Fresh browser per test. On failure, saves screenshot, DOM snapshot and
    browser console log under artifacts/<test-name>/ before quitting."""
    ApiClient(server_url).reset()
    drv = make_driver()
    yield drv
    try:
        report = getattr(request.node, "rep_call", None)
        if report is not None and report.failed:
            _save_artifacts(drv, request.node.name)
    finally:
        drv.quit()


def _save_artifacts(drv, test_name: str) -> None:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in test_name)
    folder = ARTIFACTS_DIR / safe
    folder.mkdir(parents=True, exist_ok=True)
    drv.save_screenshot(str(folder / "screenshot.png"))
    (folder / "page.html").write_text(drv.page_source, encoding="utf-8")
    (folder / "console.log").write_text(
        "\n".join(try_console_logs(drv)), encoding="utf-8")
