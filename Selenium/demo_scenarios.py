"""Run behavior-risk scenarios against the TDBehavior Web test demo."""
import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from importlib.util import find_spec
from pathlib import Path
from shutil import which
from tempfile import NamedTemporaryFile, TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile
from urllib.parse import urlsplit

if find_spec("selenium") is None:
    local_python = Path(__file__).resolve().parent / ".venv" / "bin" / "python"
    if local_python.is_file() and os.environ.get("TD_DEMO_LOCAL_PYTHON") != "1":
        os.execve(local_python, [str(local_python), *sys.argv],
                  {**os.environ, "TD_DEMO_LOCAL_PYTHON": "1"})
    raise SystemExit(
        "当前 Python 未安装 Selenium。请按 README.md 创建 Selenium/.venv 并安装依赖。"
    )

from selenium import webdriver
from selenium.common.exceptions import NoSuchDriverException, NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.safari.service import Service as SafariService
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.command import Command
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_DEMO = (Path(__file__).resolve().parents[1] / "index.html").as_uri()
ANDROID_DEMO_DIR = "/sdcard/Android/data/com.android.chrome/files/Download/TDBehaviorTestDemo-web"


def deploy_android_demo(serial, device_dir):
    # Chrome on Android 11 can read its own external files directory.
    if not device_dir.startswith("/sdcard/Android/data/com.android.chrome/files/") or ".." in device_dir.split("/"):
        raise SystemExit("--device-dir 必须位于 Chrome 的 /sdcard/Android/data/com.android.chrome/files/ 目录下")
    adb = ["adb", "-s", serial] if serial else ["adb", "-d"]
    root = Path(__file__).resolve().parents[2]
    files = [
        (root / "TDBehaviorTestDemo-web" / name, f"demo/{name}")
        for name in ("index.html", "style.css", "app.js", "performance.js", "DemoConfig.js",
                     "TDBehavior_TEST_SYNTHETIC_liveness_replay.mp4")
    ]
    files += [(root / "dist" / name, f"dist/{name}")
              for name in ("tdbehavior.js", "demo-decrypt.js")]
    files += [(root / "TDBehaviorTestDemo-web" / "assets" / "face" / name,
               f"demo/assets/face/{name}")
              for name in ("close.png", "ocr_tip1.png", "ocr_tip2.png", "ocr_tip3.png")]
    missing = [str(path) for path, _ in files if not path.is_file()]
    if missing:
        raise SystemExit("缺少部署文件：" + ", ".join(missing))
    try:
        subprocess.run([*adb, "shell", "mkdir", "-p", f"{device_dir}/demo/assets/face",
                        f"{device_dir}/dist"], check=True, timeout=15)
        for source, relative in files:
            subprocess.run([*adb, "push", str(source), f"{device_dir}/{relative}"],
                           check=True, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"部署 Demo 到手机失败：{error}") from error
    print(f"已部署到手机 {device_dir}", flush=True)


