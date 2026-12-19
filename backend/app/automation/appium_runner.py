"""Appium UIAutomator2 runner for user-defined TestScenarios and TestSteps."""

from typing import Callable, List, Optional

from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from app.core.config import settings
from app.models.testing import TestScenario


SELECTOR_MAP = {
    "id": AppiumBy.ID,
    "xpath": AppiumBy.XPATH,
    "accessibility_id": AppiumBy.ACCESSIBILITY_ID,
    "text": AppiumBy.ANDROID_UIAUTOMATOR,
}


def execute_scenario_via_appium(
    *,
    serial: str,
    package_name: str,
    android_version: str,
    scenario: TestScenario,
    appium_url: str = settings.APPIUM_SERVER_URL,
    on_screenshot: Optional[Callable[[str, bytes], None]] = None,
) -> tuple[bool, List[str], Optional[str]]:
    """
    Execute a TestScenario's steps using Appium UIAutomator2.
    Never assumes a step passed without verifying the element or expected outcome.
    Returns (passed, step_logs, error_message).
    """
    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.udid = serial
    options.platform_version = android_version
    options.app_package = package_name
    options.no_reset = True

    logs: List[str] = []
    driver = None
    try:
        driver = webdriver.Remote(appium_url, options=options)
        for step in sorted(scenario.steps, key=lambda s: s.step_order):
            logs.append(f"Step {step.step_order}: {step.action} ({step.target_selector or '-'})")
            wait = WebDriverWait(driver, step.timeout_seconds)

            if step.action == "wait":
                import time
                time.sleep(min(step.timeout_seconds, 10))
            elif step.action == "back":
                driver.back()
            elif step.action == "scroll":
                size = driver.get_window_size()
                driver.swipe(
                    size["width"] // 2,
                    int(size["height"] * 0.75),
                    size["width"] // 2,
                    int(size["height"] * 0.25),
                    400,
                )
            elif step.action in {"tap", "input", "assert_text"}:
                if not step.target_selector:
                    raise ValueError(f"Step {step.step_order} ({step.action}) requires target_selector.")
                by = SELECTOR_MAP.get(step.selector_type, AppiumBy.ID)
                locator_val = (
                    f'new UiSelector().textContains("{step.target_selector}")'
                    if step.selector_type == "text"
                    else step.target_selector
                )
                el = wait.until(EC.presence_of_element_located((by, locator_val)))
                if step.action == "tap":
                    el.click()
                elif step.action == "input":
                    el.clear()
                    el.send_keys(step.input_value or "")
                elif step.action == "assert_text":
                    actual = el.text or ""
                    expected = step.expected_outcome or step.input_value or ""
                    if expected not in actual:
                        raise AssertionError(
                            f"Expected text '{expected}' not found; actual='{actual}'"
                        )

            if step.expected_outcome and step.action != "assert_text":
                page_source = driver.page_source or ""
                if step.expected_outcome not in page_source:
                    raise AssertionError(
                        f"Expected outcome '{step.expected_outcome}' not observed after step {step.step_order}."
                    )

            if step.capture_screenshot and on_screenshot:
                png_bytes = driver.get_screenshot_as_png()
                on_screenshot(f"{scenario.name}_step_{step.step_order}", png_bytes)

        return True, logs, None
    except Exception as exc:
        if driver and on_screenshot:
            try:
                on_screenshot(f"{scenario.name}_failure", driver.get_screenshot_as_png())
            except Exception:
                pass
        return False, logs, str(exc)
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
