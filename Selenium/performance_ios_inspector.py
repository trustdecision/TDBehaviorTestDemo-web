"""Run the online real-sensor Demo in an authorized ordinary iPhone Safari tab.

Web Inspector attaches to the user's existing Safari tab, retaining the motion
sensor permission that SafariDriver automation sessions do not inherit.
"""
import argparse
import asyncio
import json
import re
import statistics
from pathlib import Path
from urllib.request import urlopen

from pymobiledevice3.cli.webinspector import webinspector_service
from pymobiledevice3.lockdown import create_using_usbmux


URL = 'https://www.princekin6.com/TDBehaviorTestDemo-web/index.html#performance'
ROOT = Path(__file__).resolve().parents[2]


async def evaluate(session, expression):
    return await session.runtime_evaluate(expression, return_by_value=True)


async def restore_demo(session, baseline):
    local_html = (ROOT / 'TDBehaviorTestDemo-web/index.html').read_text()
    with urlopen(URL.split('#')[0], timeout=15) as response:
        online_html = response.read().decode()
        if online_html != local_html:
            raise RuntimeError('Online index.html differs from the local Demo; cannot compare safely')
    if 'https://static.trustdecision.com/tdbh/tdbehavior.min.js' not in online_html:
        raise RuntimeError('Online Demo is not the expected SDK-toggle build')
    await evaluate(session, 'window.TDBehavior?.stop?.()')
    query = '?sensorMode=real&sdk=off' if baseline else '?sensorMode=real&sdk=on'
    target = URL.split('#')[0] + query + '#performance'
    # A full navigation is required: document.write keeps the old SDK global
    # alive, making an apparent baseline still contain the SDK code.
    try:
        await evaluate(session, 'location.replace(' + json.dumps(target) + ')')
    except Exception:
        pass  # The old document may detach while the navigation completes.
    for _ in range(60):
        try:
            ready = await evaluate(session, '''Boolean(
                location.href === ''' + json.dumps(target) + ''' &&
                typeof document.getElementById('run')?.onclick === 'function' &&
                ''' + ('!window.TDBehavior' if baseline else
                       "window.TDBehavior?.sdkVersion?.() === '1.6.0'") + ')')
        except Exception:
            ready = False
        if ready:
            break
        await asyncio.sleep(.25)
    else:
        raise RuntimeError('Online Demo failed to reload in the selected SDK integration mode')
    state = await evaluate(session, '''JSON.stringify({
        sdk:window.TDBehavior?.sdkVersion(),
        secure:isSecureContext,
        run:typeof document.getElementById('run').onclick,
        baseline:new URLSearchParams(location.search).get('sdk') === 'off'
    })''')
    parsed = json.loads(state)
    if parsed.get('sdk') != (None if baseline else '1.6.0') or not parsed['secure'] or parsed['run'] != 'function':
        raise RuntimeError(f'Online Demo initialization failed: {parsed}')


async def real_motion_probe(session, seconds=4):
    await evaluate(session, '''(() => {
        window.__tdRealMotion = {total:0,gyroscope:0,accelerometer:0};
        window.__tdRealMotionListener = event => {
            const counts = window.__tdRealMotion;
            counts.total++;
            const rotation = event.rotationRate;
            const gravity = event.accelerationIncludingGravity;
            if (rotation && [rotation.alpha,rotation.beta,rotation.gamma].some(Number.isFinite)) counts.gyroscope++;
            if (gravity && [gravity.x,gravity.y,gravity.z].some(Number.isFinite)) counts.accelerometer++;
        };
        window.addEventListener('devicemotion', window.__tdRealMotionListener);
    })()''')
    await asyncio.sleep(seconds)
    counts = json.loads(await evaluate(session, 'JSON.stringify(window.__tdRealMotion)'))
    await evaluate(session, 'window.removeEventListener("devicemotion",window.__tdRealMotionListener)')
    return counts


