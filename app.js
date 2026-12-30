(() => {
'use strict';

const byId = id => document.getElementById(id);
const config = { partner: PARTNER.trim(), appKey: APP_KEY.trim(), country: COUNTRY.trim() };
const partnerKey = PARTNER_KEY.trim();
const riskUrl = config.partner && partnerKey && /^[a-z0-9-]+$/i.test(config.country)
    ? `https://${config.country}.apitd.net/device/v2?${new URLSearchParams({
        partner_code: config.partner, partner_key: partnerKey
    })}`
    : '';
const sdk = window.TDBehavior;
const sdkRequested = new URLSearchParams(location.search).get('sdk') !== 'off'
    && new URLSearchParams(location.search).get('baseline') !== '1';
const sdkIntegrated = Boolean(sdk);
const sdkLoadFailed = sdkRequested && !sdkIntegrated;
const sdkVersion = typeof sdk?.sdkVersion === 'function' ? sdk.sdkVersion() : null;
const sdkVersionMismatch = sdkIntegrated && sdkVersion !== '1.6.0';
const configured = Boolean(sdkIntegrated && !sdkVersionMismatch && config.partner && config.appKey && config.country);
const baseline = !configured;
const modal = byId('modal');
let videoUrl;
let orderTimer;
let price = 102;
let day = 0;
let performanceResult;
let fingerprintRequest;
let cameraStream;
let livenessTimer;
let livenessRun = 0;

const livenessActions = [
    { prompt: '请向左转头', duration: 1800 },
    { prompt: '请向右转头', duration: 1800 },
    { prompt: '请点头', duration: 1800 },
    { prompt: '请眨眼', duration: 1800 }
];

function releaseCameraStream() {
    if (!cameraStream) return;
    for (const track of cameraStream.getTracks()) track.stop();
    cameraStream = undefined;
    byId('preview').srcObject = null;
}

function getBlackBox() {
    if (!fingerprintRequest) {
        const region = { fra: 'de', idna: 'id' }[config.country] ?? config.country;
        fingerprintRequest = new Promise((resolve, reject) => {
            const script = document.createElement('script');
            function fail(message) {
                clearTimeout(timer);
                script.remove();
                reject(new Error(message));
            }
            const timer = setTimeout(() => fail('Device fingerprint collection timed out.'), 10000);
            window._fmOpt = {
                partner: config.partner, timeout: 5000, strictMode: false, geolocation: false,
                success(value) {
                    if (typeof value !== 'string' || !value.trim()) {
                        fail('Device fingerprint SDK returned an empty blackBox.');
                        return;
                    }
                    clearTimeout(timer);
                    resolve(value.trim());
                }
            };
            script.async = true;
            script.src = `https://static.trustdecision.com/tdfp/${region}/${encodeURIComponent(config.appKey)}/fm.js?t=${Math.round(Date.now() / 3600000)}`;
            script.onerror = () => fail('Unable to load the device fingerprint SDK.');
            document.head.append(script);
        }).catch(error => {
            fingerprintRequest = undefined;
            throw error;
        });
    }
    return fingerprintRequest;
}

async function queryRisk(payload) {
    const blackBox = await getBlackBox();
    const method = 'POST';
    const headers = { 'Content-Type': 'application/json', Accept: 'application/json' };
    const body = { black_box: blackBox, behavior: payload };
    console.log('[Demo] Risk query request\n' + JSON.stringify({ method, url: riskUrl, headers, body }, null, 2));
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
        const response = await fetch(riskUrl, {
            method,
            headers,
            body: JSON.stringify(body),
            signal: controller.signal
        });
        const raw = await response.text();
        if (!response.ok) throw new Error(`Risk service returned HTTP ${response.status}.${raw ? '\n' + raw : ''}`);
        let result;
        try { result = JSON.parse(raw); }
        catch (_) { throw new Error('Invalid risk response.\n' + raw); }
        if (!['200', '000'].includes(String(result?.code))) {
            throw new Error(`Risk query failed (${result?.code ?? 'unknown'}): ${result?.message ?? result?.msg ?? 'Unknown error'}`);
        }
        return result;
    } catch (error) {
        if (controller.signal.aborted) throw new Error('The risk query timed out.');
        throw error;
    } finally {
        clearTimeout(timer);
    }
}

function showDialog(title, content, { confirm = 'Done', cancel = false, busy = false } = {}) {
    byId('modal-title').textContent = title;
    const body = byId('modal-content');
    body.replaceChildren(typeof content === 'string' ? document.createTextNode(content) : content);
    body.scrollTop = 0;
    byId('modal-confirm').textContent = confirm;
    byId('modal-confirm').disabled = false;
    byId('modal-cancel').hidden = !cancel;
    byId('modal-confirm').hidden = busy;
    modal.oncancel = busy ? event => event.preventDefault() : null;
    modal.returnValue = '';
    modal.showModal();
    return new Promise(resolve => modal.addEventListener('close', () => resolve(modal.returnValue), { once: true }));
}

function showResult(title, result) {
    const contents = document.createElement('pre');
    contents.textContent = JSON.stringify(result, null, 2);
    return showDialog(title, contents);
}

async function collectRisk(title) {
    if (sdkLoadFailed) return showDialog('Behavior collection', 'Failed to load the behavior collection SDK from the CDN. Please check the network and CDN cache.');
    if (sdkVersionMismatch) return showDialog('Behavior collection', `CDN SDK version is ${sdkVersion || 'unknown'}; expected 1.6.0. Please check the CDN cache.`);
    if (!sdkIntegrated) return showDialog('Behavior collection', 'Click the button in the top-right corner to integrate the behavior collection SDK.');
    if (!configured) return showDialog('Behavior collection', 'Set PARTNER, APP_KEY and COUNTRY in DemoConfig.js.');
    if (!riskUrl) return showDialog('Behavior collection', 'Set PARTNER_KEY and a valid COUNTRY in DemoConfig.js.');
    const progress = showDialog('Checking risk…', 'Collecting behavior and querying risk.', { busy: true });
    let failure;
    let data;
    try {
        const result = await sdk.collect();
        if (result.code !== 0 || !result.payload) throw new Error(`Collect ${result.code}: ${result.msg}`);
        data = await queryRisk(result.payload);
    } catch (error) {
        failure = error;
    }
    modal.close();
    await progress;
    if (failure) {
        const details = document.createElement('pre');
        details.dataset.riskError = '';
        details.textContent = failure.message;
        await showDialog('Unable to complete risk check', details);
    } else {
        await showResult(title, data);
    }
}

function updateDate() {
    const date = new Date(2026, 10, 28 + day);
    byId('ticket-date').textContent = new Intl.DateTimeFormat('en', {
        month: 'short', day: 'numeric', weekday: 'short'
    }).format(date);
}

function selectTicketPrice(button) {
    for (const seat of byId('ticket').querySelectorAll('[data-price]')) {
        seat.setAttribute('aria-pressed', String(seat === button));
    }
    price = Number(button.dataset.price);
    byId('seat-class').textContent = 'Adult · ' + button.firstChild.textContent;
}

function startCountdown() {
    day = 0;
    selectTicketPrice(byId('ticket').querySelector('[data-price]'));
    updateDate();
    const button = byId('order');
    const deadline = Date.now() + 10000;
    const update = () => {
        const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
        button.disabled = seconds > 0;
        button.textContent = seconds ? `Tickets available in ${seconds}s` : 'Submit Order';
        if (!seconds) clearInterval(orderTimer);
    };
    update();
    orderTimer = setInterval(update, 200);
}

function stopPreview() {
    const preview = byId('preview');
    livenessRun++;
    clearTimeout(livenessTimer);
    preview.pause();
    releaseCameraStream();
    preview.srcObject = null;
    preview.removeAttribute('src');
    preview.load();
    if (videoUrl) URL.revokeObjectURL(videoUrl);
    videoUrl = undefined;
    byId('liveness-stage').hidden = true;
    byId('liveness-state').textContent = 'ready';
    byId('liveness-action').textContent = '准备开始';
    byId('liveness-step').textContent = '0 / 4';
    byId('camera-status').textContent = 'Local liveness simulation · no remote service';
}

function route() {
    const id = location.hash.slice(1);
    const next = ['login', 'register', 'ticket', 'face', 'performance'].includes(id) ? id : 'login';
    clearInterval(orderTimer);
    if (next !== 'face') stopPreview();
    for (const section of byId('app').querySelectorAll(':scope > section')) section.hidden = section.id !== next;
    if (next === 'ticket') startCountdown();
    window.scrollTo(0, 0);
}

async function reviewPrivacyPolicy() {
    const content = document.createElement('div');
    content.className = 'privacy-review';
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.textContent = 'Scroll to the bottom to enable Agree.';
    const policy = document.createElement('article');
    policy.className = 'privacy-scroll';
    policy.tabIndex = 0;
    policy.setAttribute('aria-label', 'Privacy policy text');
    policy.append(byId('privacy-policy').content.cloneNode(true));
    content.append(status, policy);
    let drag;
    policy.addEventListener('pointerdown', event => {
        if (event.pointerType !== 'mouse' || event.button !== 0) return;
        drag = { id: event.pointerId, y: event.clientY, scrollTop: policy.scrollTop };
        policy.setPointerCapture(event.pointerId);
        policy.classList.add('dragging');
    });
    policy.addEventListener('pointermove', event => {
        if (drag?.id !== event.pointerId || !(event.buttons & 1)) return;
        policy.scrollTop = drag.scrollTop + drag.y - event.clientY;
    });
    policy.addEventListener('lostpointercapture', () => {
        drag = undefined;
        policy.classList.remove('dragging');
    });
    const closed = showDialog('Privacy Policy', content, { confirm: 'Agree', cancel: true });
    const agree = byId('modal-confirm');
    agree.disabled = true;
    function checkBottom() {
        if (policy.scrollTop + policy.clientHeight < policy.scrollHeight - 8) return;
        agree.disabled = false;
        status.textContent = 'You reached the end of the Privacy Policy.';
    }
    policy.addEventListener('scroll', checkBottom, { passive: true });
    checkBottom();
    try { return await closed === 'confirm' && !agree.disabled; }
    finally { policy.removeEventListener('scroll', checkBottom); }
}

for (const button of document.querySelectorAll('.privacy')) {
    button.onclick = async () => {
        const agreed = button.getAttribute('aria-pressed') === 'true';
        const accepted = !agreed && await reviewPrivacyPolicy();
        button.setAttribute('aria-pressed', String(accepted));
        button.textContent = (accepted ? '☑' : '□') + ' I agree to the Privacy Policy';
    };
}
for (const form of document.querySelectorAll('[data-auth]')) {
    form.onsubmit = event => {
        event.preventDefault();
        const fields = new FormData(form);
        const register = form.dataset.auth === 'register';
        let error;
        if (!fields.get('account').trim()) error = 'Enter your account.';
        else if (!fields.get('password')) error = 'Enter your password.';
        else if (register && !fields.get('confirm')) error = 'Confirm your password.';
        else if (register && fields.get('password') !== fields.get('confirm')) error = 'Passwords do not match.';
        else if (form.querySelector('.privacy').getAttribute('aria-pressed') !== 'true') error = 'Read and agree to the Privacy Policy first.';
        if (error) return showDialog('Notice', error);
        return collectRisk(register ? 'Registration successful · Risk result' : 'Login successful · Risk result');
    };
}
for (const button of document.querySelectorAll('[data-date]')) {
    button.onclick = () => { day += Number(button.dataset.date); updateDate(); };
}
for (const button of document.querySelectorAll('[data-price]')) {
    button.onclick = () => selectTicketPrice(button);
}
byId('refund').onclick = () => showDialog('Refund Policy', 'This test order does not generate a charge.');
byId('order').onclick = async () => {
    const processing = showDialog('Please wait', 'Processing your order…', { busy: true });
    await new Promise(resolve => setTimeout(resolve, 1500));
    modal.close();
    await processing;
    if (await showDialog('Order Ready', `Order amount ¥${price.toFixed(2)}`, { confirm: 'Pay Now', cancel: true }) === 'confirm') {
        await collectRisk('Payment submitted · Risk result');
    }
};
function runLivenessSimulation(source) {
    const run = ++livenessRun;
    const state = byId('liveness-state');
    const action = byId('liveness-action');
    const step = byId('liveness-step');
    byId('liveness-stage').hidden = false;
    state.textContent = source === 'camera' ? 'camera active · local simulation' : 'replay stream · local simulation';
    byId('camera-status').textContent = source === 'camera'
        ? 'Camera stream active · follow the prompts'
        : 'Source: TDBehavior_TEST_SYNTHETIC_liveness_replay.mp4 · simulation only';
    let index = 0;
    const next = () => {
        if (run !== livenessRun) return;
        if (index >= livenessActions.length) {
            action.textContent = '模拟活体完成';
            step.textContent = '4 / 4';
            const success = source === 'camera';
            releaseCameraStream();
            state.textContent = success ? 'Face verification successful · simulated' : 'Replay detected · simulated';
            byId('camera-status').textContent = source === 'camera'
                ? 'Local simulation completed · server-side verification is required'
                : 'Replay Attack Test completed · a real service must reject prerecorded input';
            const result = document.createElement('pre');
            result.textContent = JSON.stringify({
                code: success ? 0 : 1,
                msg: success ? 'success' : 'replay detected',
                simulated: true,
                source: source === 'camera' ? 'camera' : 'TDBehavior_TEST_SYNTHETIC_liveness_replay.mp4',
                actions: livenessActions.map(item => item.prompt)
            }, null, 2);
            showDialog(
                success ? 'Face verification successful' : 'Face verification failed',
                result,
                { confirm: 'Confirm' }
            ).then(value => {
                if (value === 'confirm') {
                    collectRisk(success
                        ? 'Face verification successful · Risk result'
                        : 'Face verification failed · Risk result');
                }
            });
            return;
        }
        const current = livenessActions[index++];
        action.textContent = current.prompt;
        step.textContent = `${index} / ${livenessActions.length}`;
        livenessTimer = setTimeout(next, current.duration);
    };
    next();
}

byId('camera').onclick = async () => {
    stopPreview();
    if (!navigator.mediaDevices?.getUserMedia) {
        byId('camera-status').textContent = 'Camera API unavailable. Use HTTPS or localhost.';
        return;
    }
    try {
        cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false });
        const preview = byId('preview');
        preview.srcObject = cameraStream;
        preview.hidden = false;
        await preview.play();
        runLivenessSimulation('camera');
    } catch (error) {
        byId('camera-status').textContent = `Camera unavailable: ${error.name || error.message}`;
    }
};
byId('face-close').onclick = () => { location.hash = '#login'; };
function playRecordedPreview(file) {
    stopPreview();
    if (file) videoUrl = URL.createObjectURL(file);
    const preview = byId('preview');
    preview.src = videoUrl || './TDBehavior_TEST_SYNTHETIC_liveness_replay.mp4';
    preview.controls = true;
    preview.hidden = false;
    runLivenessSimulation('replay');
    preview.play().catch(() => {
        if (!preview.hidden) byId('camera-status').textContent = 'Source: prerecorded video · Press Play to preview';
    });
}

