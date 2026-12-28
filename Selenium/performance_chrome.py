"""Measure the same Demo performance suite with SDK disabled and enabled."""
import argparse
import json
import re
import statistics
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

import subprocess
from demo_scenarios import start_chrome, start_android_chrome, start_ios_safari
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def cdp_metrics(driver):
    return {item['name']: item['value'] for item in
            driver.execute_cdp_cmd('Performance.getMetrics', {})['metrics']}


def test_url(url, baseline, sensor_mode):
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.pop('baseline', None)
    query.pop('sensorMode', None)
    if baseline:
        query['baseline'] = '1'
    if sensor_mode == 'real':
        query['sensorMode'] = 'real'
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), 'performance'))


def restore_online_demo(driver, root, url):
    """Repair missing /dist assets inside this Safari session; do not change the server."""
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc != 'www.princekin6.com' or \
            parts.path != '/TDBehaviorTestDemo-web/index.html':
        raise RuntimeError('Session asset repair is limited to the verified test Demo URL')
    local_html = (root / 'TDBehaviorTestDemo-web/index.html').read_text()
    with urlopen('https://www.princekin6.com/TDBehaviorTestDemo-web/index.html', timeout=15) as response:
        if response.read().decode() != local_html:
            raise RuntimeError('Online Demo HTML differs from local HTML; cannot repair assets safely')
    html = re.sub(r'<script\b[^>]*></script>', '', local_html)
    driver.execute_script('document.open();document.write(arguments[0]);document.close()', html)
    for path in ('dist/tdbehavior.min.js', 'dist/demo-decrypt.js'):
        driver.execute_script('const script=document.createElement("script");'
                              'script.textContent=arguments[0];document.head.appendChild(script)',
                              (root / path).read_text())
    for name in ('DemoConfig.js', 'performance.js', 'app.js'):
        src = f'https://www.princekin6.com/TDBehaviorTestDemo-web/{name}'
        loaded = driver.execute_async_script(
            'const done=arguments[arguments.length-1];const script=document.createElement("script");'
            'script.src=arguments[0];script.onload=()=>done(true);script.onerror=()=>done(false);'
            'document.head.appendChild(script)', src)
        if not loaded:
            raise RuntimeError(f'Online Demo script failed to load: {name}')