@contextmanager
def serve_android_demo(serial):
    # Android Chrome may redirect local file:// pages to a new tab. ADB reverse
    # lets the phone load the same project files over HTTP without public hosting.
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, _format, *_args):
            pass

    root = Path(__file__).resolve().parents[2]
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(root)))
    port = server.server_address[1]
    adb = ["adb", "-s", serial] if serial else ["adb", "-d"]
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run([*adb, "reverse", f"tcp:{port}", f"tcp:{port}"],
                       check=True, capture_output=True, timeout=10)
        url = f"http://127.0.0.1:{port}/TDBehaviorTestDemo-web/index.html"
        print(f"手机测试页 {url}（ADB 反向端口）", flush=True)
        yield url
    finally:
        subprocess.run([*adb, "reverse", "--remove", f"tcp:{port}"],
                       check=False, capture_output=True, timeout=10)
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@contextmanager
def serve_ios_demo():
    try:
        address = subprocess.check_output(["ipconfig", "getifaddr", "en0"], text=True, timeout=5).strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemExit("无法获取 Mac 的 Wi-Fi 地址；请用 --url 指定 iPhone 可访问的 HTTP/HTTPS Demo 地址") from error
    if not address:
        raise SystemExit("Mac 没有 Wi-Fi 地址；请用 --url 指定 iPhone 可访问的 HTTP/HTTPS Demo 地址")

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, _format, *_args):
            pass

    class QuietServer(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            if isinstance(sys.exc_info()[1], ConnectionError):
                return
            super().handle_error(request, client_address)

    root = Path(__file__).resolve().parents[2]
    server = QuietServer((address, 0), partial(QuietHandler, directory=str(root)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://{address}:{server.server_address[1]}/TDBehaviorTestDemo-web/index.html"
        print(f"iPhone 测试页 {url}", flush=True)
        yield url
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def installed_chrome_version(options):
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if sys.platform != "darwin" or not chrome.is_file():
        return None
    options.binary_location = str(chrome)
    try:
        output = subprocess.check_output([str(chrome), "--version"], text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"\b(\d+\.\d+\.\d+\.\d+)\b", output)
    return match[1] if match else None


def chrome_driver_cache():
    return Path(os.environ.get("SE_CACHE_PATH") or Path.home() / ".cache" / "selenium")


def chrome_driver_path(explicit_path, version):
    if explicit_path:
        return explicit_path
    if version:
        major = version.split(".", 1)[0]
        candidates = sorted(
            chrome_driver_cache().glob(f"chromedriver/mac*/{major}.*/chromedriver"),
            key=lambda path: tuple(int(part) for part in path.parent.name.split("."))
            if all(part.isdigit() for part in path.parent.name.split(".")) else (),
            reverse=True,
        )
        for candidate in candidates:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return which("chromedriver")


def download_macos_chrome_driver(chrome_version):
    architecture = {"arm64": "mac-arm64", "x86_64": "mac-x64"}.get(platform.machine())
    if not chrome_version or not architecture or int(chrome_version.split(".")[0]) < 115:
        raise ValueError("无法为本机 Chrome 版本及架构自动下载驱动")
    build, _ = chrome_version.rsplit(".", 1)
    major = build.split(".", 1)[0]
    release_url = "https://googlechromelabs.github.io/chrome-for-testing/LATEST_RELEASE_"
    try:
        with urlopen(release_url + build, timeout=15) as response:
            version = response.read(128).decode("ascii").strip()
    except HTTPError as error:
        if error.code != 404:
            raise
        with urlopen(release_url + major, timeout=15) as response:
            version = response.read(128).decode("ascii").strip()
    if not re.fullmatch(rf"{major}\.\d+\.\d+\.\d+", version):
        raise ValueError("Chrome for Testing 未返回匹配的驱动版本")
    name = f"chromedriver-{architecture}"
    url = f"https://storage.googleapis.com/chrome-for-testing-public/{version}/{architecture}/{name}.zip"
    folder = chrome_driver_cache() / "chromedriver" / architecture / version
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "chromedriver"
    with urlopen(url, timeout=30) as response, ZipFile(BytesIO(response.read())) as archive:
        with TemporaryDirectory(dir=folder) as temp:
            binary = Path(archive.extract(f"{name}/chromedriver", temp))
            binary.chmod(0o755)
            binary.replace(target)
    return str(target)


def start_chrome(options, explicit_path):
    version = installed_chrome_version(options)
    driver_path = chrome_driver_path(explicit_path, version)
    if driver_path:
        print(f"使用本机 ChromeDriver {driver_path}", flush=True)
        return webdriver.Chrome(service=Service(driver_path), options=options)

    print("未找到本机 ChromeDriver，正在通过 Selenium Manager 查找…", flush=True)
    os.environ.setdefault("SE_TIMEOUT", "15")
    try:
        return webdriver.Chrome(service=Service(), options=options)
    except NoSuchDriverException as error:
        if not version:
            raise SystemExit("无法获取 ChromeDriver，请使用 --chromedriver 指定可执行文件。") from error
        print("Selenium Manager 未能获取驱动，正在按 Chrome 版本从官方源下载…", flush=True)
        try:
            driver_path = download_macos_chrome_driver(version)
        except (OSError, ValueError, BadZipFile, KeyError) as download_error:
            raise SystemExit(
                f"ChromeDriver 下载失败（Chrome {version}）：{download_error}。"
                "请检查网络，或使用 --chromedriver 指定本地驱动。"
            ) from download_error
        print(f"使用已下载的 ChromeDriver {driver_path}", flush=True)
        return webdriver.Chrome(service=Service(driver_path), options=options)


def start_android_chrome(explicit_path, serial):
    adb = ["adb", "-s", serial] if serial else ["adb", "-d"]
    try:
        package = subprocess.check_output(
            [*adb, "shell", "dumpsys", "package", "com.android.chrome"],
            text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"无法连接 Android 设备：{error}") from error
    match = re.search(r"\bversionName=(\d+\.\d+\.\d+\.\d+)", package)
    if not match:
        raise SystemExit("Android 设备未安装可识别版本的 Chrome")
    version = match[1]
    launcher = subprocess.check_output(
        [*adb, "shell", "cmd", "package", "resolve-activity", "--brief", "-a",
         "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
         "-p", "com.android.chrome"], text=True, timeout=10,
    )
    if "com.android.chrome/" not in launcher:
        raise SystemExit(f"手机 Chrome {version} 没有可启动 Activity；请修复或重新安装完整的 Chrome 包后再运行")
    driver_path = chrome_driver_path(explicit_path, version)
    if driver_path and not explicit_path:
        try:
            candidate_version = subprocess.check_output([driver_path, "--version"], text=True, timeout=5)
            if not re.search(rf"ChromeDriver {re.escape(version.split('.')[0])}\.", candidate_version):
                driver_path = None
        except (OSError, subprocess.SubprocessError):
            driver_path = None
    if not driver_path:
        print(f"未找到手机 Chrome {version} 对应的缓存驱动，正在从 Chrome for Testing 自动下载…", flush=True)
        try:
            driver_path = download_macos_chrome_driver(version)
        except (OSError, ValueError, BadZipFile, KeyError) as error:
            raise SystemExit(f"自动下载 ChromeDriver 失败（手机 Chrome {version}）：{error}") from error
    driver_version = subprocess.check_output([driver_path, "--version"], text=True, timeout=5)
    driver_match = re.search(r"ChromeDriver (\d+)\.", driver_version)
    if not driver_match or driver_match[1] != version.split(".")[0]:
        raise SystemExit(f"手机 Chrome {version} 与 {driver_version.strip()} 主版本不一致")
    options = webdriver.ChromeOptions()
    options.add_experimental_option("androidPackage", "com.android.chrome")
    if serial:
        options.add_experimental_option("androidDeviceSerial", serial)
    print(f"手机 Chrome {version}；ChromeDriver {driver_path}", flush=True)
    try:
        return webdriver.Chrome(service=Service(driver_path), options=options)
    except Exception as error:
        raise SystemExit(f"无法启动手机 Chrome {version}：{error}") from error


def ios_device_diagnostic():
    """Report CoreDevice connectivity; Safari's Remote Automation switch is not exposed here."""
    try:
        with NamedTemporaryFile(suffix=".json") as output:
            subprocess.run(
                ["xcrun", "devicectl", "--json-output", output.name, "list", "devices"],
                check=True, capture_output=True, timeout=10,
            )
            devices = json.loads(Path(output.name).read_text())["result"]["devices"]
        phones = [device for device in devices
                  if device.get("hardwareProperties", {}).get("deviceType") == "iPhone"
                  and device.get("connectionProperties", {}).get("pairingState") == "paired"
                  and device.get("connectionProperties", {}).get("tunnelState") != "unavailable"]
        details = []
        for phone in phones:
            connection = phone.get("connectionProperties", {})
            name = phone.get("deviceProperties", {}).get("name", "iPhone")
            details.append(
                f"{name}: {connection.get('transportType', '未知连接方式')}, "
                f"隧道 {connection.get('tunnelState', '未知状态')}"
            )
        if which("idevice_id"):
            try:
                for udid in subprocess.check_output(
                    ["idevice_id", "-l"], text=True, timeout=3,
                ).splitlines():
                    details.append(f"USB 设备 {udid}")
            except (OSError, subprocess.SubprocessError):
                pass
        return "设备状态：" + "；".join(details) + "。" if details else "Mac 当前未发现已配对的 iPhone。"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return "无法从 Xcode 读取 iPhone 连接状态。"


def start_ios_safari(device_udid=None):
    options = webdriver.SafariOptions()
    options.set_capability("platformName", "ios")
    if device_udid:
        options.set_capability("safari:deviceUDID", device_udid)
    for attempt in range(3):
        try:
            return webdriver.Safari(options=options, service=SafariService())
        except WebDriverException as error:
            message = str(error)
            device_unavailable = "Some devices were found, but could not be used" in message
            if ("unexpectedly exited" in message or device_unavailable) and attempt < 2:
                time.sleep(2)
                continue
            if device_unavailable:
                raise SystemExit(
                    f"无法启动 iPhone SafariDriver：{message}\n"
                    f"{ios_device_diagnostic()} 请解锁 iPhone，在 设置 → Safari → 高级 中开启"
                    "“网页检查器”和“远程自动化”；若使用无线连接，请检查同一 Wi-Fi，"
                    "必要时用数据线连接并在手机上信任这台 Mac，然后重试。"
                ) from error
            raise SystemExit(f"无法启动 iPhone SafariDriver：{error}") from error


def describe_ios_session(driver):
    udid = driver.capabilities.get("safari:deviceUDID", "")
    name = driver.capabilities.get("safari:deviceName", "iPhone")
    details = []
    if udid and which("ideviceinfo"):
        for key in ("ProductType", "ProductVersion"):
            try:
                details.append(subprocess.check_output(
                    ["ideviceinfo", "-u", udid, "-k", key],
                    text=True, stderr=subprocess.DEVNULL, timeout=3,
                ).strip())
            except (OSError, subprocess.SubprocessError):
                details = []
                break
    model = {"iPhone8,1": "iPhone 6s"}.get(details[0], details[0]) if details else name
    version = f"iOS {details[1]}" if details else f"Safari {driver.capabilities.get('browserVersion', '未知版本')}"
    print(f"SafariDriver 实际设备：{model}，{version}，UDID {udid or '未知'}", flush=True)


class SafariTouchUnavailable(WebDriverException):
    pass

def page_has_focus(driver):
    return driver.execute_script(
        "return document.hasFocus() && document.visibilityState === 'visible';"
    )


def restore_safari_focus(driver, wait):
    if page_has_focus(driver):
        return
    # Activate the existing Safari app without creating a new browser window.
    subprocess.run(
        ["/usr/bin/open", "-a", "Safari"], check=False, capture_output=True, timeout=5
    )
    if page_has_focus(driver):
        return
    print("等待 Safari 测试页获得焦点。请完成录屏选区并切回测试窗口。", flush=True)
    wait.until(page_has_focus, "Safari 测试页没有获得焦点，请结束录屏选区并切回测试窗口")


def click(driver, wait, selector):
    if driver.capabilities.get("platformName", "").lower() != "ios":
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector))).click()
        return
    element = wait.until(lambda browser: browser.execute_script("""
        const element = document.querySelector(arguments[0]);
        return element && element.getClientRects().length && !element.disabled ? element : null;
    """, selector), f"iPhone 页面上无法操作 {selector}")
    if selector == "#replay" or selector.startswith('#login a[href='):
        driver.execute_script("arguments[0].click()", element)
        return
    # iOS SafariDriver touch actions can arrive without a compatibility click.
    # Its WebDriver element.click() also reloads the page when activating video.
    driver.execute_script("""
        window.tdDemoClickCount = window.tdDemoClickCount || 0;
        arguments[0].addEventListener('click', () => window.tdDemoClickCount++, {once: true});
    """, element)
    before = driver.execute_script("return window.tdDemoClickCount")
    try:
        touch(driver, element)
        if driver.execute_script("return window.tdDemoClickCount") != before:
            return
    except WebDriverException:
        if not getattr(driver, "_td_touch_fallback_reported", False):
            print("iPhone SafariDriver 无法执行触摸动作；场景导航改用页面点击，不计为真实触摸。", flush=True)
            driver._td_touch_fallback_reported = True
    driver.execute_script("arguments[0].click()", element)


