"""
Login tests using plain Appium — no MCP, no LLM.

This exists for comparison with the MCP natural language tests.
Every interaction requires explicit element IDs and Appium API calls.
"""

import time
import pytest
from appium.webdriver.common.appiumby import AppiumBy


class TestLoginAppium:
    """Login tests using direct Appium calls."""

    def test_valid_credentials(self, driver):
        email = driver.find_element(AppiumBy.ID, "com.testlogin:id/email_input")
        email.clear()
        email.send_keys("test@example.com")

        password = driver.find_element(AppiumBy.ID, "com.testlogin:id/password_input")
        password.clear()
        password.send_keys("password123")

        driver.hide_keyboard()
        driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").click()

        time.sleep(2)

        assert driver.find_element(AppiumBy.ID, "com.testlogin:id/welcome_text").is_displayed()
        assert driver.find_element(AppiumBy.ID, "com.testlogin:id/logout_button").is_displayed()

    def test_invalid_credentials(self, driver):
        email = driver.find_element(AppiumBy.ID, "com.testlogin:id/email_input")
        email.clear()
        email.send_keys("wrong@example.com")

        password = driver.find_element(AppiumBy.ID, "com.testlogin:id/password_input")
        password.clear()
        password.send_keys("wrongpass")

        driver.hide_keyboard()
        driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").click()

        time.sleep(1)

        assert driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").is_displayed()
        page = driver.page_source
        assert "Incorrect email or password" in page

    def test_empty_email(self, driver):
        email = driver.find_element(AppiumBy.ID, "com.testlogin:id/email_input")
        email.clear()

        password = driver.find_element(AppiumBy.ID, "com.testlogin:id/password_input")
        password.clear()
        password.send_keys("password123")

        driver.hide_keyboard()
        driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").click()

        time.sleep(1)

        assert driver.find_element(AppiumBy.ID, "com.testlogin:id/login_button").is_displayed()
        page = driver.page_source
        assert "Please enter your email" in page
