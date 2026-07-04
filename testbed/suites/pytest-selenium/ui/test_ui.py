"""UI layer: end-to-end browser tests driven through page objects.

These exercise the deliberately-async order form. They pass reliably only
because every assertion goes through an explicit wait (see PortfolioPage);
the same tests written with fixed sleeps would flake against RENDER_DELAY_MS.

Skips cleanly if no browser/driver is available so the rest of the suite
still runs in a bare CI container.
"""

from decimal import Decimal

import pytest

from testbed.support.pages.login_page import LoginPage
from testbed.support.pages.portfolio_page import PortfolioPage

try:
    from selenium.common.exceptions import WebDriverException
except ImportError:  # pragma: no cover
    WebDriverException = Exception


@pytest.fixture
def login(driver, server_url):
    return LoginPage(driver, server_url)


@pytest.fixture
def portfolio(driver, server_url):
    return PortfolioPage(driver, server_url)


def sign_in(login_page, portfolio_page):
    login_page.open()
    login_page.sign_in("trader1", "Passw0rd!")
    portfolio_page.wait_url_contains("/portfolio")


@pytest.fixture(autouse=True)
def _skip_without_browser(request):
    """Turn a missing/broken driver into a skip, not a red suite."""
    if "driver" not in request.fixturenames:
        return
    try:
        request.getfixturevalue("driver")
    except WebDriverException as exc:
        pytest.skip(f"no usable browser driver: {exc}")


class TestLogin:
    def test_valid_login_reaches_portfolio(self, login, portfolio):
        sign_in(login, portfolio)
        assert portfolio.username() == "trader1"
        assert portfolio.cash() == Decimal("100000.00")

    def test_invalid_login_shows_error(self, login):
        login.open()
        login.sign_in("trader1", "nope")
        assert "Invalid credentials" in login.error_text()


class TestTrading:
    def test_buy_updates_cash_and_holdings(self, login, portfolio):
        sign_in(login, portfolio)
        portfolio.place_order("ACME", "buy", 10)
        assert "Filled" in portfolio.flash_message()
        # 100000.00 - (10 * 123.45) - 1.23 commission
        portfolio.wait_cash(Decimal("98764.27"))
        assert portfolio.position_qty("ACME") == 60

    def test_oversell_shows_server_rejection(self, login, portfolio):
        sign_in(login, portfolio)
        portfolio.place_order("GLOBEX", "sell", 999)
        assert "insufficient shares" in portfolio.flash_message()

    def test_logout_returns_to_login(self, login, portfolio):
        sign_in(login, portfolio)
        portfolio.sign_out()
        portfolio.wait_url_contains("/login")