def visible(driver, wait, selector):
    if driver.capabilities.get("platformName", "").lower() == "ios":
        return wait.until(lambda browser: browser.execute_script("""
            const element = document.querySelector(arguments[0]);
            return element && element.getClientRects().length ? element : null;
        """, selector), f"iPhone 页面上未显示 {selector}")
    return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, selector)))


def enabled(driver, wait, selector):
    if driver.capabilities.get("platformName", "").lower() == "ios":
        return wait.until(lambda browser: browser.execute_script("""
            const element = document.querySelector(arguments[0]);
            return element && element.getClientRects().length && !element.disabled ? element : null;
        """, selector), f"iPhone 页面上无法操作 {selector}")
    return wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))


def touch(driver, target, *, hold_ms=25):
    x, y = driver.execute_script("""
        const target = arguments[0];
        target.scrollIntoView({block: 'center', behavior: 'instant'});
        const rect = target.getBoundingClientRect();
        return [Math.floor(rect.left + rect.width / 2), Math.floor(rect.top + rect.height / 2)];
    """, target)
    try:
        driver.execute(Command.W3C_ACTIONS, {"actions": [{
            "type": "pointer", "id": "finger", "parameters": {"pointerType": "touch"},
            "actions": [
                {"type": "pointerMove", "origin": "viewport", "x": x, "y": y, "duration": 0},
                {"type": "pointerDown", "button": 0},
                {"type": "pause", "duration": hold_ms},
                {"type": "pointerUp", "button": 0},
            ],
        }]})
    except WebDriverException as error:
        if driver.capabilities.get("platformName", "").lower() == "ios" and not error.msg:
            raise SafariTouchUnavailable(
                f"当前 iPhone SafariDriver（Safari {driver.capabilities.get('browserVersion', '未知版本')}）"
                "触摸动作失败且未提供错误说明。已在 iPhone 6s / Safari 15.6.4 上确认"
                " W3C touch 和 mouse 均返回 HTTP 501；页面脚本不能代替真实触摸。"
            ) from error
        raise