byId('replay').onclick = () => playRecordedPreview();
byId('replay-file').onchange = event => {
    const file = event.target.files[0];
    if (file) playRecordedPreview(file);
    event.target.value = '';
};

for (let index = 1; index <= 30; index++) {
    const row = document.createElement('div');
    row.textContent = `Behavior activity ${String(index).padStart(2, '0')}`;
    byId('feed').append(row);
}
byId('details').onclick = () => showResult('Performance Test Result', performanceResult);
byId('sdk-toggle').textContent = sdkLoadFailed ? 'SDK: Load failed' : sdkIntegrated ? 'SDK: On' : 'SDK: Off';
byId('sdk-toggle').setAttribute('aria-pressed', String(sdkIntegrated));
byId('sdk-toggle').title = sdkIntegrated ? `CDN tdbehavior.min.js ${sdkVersion || 'unknown'} · click to disable` : 'CDN tdbehavior.min.js is not loaded · click to enable';
byId('sdk-integration-status').textContent = sdkLoadFailed ? 'CDN unavailable' : sdkIntegrated ? `v${sdkVersion || 'unknown'}` : 'Not loaded';
byId('sdk-toggle').onclick = () => {
    const next = new URL(location.href);
    next.searchParams.delete('baseline');
    next.searchParams.set('sdk', sdkIntegrated ? 'off' : 'on');
    location.href = next.href;
};
byId('download').onclick = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(performanceResult, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'performance_result.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
};
let runningTest;
byId('motion-permission').onclick = async () => {
    const status = byId('motion-permission-status');
    if (!window.isSecureContext) {
        status.textContent = 'Motion sensors require HTTPS or localhost.';
        return;
    }
    // Both calls must begin in this click's user activation, before the first await.
    try {
        const requests = [];
        if (typeof window.DeviceMotionEvent?.requestPermission === 'function')
            requests.push(window.DeviceMotionEvent.requestPermission());
        if (typeof window.DeviceOrientationEvent?.requestPermission === 'function')
            requests.push(window.DeviceOrientationEvent.requestPermission());
        const states = await Promise.all(requests);
        if (states.includes('denied')) {
            status.textContent = 'Motion sensor access denied. Allow it in browser site settings.';
            return;
        }
        if (!requests.length && navigator.permissions?.query) {
            const permissions = await Promise.all(['accelerometer', 'gyroscope'].map(async name => {
                try { return { name, state: (await navigator.permissions.query({ name })).state }; }
                catch (_) { return { name, state: 'browser-managed' }; }
            }));
            status.textContent = `Motion sensor permissions: ${permissions.map(item => `${item.name}: ${item.state}`).join(', ')}.`;
            if (permissions.some(item => item.state === 'denied')) {
                status.textContent += ' Allow motion sensors in browser site settings.';
                return;
            }
        } else status.textContent = 'Motion sensor access granted. Waiting for real readings.';
        let receivedMotion = false;
        const onMotion = event => {
            const rotation = event.rotationRate;
            const acceleration = event.accelerationIncludingGravity;
            if (!rotation && !acceleration) return;
            receivedMotion = true;
            window.removeEventListener('devicemotion', onMotion);
            status.textContent = `Real motion reading received: gyroscope ${Boolean(rotation)}, accelerometer ${Boolean(acceleration)}.`;
        };
        window.addEventListener('devicemotion', onMotion);
        setTimeout(() => {
            window.removeEventListener('devicemotion', onMotion);
            if (!receivedMotion) status.textContent += ' No real motion reading received; check browser and device settings.';
        }, 5000);
        sdk?.stop();
        if (configured) sdk.start();
    } catch (error) {
        status.textContent = `Motion sensor request failed: ${error.message}`;
    }
};
byId('run').onclick = async () => {
    if (sdkLoadFailed) {
        byId('perf-status').textContent = 'Failed to load the behavior collection SDK from the CDN. Test stopped.';
        return;
    }
    if (sdkVersionMismatch) {
        byId('perf-status').textContent = `CDN SDK version is ${sdkVersion || 'unknown'}; expected 1.6.0. Test stopped.`;
        return;
    }
    const button = byId('run');
    button.disabled = true;
    byId('details').disabled = true;
    byId('download').disabled = true;
    runningTest = new AbortController();
    try {
        performanceResult = await runPerformance({ sdk, byId, showDialog,
            signal: runningTest.signal, baseline });
        byId('details').disabled = false;
        byId('download').disabled = false;
        byId('perf-status').textContent = 'Completed · View Detailed Results';
    } catch (error) { byId('perf-status').textContent = error.message; }
    finally { button.disabled = false; button.textContent = 'Run Again'; runningTest = null; }
};
window.addEventListener('hashchange', () => { runningTest?.abort(); route(); });
window.addEventListener('pagehide', stopPreview);
if (configured) { sdk.initWithOptions(config); sdk.start(); }
for (const element of document.querySelectorAll('[data-sdk-status]')) {
    element.textContent = sdkLoadFailed ? 'Failed to load the behavior collection SDK from the CDN'
        : sdkVersionMismatch ? `CDN SDK version ${sdkVersion || 'unknown'}; expected 1.6.0`
        : !sdkIntegrated ? 'TDBehavior SDK not integrated'
        : configured ? `TDBehavior SDK ${sdkVersion}` : 'Set test credentials in DemoConfig.js';
}
byId('perf-mode').textContent = sdkLoadFailed ? 'CDN SDK failed to load'
    : sdkVersionMismatch ? `CDN SDK version ${sdkVersion || 'unknown'}; expected 1.6.0`
    : !sdkIntegrated ? 'Baseline · SDK file not loaded'
    : !configured ? 'SDK loaded · Set test credentials in DemoConfig.js to collect' : 'SDK integrated';
route();
})();
