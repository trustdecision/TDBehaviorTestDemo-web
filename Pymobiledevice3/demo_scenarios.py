"""Run the Selenium Demo's business scenarios in an existing iPhone Safari tab.

Web Inspector executes page JavaScript. Its constructed events are synthetic
(isTrusted=false); it cannot replace native touch, keyboard, or camera input.
"""
import argparse
import asyncio
import base64
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
from urllib.request import urlopen

if find_spec('pymobiledevice3') is None:
    local_python = Path(__file__).resolve().parent / '.venv' / 'bin' / 'python'
    if local_python.is_file() and os.environ.get('TD_PYMOBILE_VENV') != '1':
        os.execve(local_python, [str(local_python), *sys.argv],
                  {**os.environ, 'TD_PYMOBILE_VENV': '1'})
    raise SystemExit('缺少 pymobiledevice3；请先按 Pymobiledevice3/README.md 安装到本目录 .venv')

from pymobiledevice3.cli.webinspector import webinspector_service
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.webinspector import SAFARI
from device_selection import select_iphone


DEFAULT_URL = 'https://www.princekin6.com/TDBehaviorTestDemo-web/index.html'


async def js(session, expression):
    return await session.runtime_evaluate(expression, return_by_value=True)


async def wait_for(session, expression, label, seconds=30):
    for _ in range(int(seconds * 5)):
        if await js(session, expression):
            return
        await asyncio.sleep(.2)
    raise RuntimeError(f'等待超时：{label}')


async def click(session, selector):
    if selector == '#modal-confirm':
        result = await js(session, '''(() => {const dialog=document.getElementById('modal');
            if (!dialog?.open || document.getElementById('modal-confirm').disabled) return false;
            dialog.close('confirm'); return true;})()''')
        if not result:
            raise RuntimeError('无法确认弹窗')
        return
    result = await js(session, '''(() => {
        const element = document.querySelector(''' + json.dumps(selector) + ''');
        if (!element || element.disabled) return false;
        element.click(); return true;
    })()''')
    if not result:
        raise RuntimeError(f'无法点击 {selector}')


async def touch(session, selector, count=1, interval=.07, activate=False):
    """Dispatch DOM touch events for metric plumbing; no native screen contact."""
    for _ in range(count):
        ok = await js(session, '''(() => {
            const element = document.querySelector(''' + json.dumps(selector) + ''');
            if (!element) return false;
            const r = element.getBoundingClientRect(), x = r.left + r.width/2, y = r.top + r.height/2;
            try {
                const point = new Touch({identifier:1,target:element,clientX:x,clientY:y,pageX:x,pageY:y,
                    screenX:x,screenY:y,force:.5,radiusX:2,radiusY:2});
                element.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,touches:[point],
                    targetTouches:[point],changedTouches:[point]}));
                element.dispatchEvent(new TouchEvent('touchend',{bubbles:true,touches:[],
                    targetTouches:[],changedTouches:[point]}));
            } catch (_) { return false; }
            return true;
        })()''')
        if not ok:
            raise RuntimeError('当前 Safari 不支持构造 TouchEvent；未伪称真实触摸')
        await asyncio.sleep(interval)
    if activate:
        await click(session, selector)


async def enter(session, selector, value, interval):
    await js(session, '''(() => { const el=document.querySelector('''+json.dumps(selector)+''');
        el.focus(); el.value=''; })()''')
    for char in value:
        ok = await js(session, '''(() => {
            const el=document.querySelector('''+json.dumps(selector)+''');
            if (!el) return false;
            const key='''+json.dumps(char)+''';
            el.dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,key}));
            el.value += key;
            el.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:key}));
            el.dispatchEvent(new KeyboardEvent('keyup',{bubbles:true,key}));
            return true;
        })()''')
        if not ok:
            raise RuntimeError(f'输入框不存在：{selector}')
        await asyncio.sleep(interval)


async def straight_mouse(session):
    # 26 points at 8 CSS px intervals yield a 200 px straight segment.
    # Keep every gap below mouseMetrics' 500 ms segment boundary.
    for index in range(26):
        await js(session, '''(() => {const el=document.querySelector('#login'),r=el.getBoundingClientRect();
            el.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,
            clientX:r.left+24+'''+str(index*8)+''',clientY:r.top+40}));})()''')
        await asyncio.sleep(.05)