def swipe_up(driver, target):
    x, start_y, end_y = driver.execute_script("""
        const rect = arguments[0].getBoundingClientRect();
        return [Math.floor(rect.left + rect.width / 2), Math.floor(rect.bottom - 25),
            Math.floor(rect.top + 25)];
    """, target)
    actions = [
        {"type": "pointerMove", "origin": "viewport", "x": x, "y": start_y, "duration": 0},
        {"type": "pointerDown", "button": 0},
        {"type": "pointerMove", "origin": "viewport", "x": x, "y": end_y, "duration": 350},
        {"type": "pointerUp", "button": 0},
    ]
    driver.execute(Command.W3C_ACTIONS, {"actions": [{
        "type": "pointer", "id": "scroll-finger", "parameters": {"pointerType": "touch"},
        "actions": actions,
    }]})


def rapid_clicks(driver, target, count=30):
    if driver.capabilities.get("platformName", "").lower() == "ios":
        print("iOS SafariDriver 不支持鼠标指针；已跳过 rapid_click 动作。", flush=True)
        return
    actions = [{"type": "pointerMove", "origin": target, "x": 0, "y": 0, "duration": 0}]
    for _ in range(count):
        actions.extend([
            {"type": "pointerDown", "button": 0},
            {"type": "pause", "duration": 25},
            {"type": "pointerUp", "button": 0},
            {"type": "pause", "duration": 25},
        ])
    driver.execute(Command.W3C_ACTIONS, {"actions": [{
        "type": "pointer", "id": "rapid-click-mouse",
        "parameters": {"pointerType": "mouse"}, "actions": actions,
    }]})


