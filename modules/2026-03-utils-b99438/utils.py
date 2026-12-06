from __future__ import annotations
import time
from pathlib import Path
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.common.by import By

def dump_page(driver: WebDriver, prefix: str):
    """Save HTML and PNG for quick debugging."""
    ts = time.strftime("%Y%m%d_%H%M%S")
    html = f"{prefix}_{ts}.html"
    png = f"{prefix}_{ts}.png"
    Path(html).write_text(driver.page_source, encoding="utf-8", errors="ignore")
    try:
        driver.save_screenshot(png)
    except Exception:
        pass
    return html, png

def accept_any_alert(driver: WebDriver):
    try:
        alert = driver.switch_to.alert
        txt = alert.text
        try:
            alert.accept()
        except Exception:
            pass
        return txt
    except Exception:
        return None

def recursively_find_login_form(driver: WebDriver, max_depth: int = 5):
    """Try to locate a likely login form inside frames/iframes recursively.
       Returns (context_switched, form_element or None)
    """
    def find_in_this_context(drv):
        pw = None
        try:
            pw = drv.find_element(By.CSS_SELECTOR, "input[type='password']")
        except Exception:
            return None
        if not pw:
            return None
        try:
            frm = pw.find_element(By.XPATH, "ancestor::form[1]")
            return frm
        except Exception:
            pass
        try:
            return drv.find_element(By.TAG_NAME, "body")
        except Exception:
            return None

    frm = find_in_this_context(driver)
    if frm:
        return True, frm

    if max_depth <= 0:
        return False, None

    driver.switch_to.default_content()
    frames = driver.find_elements(By.CSS_SELECTOR, "frame, iframe")
    for f in frames:
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame(f)
            r = find_in_this_context(driver)
            if r:
                return True, r
            ok, found = recursively_find_login_form(driver, max_depth - 1)
            if ok and found:
                return True, found
        except Exception:
            continue
    driver.switch_to.default_content()
    return False, None

def js_visible_and_fill(driver: WebDriver, el, value: str):
    driver.execute_script("arguments[0].style.display=''; arguments[0].removeAttribute('disabled');", el)
    try:
        el.clear()
    except Exception:
        pass
    try:
        el.send_keys(value)
    except Exception:
        driver.execute_script("arguments[0].value = arguments[1];", el, value)

def click_via_js(driver: WebDriver, el):
    driver.execute_script("arguments[0].click();", el)
