"""WebDriver factory: one place that knows how to build every supported browser.

Selection is environment-driven so the same suite runs unchanged across the
CI matrix:

    ARGUS_BROWSER=chrome|edge|firefox   (default: chrome)
    ARGUS_HEADED=1                      run with a visible window (default: headless)
"""

import os

from selenium import webdriver

SUPPORTED = ("chrome", "edge", "firefox")
WINDOW_WIDTH, WINDOW_HEIGHT = 1280, 900


def make_driver(browser: str | None = None, headless: bool | None = None):
    browser = (browser or os.getenv("ARGUS_BROWSER", "chrome")).lower()
    if headless is None:
        headless = os.getenv("ARGUS_HEADED") != "1"

    if browser == "chrome":
        options = webdriver.ChromeOptions()
        _chromium_flags(options, headless)
        options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        return webdriver.Chrome(options=options)
    if browser == "edge":
        options = webdriver.EdgeOptions()
        _chromium_flags(options, headless)
        options.set_capability("ms:loggingPrefs", {"browser": "ALL"})
        return webdriver.Edge(options=options)
    if browser == "firefox":
        options = webdriver.FirefoxOptions()
        if headless:
            options.add_argument("-headless")
        options.add_argument(f"--width={WINDOW_WIDTH}")
        options.add_argument(f"--height={WINDOW_HEIGHT}")
        return webdriver.Firefox(options=options)
    raise ValueError(f"unsupported ARGUS_BROWSER {browser!r}; pick one of {SUPPORTED}")


def _chromium_flags(options, headless: bool) -> None:
    if headless:
        options.add_argument("--headless=new")
    options.add_argument(f"--window-size={WINDOW_WIDTH},{WINDOW_HEIGHT}")
    options.add_argument("--disable-gpu")


def try_console_logs(driver) -> list[str]:
    """Browser console entries, or [] where the driver has no log API (Firefox)."""
    try:
        return [f"{entry['level']}: {entry['message']}" for entry in driver.get_log("browser")]
    except Exception:
        return []