def agree_to_policy(driver, wait, *, straight=False):
    button = (By.CSS_SELECTOR, "#login .privacy")

    def open_policy(browser):
        if browser.capabilities.get("platformName", "").lower() == "ios":
            return browser.execute_script("""
                const element = document.querySelector('#modal[open] .privacy-scroll');
                return element && element.getClientRects().length ? element : null;
            """)
        try:
            return EC.visibility_of_element_located((By.CSS_SELECTOR, "#modal[open] .privacy-scroll"))(browser)
        except NoSuchElementException:
            return False

    if driver.find_element(*button).get_attribute("aria-pressed") == "true":
        return

    policy = open_policy(driver)
    if not policy:
        click(driver, wait, button[1])
        try:
            policy = WebDriverWait(driver, 3).until(open_policy)
        except TimeoutException:
            # A recorder may leave the window unfocused. Retry a native click
            # once, after Safari regains focus and only while no dialog is open.
            try:
                if driver.capabilities.get("browserName", "").lower() == "safari" \
                        and driver.capabilities.get("platformName", "").lower() != "ios":
                    restore_safari_focus(driver, wait)
                else:
                    wait.until(page_has_focus, "请结束录屏区域选取并将测试浏览器切回前台")
                policy = open_policy(driver)
                if not policy and not driver.find_elements(By.CSS_SELECTOR, "#modal[open]"):
                    click(driver, wait, button[1])
                if not policy:
                    policy = WebDriverWait(driver, 3).until(open_policy)
            except TimeoutException as error:
                state = driver.execute_script("""
                    const dialog = document.querySelector('#modal');
                    return {
                        focused: document.hasFocus(),
                        visibility: document.visibilityState,
                        privacyHandler: typeof document.querySelector('#login .privacy')?.onclick === 'function',
                        privacyTemplate: Boolean(document.querySelector('#privacy-policy')),
                        dialogOpen: Boolean(dialog?.open),
                        policyPresent: Boolean(dialog?.querySelector('.privacy-scroll'))
                    };
                """)
                raise TimeoutException(f"点击隐私条款后未显示弹窗，页面状态 {state}") from error
    if straight:
        # Each move travels vertically, with the same X for the entire drag.
        for _ in range(20 if driver.capabilities.get("platformName", "").lower() == "ios" else 12):
            if driver.execute_script("return !document.getElementById('modal-confirm').disabled"):
                break
            if driver.capabilities.get("platformName", "").lower() == "ios":
                swipe_up(driver, policy)
            else:
                height = int(policy.rect["height"])
                step = min(22, height // 12)
                gesture = ActionChains(driver, duration=65).move_to_element_with_offset(policy, 0, step * 3)
                gesture.click_and_hold()
                for _ in range(6):
                    gesture.move_by_offset(0, -step)
                gesture.release().perform()
    else:
        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", policy)
    click(driver, wait, "#modal-confirm")
    if driver.capabilities.get("platformName", "").lower() == "ios":
        wait.until(lambda browser: browser.execute_script("return !document.getElementById('modal').open"))
    else:
        wait.until(EC.invisibility_of_element_located((By.ID, "modal")))


def login(driver, wait, labels, *, input_interval=0.24):
    for field, value in (("account", "testaccount202612250001"), ("password", "testpassword202612250001")):
        element = driver.find_element(By.CSS_SELECTOR, f'#login [name="{field}"]')
        ios_safari = driver.capabilities.get("platformName", "").lower() == "ios"

        def written(expected, seconds=1.5):
            try:
                WebDriverWait(driver, seconds, poll_frequency=0.05).until(
                    lambda _: element.get_property("value") == expected
                )
                return True
            except TimeoutException:
                return False

        if "rhythm_input" in labels and input_interval > 0:
            for index, char in enumerate(value, start=1):
                started = time.monotonic()
                element.send_keys(char)
                if ios_safari and not written(value[:index]):
                    # Safari can deliver input after keyup. Wait before retrying so
                    # an asynchronously inserted character is not typed twice.
                    if not written(value[:index], 0.7) and element.get_property("value") == value[:index - 1]:
                        element.send_keys(char)
                        print(f"iPhone SafariDriver 重试 {field} 的第 {index} 个字符", flush=True)
                    if not written(value[:index]):
                        raise SystemExit(
                            f"iPhone SafariDriver 未能写入 {field} 的第 {index} 个字符。"
                            "已等待输入事件并重试真实 WebDriver 键入，输入框值仍不符合预期。"
                            "WebKit 问题：https://bugs.webkit.org/show_bug.cgi?id=322938"
                        )
                time.sleep(max(0, input_interval - (time.monotonic() - started)))
        else:
            element.send_keys(value)
        if not (written(value) if ios_safari else element.get_property("value") == value):
            if ios_safari:
                raise SystemExit(
                    f"iPhone SafariDriver 未能写入 {field}。WebDriver 键入命令可能只产生按键事件，"
                    "不产生真实文本输入；请使用支持原生键盘输入的 iOS 设备自动化工具。"
                    "WebKit 问题：https://bugs.webkit.org/show_bug.cgi?id=322938"
                )
            raise RuntimeError(f"WebDriver could not type into {field}")
    if ios_safari and "straight_mouse_moving" in labels:
        print("iPhone Safari 不提供鼠标移动事件；straight_mouse_moving 标签需在电脑浏览器测试。", flush=True)
    agree_to_policy(driver, wait, straight=not ios_safari)
    click(driver, wait, "#login button[type='submit'], #login form > button:not([type])")


def ticket(driver, wait, labels):
    click(driver, wait, '#login a[href="#ticket"]')
    if driver.capabilities.get("platformName", "").lower() == "ios":
        time.sleep(2)  # Let Safari finish its hash navigation before pointer actions.
    order = visible(driver, wait, "#order")
    if {"rapid_touch", "repeat_touch", "same_touch"} & set(labels):
        wait.until(lambda _: driver.execute_script("""
            const button = document.getElementById('order');
            return !button.disabled || /Tickets available in [12]s/.test(button.textContent);
        """))
        # Keep the burst on one fixed control without opening payment mid-burst.
        driver.execute_script("""
            const order = arguments[0];
            window.tdBurstGuard = event => event.stopImmediatePropagation();
            order.addEventListener('click', window.tdBurstGuard, true);
        """, order)
        try:
            for _ in range(50):
                touch(driver, order)
            if "center_click" in labels:
                enabled(driver, wait, "#order")
                rapid_clicks(driver, order)
        finally:
            driver.execute_script("arguments[0].removeEventListener('click', window.tdBurstGuard, true);", order)
    enabled(driver, wait, "#order")
    mobile_touch = "center_touch" in labels or driver.capabilities.get("platformName", "").lower() in ("android", "ios")
    if mobile_touch and driver.capabilities.get("platformName", "").lower() != "ios":
        touch(driver, order)
    else:
        click(driver, wait, "#order")
    wait.until(EC.text_to_be_present_in_element((By.ID, "modal-title"), "Order Ready"))
    if mobile_touch and driver.capabilities.get("platformName", "").lower() != "ios":
        touch(driver, driver.find_element(By.ID, "modal-confirm"))
    else:
        click(driver, wait, "#modal-confirm")


def face(driver, wait, video):
    click(driver, wait, '#login a[href="#face"]')
    if driver.capabilities.get("platformName", "").lower() == "ios":
        time.sleep(2)  # A pending Safari route update otherwise resets the replay.
    if video:
        driver.find_element(By.ID, "replay-file").send_keys(str(video))
    else:
        click(driver, wait, "#replay")
    wait.until(lambda browser: browser.execute_script(
        "return !document.getElementById('liveness-stage')?.hidden;"
    ), "活体界面没有启动")
    WebDriverWait(driver, 20).until(lambda browser: browser.execute_script("""
        const modal = document.querySelector('#modal');
        if (!modal?.open || document.querySelector('#modal-title')?.textContent !== 'Face verification failed') return null;
        return Boolean(document.querySelector('#modal-content pre'));
    """), "模拟活体未完成，未出现识别结果")
    click(driver, wait, "#modal-confirm")
    wait.until(lambda browser: browser.execute_script("""
        const modal = document.querySelector('#modal');
        return modal?.open && ['Face verification failed · Risk result',
            'Unable to complete risk check', 'Behavior collection'].includes(
                document.querySelector('#modal-title')?.textContent);
    """), "确认识别结果后未显示风险查询结果")


def scroll_result_to_bottom(driver, speed):
    # Scroll the result pane, leaving the dialog open for inspection.
    state = driver.execute_async_script("""
        const done = arguments[arguments.length - 1];
        const pane = document.querySelector('#modal[open] #modal-content');
        if (!pane) return done({error: 'result dialog is closed'});
        const start = pane.scrollTop;
        const bottom = Math.max(0, pane.scrollHeight - pane.clientHeight);
        if (bottom <= start + 1) return done({remaining: 0});
        const duration = Math.min(24000, (bottom - start) / arguments[0] * 1000);
        const began = performance.now();
        function advance(now) {
            const progress = Math.min(1, (now - began) / duration);
            pane.scrollTop = start + (bottom - start) * progress;
            if (progress < 1) requestAnimationFrame(advance);
            else done({remaining: Math.max(0, bottom - pane.scrollTop)});
        }
        requestAnimationFrame(advance);
    """, speed)
    if state.get("error") or state.get("remaining", 0) > 2:
        raise RuntimeError(f"风险结果弹窗未滚动到底部：{state}")


def run(*labels):
    parser = argparse.ArgumentParser(description=f"TDBehavior Demo scenario for {', '.join(labels)}")
    parser.add_argument("--url", help="Demo URL; Android defaults to deploying local files")
    parser.add_argument("--browser", choices=("chrome", "safari", "ios-safari", "android-chrome"), default="chrome")
    parser.add_argument("--chromedriver", help="Optional path to a matching ChromeDriver")
    parser.add_argument("--device-serial", help="Android device serial from adb devices")
    parser.add_argument("--ios-device-udid", help="Select an iPhone for SafariDriver (from idevice_id -l)")
    parser.add_argument("--device-dir", default=ANDROID_DEMO_DIR,
                        help="Android Chrome demo directory (default: Chrome's external files directory)")
    parser.add_argument("--video", type=Path, help="Local test video for the stationary_face preview")
    parser.add_argument("--hold", action=argparse.BooleanOptionalAction, default=True,
                        help="Wait for Enter before closing the browser by default")
    parser.add_argument("--startup-wait", type=int, default=0, metavar="SECONDS",
                        help="Wait after the test page is ready (default: 0 seconds)")
    parser.add_argument("--result-scroll-speed", type=int, default=180, metavar="PX_PER_SECOND",
                        help="Scroll risk result to bottom at this speed (default: 180 CSS pixels/s)")
    parser.add_argument("--headless", action="store_true", help="Run Chrome without a visible window")
    if "rhythm_input" in labels:
        parser.add_argument("--input-interval-ms", type=int, default=280,
                            help="Target interval between keys; 0 sends each field in one call")
    args = parser.parse_args()
    if args.startup_wait < 0:
        parser.error("--startup-wait must be nonnegative")
    if args.result_scroll_speed <= 0:
        parser.error("--result-scroll-speed must be positive")
    interval_ms = getattr(args, "input_interval_ms", 280)
    if interval_ms < 0:
        parser.error("--input-interval-ms must be nonnegative")
    if args.video and ("stationary_face" not in labels or not args.video.is_file()):
        parser.error("--video requires an existing file and stationary_face")
    if args.browser != "chrome" and args.headless:
        parser.error("--headless is only supported with desktop Chrome")
    if args.ios_device_udid and args.browser != "ios-safari":
        parser.error("--ios-device-udid requires --browser ios-safari")
    if args.browser in ("ios-safari", "android-chrome") and args.url \
            and urlsplit(args.url).scheme not in ("http", "https"):
        parser.error("--url must be a phone-accessible HTTP or HTTPS address")
    with ExitStack() as stack:
        if args.browser == "android-chrome" and not args.url:
            deploy_android_demo(args.device_serial, args.device_dir)
            url = stack.enter_context(serve_android_demo(args.device_serial))
        elif args.browser == "ios-safari" and not args.url:
            url = stack.enter_context(serve_ios_demo())
        else:
            url = args.url or DEFAULT_DEMO
        print(f"正在启动 {args.browser} 浏览器…", flush=True)
        if args.browser == "safari":
            driver = webdriver.Safari()
        elif args.browser == "ios-safari":
            driver = start_ios_safari(args.ios_device_udid)
        elif args.browser == "android-chrome":
            driver = start_android_chrome(args.chromedriver, args.device_serial)
        else:
            options = webdriver.ChromeOptions()
            if args.headless:
                options.add_argument("--headless=new")
            driver = start_chrome(options, args.chromedriver)
        stack.enter_context(driver)
        if args.browser == "ios-safari":
            describe_ios_session(driver)
        print("浏览器会话已建立，正在打开测试页…", flush=True)
        wait = WebDriverWait(driver, 30)
        driver.get(url.split("#", 1)[0] + "#login")
        wait.until(EC.visibility_of_element_located((By.ID, "login")))
        if args.browser == "android-chrome":
            loaded = driver.execute_script("return typeof window.TDBehavior !== 'undefined' && typeof window.runPerformance === 'function'")
            if not loaded:
                raise SystemExit("手机页面已打开，但 SDK 或 Demo 脚本未加载。Android Chrome 可能限制本地 file:// 子资源，请改用 --url 指定 HTTP/HTTPS 测试页")
        if args.startup_wait:
            print(f"测试页已打开。{args.startup_wait} 秒后开始自动操作，请选取浏览器窗口并开始录制。", flush=True)
            time.sleep(args.startup_wait)
        if args.browser == "safari":
            restore_safari_focus(driver, wait)
        try:
            if args.browser == "ios-safari" and "straight_scroll" in labels \
                    and not {"rapid_input", "rhythm_input"} & set(labels):
                agree_to_policy(driver, wait, straight=True)
                ticket(driver, wait, labels)
            elif {"rapid_input", "rhythm_input", "straight_scroll"} & set(labels):
                login(driver, wait, labels, input_interval=interval_ms / 1000)
            elif "stationary_face" in labels:
                face(driver, wait, args.video.resolve() if args.video else None)
            else:
                ticket(driver, wait, labels)
        except SafariTouchUnavailable as error:
            raise SystemExit(error.msg) from error
        result = wait.until(lambda browser: browser.execute_script("""
            const pre = document.querySelector('#modal[open] #modal-content pre');
            if (pre) return {text: pre.textContent, failed: pre.hasAttribute('data-risk-error')};
            const title = document.querySelector('#modal[open] #modal-title');
            return title?.textContent === 'Behavior collection'
                ? {text: document.getElementById('modal-content').textContent, failed: true} : null;
        """), "Demo did not show a collection result")
        print(result["text"])
        scroll_result_to_bottom(driver, args.result_scroll_speed)
        if args.hold and sys.stdin.isatty():
            input("Press Enter to close the browser. ")
        return 1 if result["failed"] else 0
