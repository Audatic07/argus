"""Base page object: explicit-wait discipline lives here and nowhere else.

No test or page object in this repo calls time.sleep(). Every interaction
goes through an expected-condition wait with a hard timeout, which is the
only reliable way to automate a UI that renders asynchronously.
"""

from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_TIMEOUT = 5.0


class BasePage:
    def __init__(self, driver, base_url: str):
        self.driver = driver
        self.base_url = base_url
        self.wait = WebDriverWait(driver, DEFAULT_TIMEOUT)

    def open(self, path: str = ""):
        self.driver.get(self.base_url + path)
        return self

    def visible(self, locator):
        return self.wait.until(EC.visibility_of_element_located(locator))

    def click(self, locator):
        self.wait.until(EC.element_to_be_clickable(locator)).click()

    def type(self, locator, text: str):
        element = self.visible(locator)
        element.clear()
        element.send_keys(text)

    def text_of(self, locator) -> str:
        return self.visible(locator).text

    def wait_url_contains(self, fragment: str):
        self.wait.until(EC.url_contains(fragment))