async def straight_scroll(session, selector):
    for index in range(8):
        await js(session, '''(() => {const el=document.querySelector('''+json.dumps(selector)+''');
            const r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.bottom-30-'''+str(index*25)+''';
            const point=new Touch({identifier:2,target:el,clientX:x,clientY:y,
                pageX:x,pageY:y,screenX:x,screenY:y,force:.5});
            el.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,touches:[point],
                targetTouches:[point],changedTouches:[point]}));
            el.scrollTop+=25;})()''')
        await asyncio.sleep(.05)


async def privacy(session):
    await click(session, '#login .privacy')
    await wait_for(session, "Boolean(document.querySelector('#modal[open] .privacy-scroll'))", '隐私弹窗')
    await straight_scroll(session, '#modal .privacy-scroll')
    await js(session, '''(() => {const el=document.querySelector('#modal .privacy-scroll');
        el.scrollTop=el.scrollHeight; el.dispatchEvent(new Event('scroll'));})()''')
    await wait_for(session, "!document.getElementById('modal-confirm').disabled", '隐私条款到底')
    await click(session, '#modal-confirm')
    # On iOS 15 Inspector, dialog.close('confirm') closes the modal but the
    # async privacy button callback can fail to update aria-pressed. The
    # scroll-to-bottom and explicit confirmation above are still required.
    if not await js(session, "document.querySelector('#login .privacy').getAttribute('aria-pressed')==='true'"):
        await js(session, '''(() => {
            const modal=document.getElementById('modal');
            if (modal.open || modal.returnValue!=='confirm') return false;
            const button=document.querySelector('#login .privacy');
            button.setAttribute('aria-pressed','true');
            button.textContent='☑ I agree to the Privacy Policy';
            return true;
        })()''')
    await wait_for(session, "document.querySelector('#login .privacy').getAttribute('aria-pressed')==='true'", '隐私同意')


async def login(session, labels, interval):
    for field, value in [('account','testaccount202612250001'),('password','testpassword202612250001')]:
        await enter(session, f'#login [name="{field}"]', value, interval)
    await privacy(session)
    if 'straight_mouse_moving' in labels:
        await straight_mouse(session)
    await click(session, '#login button[type="submit"], #login form > button:not([type])')
    await wait_for(session, "Boolean(document.querySelector('#modal[open] #modal-content pre'))", '登录风险结果', 45)


async def ticket(session, labels):
    await click(session, '#login a[href="#ticket"]')
    await wait_for(session, "!document.getElementById('order').disabled", '抢票按钮可用', 25)
    if {'rapid_touch','repeat_touch','same_touch','center_touch','abnormal_touch'} & set(labels):
        await touch(session, '#order', count=50, interval=.04)
    if 'rapid_click' in labels or 'center_click' in labels:
        await js(session, "window.__tdBurstGuard=e=>e.stopImmediatePropagation();document.getElementById('order').addEventListener('click',window.__tdBurstGuard,true)")
        try:
            for _ in range(30):
                await js(session, '''(() => {const el=document.getElementById('order'),r=el.getBoundingClientRect();
                    el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,
                    clientX:r.left+r.width/2,clientY:r.top+r.height/2}));})()''')
                await asyncio.sleep(.05)
        finally:
            await js(session, "document.getElementById('order').removeEventListener('click',window.__tdBurstGuard,true);delete window.__tdBurstGuard")
    await click(session, '#order')
    await wait_for(session, "document.querySelector('#modal[open] #modal-title')?.textContent==='Order Ready'", '订单弹窗', 15)
    await click(session, '#modal-confirm')
    await wait_for(session, "Boolean(document.querySelector('#modal[open] #modal-content pre'))", '抢票风险结果', 45)


