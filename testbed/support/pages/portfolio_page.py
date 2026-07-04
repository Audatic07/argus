from decimal import Decimal

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select

from testbed.support.pages.base_page import BasePage


class PortfolioPage(BasePage):
    USER = (By.ID, "user")
    CASH = (By.ID, "cash")
    SYMBOL = (By.ID, "symbol")
    SIDE = (By.ID, "side")
    QTY_INPUT = (By.ID, "qty")
    PLACE = (By.ID, "place-order")
    FLASH = (By.ID, "flash")
    LOGOUT = (By.ID, "logout")

    def open(self):
        return super().open("/portfolio")

    def username(self) -> str:
        return self.text_of(self.USER)

    def cash(self) -> Decimal:
        """Machine-readable balance from data-raw, not the display string."""
        return Decimal(self.visible(self.CASH).get_attribute("data-raw"))

    def position_qty(self, symbol: str) -> int:
        cell = self.visible(
            (By.CSS_SELECTOR, f'#holdings tr[data-symbol="{symbol}"] .qty'))
        return int(cell.get_attribute("data-raw"))

    def place_order(self, symbol: str, side: str, qty) -> None:
        Select(self.visible(self.SYMBOL)).select_by_value(symbol)
        Select(self.visible(self.SIDE)).select_by_value(side)
        self.type(self.QTY_INPUT, str(qty))
        self.click(self.PLACE)

    def flash_message(self) -> str:
        """Block until the async re-render lands, then return the flash text."""
        def flash_rendered(driver):
            element = driver.find_element(*self.FLASH)
            css = element.get_attribute("class") or ""
            return element if ("success" in css or "error" in css) else False

        return self.wait.until(flash_rendered).text

    def wait_cash(self, expected: Decimal) -> None:
        self.wait.until(
            lambda d: d.find_element(*self.CASH).get_attribute("data-raw") == str(expected))

    def sign_out(self) -> None:
        self.click(self.LOGOUT)