async def run_suite(session, baseline, browser):
    await restore_demo(session, baseline)
    probe = await real_motion_probe(session)
    print('Real devicemotion probe:', probe, flush=True)
    if probe['gyroscope'] <= 0 or probe['accelerometer'] <= 0:
        raise RuntimeError('No real gyroscope/accelerometer values in this Safari tab')
    await evaluate(session, 'document.getElementById("run").click()')
    for _ in range(120):
        state = json.loads(await evaluate(session, '''JSON.stringify({
            status:document.getElementById('perf-status').textContent,
            progress:document.getElementById('perf-progress').value,
            max:document.getElementById('perf-progress').max,
            disabled:document.getElementById('run').disabled
        })'''))
        if state['status'].startswith('Completed') and not state['disabled']:
            break
        if not state['disabled'] and not state['status'].startswith('Ready'):
            raise RuntimeError(f'Performance suite failed: {state}')
        await asyncio.sleep(1)
    else:
        raise RuntimeError(f'Performance suite timed out: {state}')
    await evaluate(session, 'document.getElementById("details").click()')
    result = json.loads(await evaluate(session, 'document.querySelector("#modal-content pre").textContent'))
    if result['sdk_enabled'] == baseline:
        raise RuntimeError('Baseline/SDK mode mismatch')
    motion = next(item for item in result['scenarios'] if item['name'] == 'motion_sensors_12')
    if motion.get('observedByDemo', 0) <= 0:
        raise RuntimeError('No real motion events during performance scenario')
    if not baseline:
        collection = result.get('collection') or {}
        if collection.get('code') != 0 or collection.get('payload_length', 0) <= 0:
            raise RuntimeError('SDK collect did not return an encrypted payload')
    return {'mode': 'baseline' if baseline else 'sdk', 'sensor_mode': 'real',
            'browser': browser,
            'session_asset_repair': False, 'asset_source': 'online',
            'pre_suite_real_motion': probe, **result}


async def main(args):
    lockdown = await create_using_usbmux(serial=args.udid, autopair=False)
    async with webinspector_service(lockdown) as inspector:
        pages = await inspector.get_open_application_pages(timeout=1)
        candidates = [entry for entry in pages if URL.split('#')[0] in entry.page.web_url
                      and not entry.page.web_connection_id]
        candidates.sort(key=lambda entry: entry.page.id_, reverse=True)
        if args.page_id:
            candidates = [entry for entry in candidates if entry.page.id_ == args.page_id]
        if not candidates:
            raise RuntimeError('No unoccupied iPhone Safari Demo tab; open a fresh ordinary Safari tab')
        entry = candidates[0]
        session = await asyncio.wait_for(inspector.inspector_session(entry.application, entry.page), 10)
        try:
            await session.runtime_enable()
            user_agent = await evaluate(session, 'navigator.userAgent')
            safari = re.search(r'Version/([^ ]+)', user_agent or '')
            browser = (f"{lockdown.all_values.get('ProductType', 'iPhone')}, "
                       f"iOS {lockdown.product_version}, Safari "
                       f"{safari.group(1) if safari else 'unknown'}, ordinary tab via Web Inspector")
            state = json.loads(await evaluate(session, '''JSON.stringify({
                visible:document.visibilityState,
                status:document.getElementById('motion-permission-status')?.textContent,
                secure:isSecureContext
            })'''))
            print('Selected Safari page:', entry.page.id_, state, flush=True)
            if not args.probe_only and state['visible'] != 'visible':
                raise RuntimeError('The selected Safari tab is hidden; keep a fresh Demo tab in front')
            if args.probe_only:
                await restore_demo(session, baseline=False)
                print('Online SDK:', await evaluate(session, 'window.TDBehavior?.sdkVersion()'), flush=True)
                print('Motion probe:', await real_motion_probe(session), flush=True)
                return
            results = []
            for index in range(args.runs):
                for baseline in (True, False):
                    result = await run_suite(session, baseline, browser)
                    results.append(result)
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
                    print(f"{index + 1}/{args.runs} {result['mode']}: "
                          f"{result['suite_wall_ms']}ms, motion={result['pre_suite_real_motion']}", flush=True)
            for mode in ('baseline', 'sdk'):
                values = [item['suite_wall_ms'] for item in results if item['mode'] == mode]
                print(f'median {mode}: {statistics.median(values)}ms', flush=True)
        finally:
            await inspector.teardown_inspector_socket(
                session.protocol.id_, entry.application.id_, entry.page.id_)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--udid', default='d09734a745e7a3113ea598cf421bc7786a71253b')
    parser.add_argument('--page-id', type=int)
    parser.add_argument('--probe-only', action='store_true')
    parser.add_argument('--runs', type=int, default=5)
    parser.add_argument('--output', type=Path,
                        default=ROOT / 'doc/TDBehavior-Web-iPhone6s-Safari-真实传感器性能测试原始数据.json')
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')
    asyncio.run(main(args))