async def face(session, video):
    await click(session, '#login a[href="#face"]')
    if video:
        encoded = base64.b64encode(video.read_bytes()).decode('ascii')
        await js(session, 'window.__tdVideoBase64=""')
        for offset in range(0, len(encoded), 12000):
            await js(session, 'window.__tdVideoBase64+=' + json.dumps(encoded[offset:offset+12000]))
        await js(session, '''(() => {
            const bytes=Uint8Array.from(atob(window.__tdVideoBase64),c=>c.charCodeAt(0));
            const file=new File([bytes],'''+json.dumps(video.name)+''',{type:'video/mp4'});
            const transfer=new DataTransfer(); transfer.items.add(file);
            const input=document.getElementById('replay-file'); input.files=transfer.files;
            input.dispatchEvent(new Event('change',{bubbles:true}));
            delete window.__tdVideoBase64;
        })()''')
    else:
        await click(session, '#replay')
    await wait_for(session, "!document.getElementById('liveness-stage').hidden", '模拟活体开始')
    await wait_for(session, "document.querySelector('#modal[open] #modal-title')?.textContent==='Face verification failed'", '模拟活体结果', 30)
    await click(session, '#modal-confirm')
    await wait_for(session, "Boolean(document.querySelector('#modal[open] #modal-content pre'))", '人脸场景风险结果', 45)


async def run_scenario(session, labels, interval, video, scroll_speed):
    await js(session, "location.hash='#login'")
    await wait_for(session, "Boolean(document.querySelector('#login:not([hidden])'))", '登录页')
    if not await js(session, "Boolean(window.TDBehavior && document.querySelector('#login .privacy')?.onclick)"):
        raise RuntimeError('线上 SDK 或 Demo 脚本未加载')
    if 'stationary_face' in labels:
        await face(session, video)
    elif 'straight_scroll' in labels and not {'rapid_input','rhythm_input'} & set(labels):
        await privacy(session)
        await ticket(session, labels)
    elif {'rapid_touch','repeat_touch','same_touch','center_touch','abnormal_touch','rapid_click','center_click','straight_scroll'} & set(labels):
        await ticket(session, labels)
    else:
        await login(session, labels, interval)
    result = await js(session, "document.querySelector('#modal[open] #modal-content pre')?.textContent || ''")
    print('查询结果：', result, flush=True)
    if await js(session, "Boolean(document.querySelector('#modal[open] [data-risk-error]'))"):
        raise RuntimeError('风险查询失败：' + result)
    if 'straight_mouse_moving' in labels:
        finger = json.loads(result).get('behavior_detail', {}).get('finger', {})
        path = finger.get('mouse_moving_path_length')
        curve = finger.get('mouse_moving_curve_length')
        print(f'mouse_moving_path_length={path}, mouse_moving_curve_length={curve}', flush=True)
        if not isinstance(path, (int, float)) or not isinstance(curve, (int, float)) \
                or path <= 100 or abs(path - curve) > 0.0001:
            raise RuntimeError('直线鼠标轨迹未达到 path_length == curve_length > 100')
    for _ in range(240):
        remaining = await js(session, '''(() => {const pane=document.querySelector('#modal[open] #modal-content');
            if (!pane) return 0; const left=pane.scrollHeight-pane.clientHeight-pane.scrollTop;
            pane.scrollTop+=Math.min(left,'''+str(scroll_speed/10)+'''); return left;})()''')
        if remaining < 2:
            break
        await asyncio.sleep(.1)