def run_once(url, baseline, chromedriver, browser, serial, ios_udid, sensor_mode,
             root, repair_online_assets):
    options = webdriver.ChromeOptions()
    options.add_argument('--window-size=1280,900')
    with (start_android_chrome(chromedriver, serial) if browser == 'android-chrome'
          else start_ios_safari(ios_udid) if browser == 'ios-safari'
          else start_chrome(options, chromedriver)) as driver:
        driver.get(test_url(url, baseline, sensor_mode))
        if repair_online_assets:
            restore_online_demo(driver, root, url)
        wait = WebDriverWait(driver, 100)
        secure_context = driver.execute_script('return window.isSecureContext')
        if browser == 'ios-safari' and sensor_mode == 'real' and not secure_context:
            raise RuntimeError('iPhone Safari motion sensors require a trusted HTTPS page or iPhone localhost; this URL is not a secure context')
        wait.until(lambda browser: browser.execute_script(
            "return document.getElementById('run') && window.TDBehavior?.sdkVersion() === '1.6.0'"
        ))
        if sensor_mode == 'real':
            if browser == 'ios-safari':
                # SafariDriver's pointer click is a no-op on this iPhone; keyboard
                # activation produces a trusted click on a focused button.
                driver.execute_script("document.getElementById('motion-permission').focus()")
                driver.find_element(By.ID, 'motion-permission').send_keys(Keys.ENTER)
                def real_motion_received(browser):
                    status = browser.find_element(By.ID, 'motion-permission-status').text
                    return status if status.startswith('Real motion reading received:') else False

                try:
                    permission_status = WebDriverWait(driver, 20).until(real_motion_received)
                except TimeoutException as error:
                    status = driver.find_element(By.ID, 'motion-permission-status').text
                    raise RuntimeError(f'iPhone Safari did not grant real motion readings: {status}. '
                                       'Grant this HTTPS origin motion permission in ordinary Safari, then retry.') from error
            else:
                driver.find_element(By.ID, 'motion-permission').click()
                permission_status = driver.find_element(By.ID, 'motion-permission-status').text
        else:
            permission_status = None
        if browser != 'ios-safari':
            driver.execute_cdp_cmd('Performance.enable', {})
            before = cdp_metrics(driver)
        if browser == 'ios-safari':
            driver.execute_script("document.getElementById('run').click()")
        else:
            driver.find_element(By.ID, 'run').click()
        try:
            wait.until(lambda browser: browser.find_element(By.ID, 'run').is_enabled()
                       and browser.find_element(By.ID, 'perf-progress').get_attribute('value')
                       == browser.find_element(By.ID, 'perf-progress').get_attribute('max'))
        except TimeoutException as error:
            state = driver.execute_script("return {status:document.getElementById('perf-status').textContent, "
                                          "progress:document.getElementById('perf-progress').value, "
                                          "maximum:document.getElementById('perf-progress').max, "
                                          "running:document.getElementById('run').disabled, "
                                          "modal:document.getElementById('modal').open}")
            raise RuntimeError(f'Performance suite did not complete: {state}') from error
        status = driver.find_element(By.ID, 'perf-status').text
        if not status.startswith('Completed'):
            raise RuntimeError(f'Performance suite failed: {status}')
        after = cdp_metrics(driver) if browser != 'ios-safari' else None
        if browser == 'ios-safari':
            driver.execute_script("document.getElementById('details').click()")
        else:
            driver.find_element(By.ID, 'details').click()
        result = json.loads(driver.find_element(By.CSS_SELECTOR, '#modal-content pre').text)
        if result['sdk_enabled'] == baseline:
            raise RuntimeError('Baseline/SDK mode mismatch')
        collection = result.get('collection')
        if not baseline and (not collection or collection['code'] != 0):
            raise RuntimeError(f'SDK collect failed: {collection}')
        metrics = (collection or {}).get('metrics') or {}
        coverage = result.get('coverage')
        if browser != 'ios-safari' and not baseline and (not coverage or any(not isinstance(count, (int, float)) or count <= 0
                                             for count in coverage.values())):
            raise RuntimeError(f'Event category missing from collect: {coverage}')
        if browser == 'ios-safari' and sensor_mode == 'real':
            motion = next(item for item in result['scenarios'] if item['name'] == 'motion_sensors_12')
            if motion.get('observedByDemo', 0) <= 0:
                raise RuntimeError('Safari permission was reported, but no real devicemotion events were observed')
            if not baseline and (metrics.get('gyroscope_total_events_count', 0) <= 0 or
                                 metrics.get('accelerometer_total_events_count', 0) <= 0):
                raise RuntimeError('Safari received motion events, but gyroscope/accelerometer metrics are missing')
        return {
            'mode': 'baseline' if baseline else 'sdk',
            'sensor_mode': sensor_mode,
            'session_asset_repair': repair_online_assets,
            'secure_context': secure_context,
            'browser_version': driver.capabilities.get('browserVersion'),
            'permission_status': permission_status,
            'sdk_version': result.get('sdk_version'),
            'suite_wall_ms': result['suite_wall_ms'],
            'overall': result['overall'],
            'heap_change_bytes': result['heapChangeBytes'],
            'slow_frame_time_ms': result['slowFrameTimeMs'],
            'main_thread_task_ms': round(1000 * (after.get('TaskDuration', 0) - before.get('TaskDuration', 0)), 2)
                if after is not None else None,
            'collect_call_ms': next((item.get('callMs') for item in result['scenarios']
                                     if item['name'] == 'collect_sync'), None),
            'collect_code': collection['code'] if collection else None,
            'coverage': coverage,
            'collection_counts': {name: metrics.get(name) for name in (
                'touch_total_events_count', 'click_total_events_count', 'scroll_total_events_count',
                'text_input_total_events_count', 'keyboard_total_keys_pressed_count',
                'application_as_background_count', 'application_as_foreground_count',
                'device_orientation_count', 'scale_total_events_count',
                'gyroscope_total_events_count', 'accelerometer_total_events_count')},
            'scenarios': result['scenarios'],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=5)
    parser.add_argument('--chromedriver')
    parser.add_argument('--browser', choices=('chrome', 'android-chrome', 'ios-safari'), default='chrome')
    parser.add_argument('--device-serial')
    parser.add_argument('--ios-device-udid')
    parser.add_argument('--host-ip', help='Mac address reachable from the iPhone')
    parser.add_argument('--url', help='HTTPS URL of this same Demo, when testing iPhone Safari')
    parser.add_argument('--repair-online-assets', action='store_true',
                        help='Repair the verified online Demo\'s missing /dist assets in Safari session only')
    parser.add_argument('--sensor-mode', choices=('real', 'simulated'),
                        help='Real sensor readings or simulated motion events. Defaults to real on mobile.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')
    sensor_mode = args.sensor_mode or ('real' if args.browser != 'chrome' else 'simulated')
    root = Path(__file__).resolve().parents[2]
    server = ThreadingHTTPServer(('0.0.0.0' if args.browser == 'ios-safari' else '127.0.0.1', 0),
                                 partial(QuietHandler, directory=str(root)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host = args.host_ip if args.browser == 'ios-safari' else '127.0.0.1'
    if args.browser == 'ios-safari' and not host:
        host = subprocess.check_output(['ipconfig', 'getifaddr', 'en0'], text=True).strip()
    url = args.url or f'http://{host}:{server.server_address[1]}/TDBehaviorTestDemo-web/index.html'
    if args.browser == 'android-chrome':
        command = ['adb'] + (['-s', args.device_serial] if args.device_serial else [])
        subprocess.run(command + ['reverse', f'tcp:{server.server_address[1]}', f'tcp:{server.server_address[1]}'], check=True)
    results = []
    try:
        for index in range(args.runs):
            for baseline in (True, False):
                result = run_once(url, baseline, args.chromedriver, args.browser,
                                  args.device_serial, args.ios_device_udid, sensor_mode,
                                  root, args.repair_online_assets)
                results.append(result)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
                print(f"{index + 1}/{args.runs} {result['mode']}: "
                      f"{result['suite_wall_ms']}ms, P95 {result['overall']['p95_ms']:.2f}ms, "
                      f"collect {result['collect_code']}", flush=True)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        if args.browser == 'android-chrome':
            subprocess.run(command + ['reverse', '--remove', f'tcp:{server.server_address[1]}'], check=False)
    for mode in ('baseline', 'sdk'):
        group = [item for item in results if item['mode'] == mode]
        print(f"median {mode}: wall {statistics.median(item['suite_wall_ms'] for item in group)}ms", flush=True)


if __name__ == '__main__':
    main()
