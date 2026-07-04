from selenium.webdriver.common.by import By

from testbed.support.pages.base_page import BasePage


class LoginPage(BasePage):
    USERNAME = (By.ID, "username")
    PASSWORD = (By.ID, "password")
    SUBMIT = (By.ID, "submit")
    ERROR = (By.ID, "login-error")

    def open(self):
        return super().open("/login")

    def sign_in(self, username: str, password: str) -> None:
        self.type(self.USERNAME, username)
        self.type(self.PASSWORD, password)
        self.click(self.SUBMIT)

    def error_text(self) -> str:
        return self.text_of(self.ERROR)
