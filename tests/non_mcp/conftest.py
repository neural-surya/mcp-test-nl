"""
Conftest for non-MCP (plain Appium) tests.
Provides a standard Appium driver fixture.
"""

import pytest
from appium import webdriver
from appium.options import UiAutomator2Options


@pytest.fixture(scope="function")
def driver():
    """Start an Appium session, yield the driver, then quit."""
    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.device_name = "emulator-5554"
    options.app_package = "com.testlogin"
    options.app_activity = ".LoginActivity"
    options.no_reset = True

    driver = webdriver.Remote("http://localhost:4723", options=options)
    driver.implicitly_wait(10)

    yield driver

    driver.quit()
