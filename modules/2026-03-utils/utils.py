import pathlib, time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def dump_debug(driver, prefix):
    ts = time.strftime('%Y%m%d_%H%M%S')
    html_path = pathlib.Path(f"{prefix}_{ts}.html")
    png_path  = pathlib.Path(f"{prefix}_{ts}.png")
    html_path.write_text(driver.page_source, encoding='utf-8', errors='ignore')
    driver.save_screenshot(str(png_path))
    return str(html_path), str(png_path)

def wait_alert_and_accept(driver, timeout=2):
    try:
        WebDriverWait(driver, timeout).until(EC.alert_is_present())
        al = driver.switch_to.alert
        txt = al.text
        al.accept()
        return txt
    except Exception:
        return None

def try_switch_frames(driver, preferred_names=('main','Main','MAIN')):
    frames = driver.find_elements(By.TAG_NAME, 'frame')
    if frames:
        for nm in preferred_names:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(nm)
                return True
            except Exception:
                pass
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame(0)
            return True
        except Exception:
            return False
    ifrs = driver.find_elements(By.TAG_NAME, 'iframe')
    if ifrs:
        try:
            driver.switch_to.default_content()
            driver.switch_to.frame(ifrs[0])
            return True
        except Exception:
            return False
    driver.switch_to.default_content()
    return True

def js_set_value(driver, element, value):
    driver.execute_script("const el=arguments[0]; const v=arguments[1]; el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true}));", element, value)
