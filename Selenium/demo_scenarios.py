"""Run behavior-risk scenarios against the TDBehavior Web test demo."""
import argparse
import os
import sys
import time
from importlib.util import find_spec
from pathlib import Path

if find_spec("selenium") is None:
    local_python = Path(__file__).resolve().parent / ".venv" / "bin" / "python"
    if local_python.is_file() and os.environ.get("TD_DEMO_LOCAL_PYTHON") != "1":
        os.execve(local_python, [str(local_python), *sys.argv],
                  {**os.environ, "TD_DEMO_LOCAL_PYTHON": "1"})
    raise SystemExit(
        "当前 Python 未安装 Selenium。请按 README.md 创建 Selenium/.venv 并安装依赖。"
    )

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.command import Command
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_DEMO = (Path(__file__).resolve().parents[1] / "index.html").as_uri()


def click(wait, selector):
    wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector))).click()


def touch(driver, target, *, hold_ms=25):
    x, y = driver.execute_script("""
        const target = arguments[0];
        target.scrollIntoView({block: 'center', behavior: 'instant'});
        const rect = target.getBoundingClientRect();
        return [Math.floor(rect.left + rect.width / 2), Math.floor(rect.top + rect.height / 2)];
    """, target)
    driver.execute(Command.W3C_ACTIONS, {"actions": [{
        "type": "pointer", "id": "finger", "parameters": {"pointerType": "touch"},
        "actions": [
            {"type": "pointerMove", "origin": "viewport", "x": x, "y": y, "duration": 0},
            {"type": "pointerDown", "button": 0},
            {"type": "pause", "duration": hold_ms},
            {"type": "pointerUp", "button": 0},
        ],
    }]})


def agree_to_policy(driver, wait, *, straight=False):
    click(wait, "#login .privacy")
    policy = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".privacy-scroll")))
    if straight:
        # Each move travels vertically, with the same X for the entire drag.
        for _ in range(12):
            if driver.find_element(By.ID, "modal-confirm").is_enabled():
                break
            height = int(policy.rect["height"])
            step = min(22, height // 12)
            gesture = ActionChains(driver, duration=65).move_to_element_with_offset(policy, 0, step * 3)
            gesture.click_and_hold()
            for _ in range(6):
                gesture.move_by_offset(0, -step)
            gesture.release().perform()
    else:
        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", policy)
    click(wait, "#modal-confirm")
    wait.until(EC.invisibility_of_element_located((By.ID, "modal")))


def login(driver, wait, labels, *, input_interval=0.24):
    for field, value in (("account", "testaccount202612250001"), ("password", "testpassword202612250001")):
        element = driver.find_element(By.CSS_SELECTOR, f'#login [name="{field}"]')
        if "rhythm_input" in labels and input_interval > 0:
            for char in value:
                started = time.monotonic()
                element.send_keys(char)
                time.sleep(max(0, input_interval - (time.monotonic() - started)))
        else:
            element.send_keys(value)
        if element.get_property("value") != value:
            raise RuntimeError(f"WebDriver could not type into {field}")
    agree_to_policy(driver, wait, straight=True)
    click(wait, "#login button[type='submit'], #login form > button:not([type])")


def ticket(driver, wait, labels):
    click(wait, '#login a[href="#ticket"]')
    order = wait.until(EC.visibility_of_element_located((By.ID, "order")))
    if {"rapid_touch", "repeat_touch"} & set(labels) or labels == ("same_touch",):
        wait.until(lambda _: order.is_enabled() or order.text.startswith("Tickets available in 2s")
                   or order.text.startswith("Tickets available in 1s"))
        # Keep the burst on one fixed control without opening payment mid-burst.
        driver.execute_script("""
            const order = arguments[0];
            window.tdBurstGuard = event => event.stopImmediatePropagation();
            order.addEventListener('click', window.tdBurstGuard, true);
        """, order)
        try:
            for _ in range(50):
                touch(driver, order)
        finally:
            driver.execute_script("arguments[0].removeEventListener('click', window.tdBurstGuard, true);", order)
    wait.until(EC.element_to_be_clickable((By.ID, "order")))
    if "center_touch" in labels:
        touch(driver, order)
    else:
        order.click()
    wait.until(EC.text_to_be_present_in_element((By.ID, "modal-title"), "Order Ready"))
    if "center_touch" in labels:
        touch(driver, driver.find_element(By.ID, "modal-confirm"))
    else:
        click(wait, "#modal-confirm")


def face(driver, wait, video):
    click(wait, '#login a[href="#face"]')
    if video:
        driver.find_element(By.ID, "replay-file").send_keys(str(video))
        wait.until(lambda _: driver.execute_script("""
            const preview = document.getElementById('preview');
            return !preview.hidden && preview.readyState >= 2;
        """))
        time.sleep(3)
    click(wait, "#camera")
    click(wait, "#face-collect")


def run(*labels):
    parser = argparse.ArgumentParser(description=f"TDBehavior Demo scenario for {', '.join(labels)}")
    parser.add_argument("--url", default=DEFAULT_DEMO, help="TDBehaviorTestDemo-web index.html URL")
    parser.add_argument("--browser", choices=("chrome", "safari"), default="chrome")
    parser.add_argument("--chromedriver", help="Optional path to a matching ChromeDriver")
    parser.add_argument("--video", type=Path, help="Local test video for the stationary_face preview")
    parser.add_argument("--hold", action=argparse.BooleanOptionalAction, default=True,
                        help="Wait for Enter before closing the browser by default")
    parser.add_argument("--headless", action="store_true", help="Run Chrome without a visible window")
    if "rhythm_input" in labels:
        parser.add_argument("--input-interval-ms", type=int, default=240,
                            help="Target interval between keys; 0 sends each field in one call")
    args = parser.parse_args()
    interval_ms = getattr(args, "input_interval_ms", 240)
    if interval_ms < 0:
        parser.error("--input-interval-ms must be nonnegative")
    if args.video and ("stationary_face" not in labels or not args.video.is_file()):
        parser.error("--video requires an existing file and stationary_face")
    if args.browser == "safari" and args.headless:
        parser.error("--headless is only supported with Chrome")
    if args.browser == "safari":
        driver = webdriver.Safari()
    else:
        options = webdriver.ChromeOptions()
        if args.headless:
            options.add_argument("--headless=new")
        driver = webdriver.Chrome(service=Service(args.chromedriver), options=options)
    with driver:
        wait = WebDriverWait(driver, 30)
        driver.get(args.url.split("#", 1)[0] + "#login")
        wait.until(EC.visibility_of_element_located((By.ID, "login")))
        if {"rapid_input", "rhythm_input", "straight_scroll"} & set(labels):
            login(driver, wait, labels, input_interval=interval_ms / 1000)
        elif "stationary_face" in labels:
            face(driver, wait, args.video.resolve() if args.video else None)
        else:
            ticket(driver, wait, labels)
        result = wait.until(lambda browser: browser.execute_script("""
            const pre = document.querySelector('#modal[open] #modal-content pre');
            if (pre) return {text: pre.textContent, failed: pre.hasAttribute('data-risk-error')};
            const title = document.querySelector('#modal[open] #modal-title');
            return title?.textContent === 'Behavior collection'
                ? {text: document.getElementById('modal-content').textContent, failed: true} : null;
        """), "Demo did not show a collection result")
        print(result["text"])
        if args.hold and sys.stdin.isatty():
            input("Press Enter to close the browser. ")
        return 1 if result["failed"] else 0