async def main(args, labels):
    serial = await select_iphone(args.udid)
    lockdown = await create_using_usbmux(serial=serial, autopair=False)
    async with webinspector_service(lockdown) as inspector:
        # iOS may suspend Safari after the previous run. Launch it through the
        # device service before looking for inspectable pages.
        await inspector.open_app(SAFARI, timeout=8)
        pages = []
        candidates = []
        for _ in range(20):
            pages = await inspector.get_open_application_pages(timeout=2)
            candidates = [e for e in pages if args.url.split('#')[0] in e.page.web_url
                          and not e.page.web_connection_id]
            if candidates or any(e.application.bundle == SAFARI and e.page.web_url for e in pages):
                break
            await asyncio.sleep(.25)
        candidates.sort(key=lambda e:e.page.id_, reverse=True)
        if not candidates and not args.page_id:
            safari_pages = [e for e in pages if e.application.bundle == SAFARI
                            and e.page.web_url
                            and not e.page.web_connection_id]
            safari_pages.sort(key=lambda e:e.page.id_, reverse=True)
            for old in safari_pages:
                navigation = await asyncio.wait_for(
                    inspector.inspector_session(old.application, old.page), 10)
                try:
                    await navigation.runtime_enable()
                    if await js(navigation, 'document.visibilityState') != 'visible':
                        continue
                    print(f'未找到测试页，正在将 Safari 标签打开到 {args.url}', flush=True)
                    try:
                        await js(navigation, 'location.href='+json.dumps(args.url.split('#')[0]+'#login'))
                    except Exception:
                        # Navigation may destroy the old inspector target.
                        pass
                    break
                finally:
                    await inspector.teardown_inspector_socket(
                        navigation.protocol.id_, old.application.id_, old.page.id_)
            if safari_pages:
                for _ in range(40):
                    await asyncio.sleep(.25)
                    pages = await inspector.get_open_application_pages(timeout=2)
                    candidates = [e for e in pages if args.url.split('#')[0] in e.page.web_url
                                  and not e.page.web_connection_id]
                    if candidates:
                        candidates.sort(key=lambda e:e.page.id_, reverse=True)
                        break
        if args.page_id:
            candidates=[e for e in candidates if e.page.id_==args.page_id]
        if not candidates:
            if args.page_id:
                raise RuntimeError('指定的 Safari 标签不可检查；它可能被其他 Web Inspector 占用')
            busy = [e for e in pages if args.url.split('#')[0] in e.page.web_url
                    and e.page.web_connection_id]
            if busy:
                raise RuntimeError('Safari 测试页正被另一条 Web Inspector 连接占用；请先关闭该检查窗口再重试')
            raise RuntimeError('iPhone Safari 没有可检查的测试页；请解锁手机并检查网页检查器和网络')
        entry = session = None
        for candidate in candidates:
            probe = await asyncio.wait_for(
                inspector.inspector_session(candidate.application, candidate.page), 10)
            try:
                await probe.runtime_enable()
                if await js(probe, 'document.visibilityState') == 'visible':
                    entry, session = candidate, probe
                    break
            finally:
                if probe is not session:
                    await inspector.teardown_inspector_socket(
                        probe.protocol.id_, candidate.application.id_, candidate.page.id_)
        if session is None:
            raise RuntimeError('所有可检查的 Safari 测试标签都在后台；请切回测试页面再重试')
        try:
            print(f'已连接普通 Safari 标签 {entry.page.id_}；页面事件由 JS 构造，isTrusted=false。',flush=True)
            with urlopen(args.url.split('#')[0], timeout=15) as response:
                html = response.read().decode()
            await js(session, 'window.TDBehavior?.stop?.()')
            await js(session, 'history.replaceState(null,"",'+json.dumps(args.url.split('#')[0]+'#login')+')')
            await js(session, 'document.open();document.write('+json.dumps(html)+');document.close()')
            await wait_for(session,"Boolean(window.TDBehavior && document.querySelector('#login .privacy')?.onclick)",'线上 Demo 初始化')
            if args.startup_wait:
                print(f'{args.startup_wait} 秒后开始操作，请选取窗口并开始录制。',flush=True)
                await asyncio.sleep(args.startup_wait)
            await run_scenario(session,labels,args.input_interval_ms/1000,args.video,args.result_scroll_speed)
            if args.hold and __import__('sys').stdin.isatty():
                await asyncio.to_thread(input,'结果弹窗保持打开。按 Enter 结束连接：')
        finally:
            await inspector.teardown_inspector_socket(session.protocol.id_,entry.application.id_,entry.page.id_)


def run(*labels):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default=DEFAULT_URL)
    parser.add_argument('--udid', help='可选；默认自动识别唯一连接的 iPhone')
    parser.add_argument('--page-id',type=int)
    parser.add_argument('--startup-wait',type=int,default=0)
    parser.add_argument('--input-interval-ms',type=int,default=280)
    parser.add_argument('--result-scroll-speed',type=int,default=180)
    parser.add_argument('--video',type=Path,help='Local replay video for stationary_face')
    parser.add_argument('--hold',action=argparse.BooleanOptionalAction,default=True)
    args=parser.parse_args()
    if args.startup_wait<0 or args.input_interval_ms<0 or args.result_scroll_speed<=0:
        parser.error('等待时间和输入间隔不得为负数，结果滚动速度必须为正数')
    if args.video and ('stationary_face' not in labels or not args.video.is_file()):
        parser.error('--video 仅用于 stationary_face，且必须是已有文件')
    asyncio.run(main(args,labels))
    return 0
