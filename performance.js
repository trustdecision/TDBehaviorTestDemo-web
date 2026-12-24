const delay = (ms, signal) => new Promise((resolve, reject) => {
    signal.throwIfAborted();
    const abort = () => {
        clearTimeout(timer);
        reject(signal.reason);
    };
    const timer = setTimeout(() => {
        signal.removeEventListener('abort', abort);
        resolve();
    }, ms);
    signal.addEventListener('abort', abort, { once: true });
});

function measureFrames() {
    let handle;
    let previous;
    const intervals = [];
    let slowFrames = 0;
    let stallMs = 0;
    let frameCount = 0;
    function frame(now) {
        if (!document.hidden && previous !== undefined) {
            const elapsed = now - previous;
            intervals.push(elapsed);
            frameCount++;
            if (elapsed > 32) {
                slowFrames++;
                stallMs += elapsed;
            }
        }
        previous = document.hidden ? undefined : now;
        handle = requestAnimationFrame(frame);
    }
    handle = requestAnimationFrame(frame);
    return {
        read: () => ({ frameCount, slowFrames, slowFrameTimeMs: Math.round(stallMs),
            heapBytes: performance.memory?.usedJSHeapSize ?? null }),
        count: () => intervals.length,
        stop: () => cancelAnimationFrame(handle),
        metrics: (start = 0) => {
            const sorted = intervals.slice(start).sort((left, right) => left - right);
            const percentile = fraction => sorted[Math.ceil(sorted.length * fraction) - 1] ?? 0;
            const count = threshold => sorted.filter(value => value > threshold).length;
            return { frames: sorted.length, jank_24ms: count(24), jank_32ms: count(32),
                frozen_700ms: count(700), p50_ms: percentile(0.5), p90_ms: percentile(0.9),
                p95_ms: percentile(0.95), p99_ms: percentile(0.99), max_frame_ms: sorted.at(-1) ?? 0 };
        }
    };
}

const point = (target, id, x, y) => new Touch({
    identifier: id, target, clientX: x, clientY: y, pageX: x + scrollX, pageY: y + scrollY,
    force: 0.5, radiusX: 5, radiusY: 5
});

function touch(target, type, points) {
    target.dispatchEvent(new TouchEvent(type, {
        bubbles: true, composed: true,
        touches: type === 'touchend' ? [] : points,
        changedTouches: points, targetTouches: type === 'touchend' ? [] : points
    }));
}

function center(target) {
    const bounds = target.getBoundingClientRect();
    return [bounds.left + bounds.width / 2, bounds.top + bounds.height / 2];
}

async function runPerformance({ sdk, partner, byId, showDialog, signal, baseline, configured }) {
    const surface = byId('surface');
    const feed = byId('feed');
    const account = byId('perf-account');
    const password = byId('perf-password');
    const sleep = ms => delay(ms, signal);
    const results = [];
    let collected;
    let syncCollectMs;
    const sensorCounts = { motion: 0, orientation: 0 };
    const orientationTarget = screen.orientation || window;
    const orientationEvent = screen.orientation ? 'change' : 'orientationchange';
    const motion = event => {
        if (event.rotationRate || event.accelerationIncludingGravity) sensorCounts.motion++;
    };
    const orientation = () => { sensorCounts.orientation++; };
    async function repeat(count, operation, pause) {
        for (let index = 0; index < count; index++) {
            signal.throwIfAborted();
            await operation(index);
            await sleep(typeof pause === 'function' ? pause(index) : pause);
        }
    }
    const touchSupported = typeof TouchEvent === 'function' && typeof Touch === 'function';
    async function gesture(target, index, { move = 0, pinch = false, edge = false, hold = 65 } = {}) {
        const [x, y] = center(target);
        const startX = edge ? 1 : x;
        const points = [point(target, index * 2, startX, y)];
        if (pinch) points.push(point(target, index * 2 + 1, startX + 30, y));
        touch(target, 'touchstart', points);
        try {
            await sleep(hold);
            if (move) {
                points[0] = point(target, index * 2, startX + (edge ? move : 0), y + (edge ? 0 : move));
                if (pinch) points[1] = point(target, index * 2 + 1, startX + 30, y - move);
                touch(target, 'touchmove', points);
                await sleep(65);
            }
        } finally { touch(target, 'touchend', points); }
    }
    const editable = [account, password];
    const scenarios = [
        ['idle_and_sensors', async () => { await sleep(5000); return { ...sensorCounts }; }],
        ['tap_16_human', async () => {
            const think = index => [360, 520, 410, 680, 455][index % 5];
            if (touchSupported) await repeat(16, index =>
                gesture(surface, index, { hold: [72, 96, 84, 118][index % 4] }), think);
            else await repeat(16, () => surface.click(), think);
            return { simulated: true, events: 16, mechanism: touchSupported ? 'DOM TouchEvent' : 'DOM click' };
        }],
        ['scroll_swipe_6_human', async () => {
            await repeat(6, async index => {
                const move = index % 2 ? -75 : 75;
                if (touchSupported) await gesture(feed, index, { move });
                else feed.dispatchEvent(new WheelEvent('wheel', { bubbles: true, deltaY: move }));
                feed.scrollTop += move;
            }, 650);
            return { simulated: true, events: 6 };
        }],
        ['screen_edge_pan_3_human', async () => {
            if (!touchSupported) return { skipped: 'TouchEvent unavailable' };
            await repeat(3, index => gesture(surface, index, { move: 85, edge: true }), 850);
            return { simulated: true, events: 3, limitation: 'DOM gesture only; Web SDK has no native screen-edge pan metric' };
        }],
        ['pinch_scale_3_human', async () => {
            if (!touchSupported) return { skipped: 'TouchEvent unavailable' };
            await repeat(3, index => gesture(surface, index, { move: 25, pinch: true }), 850);
            return { simulated: true, events: 3 };
        }],
        ['text_input_32_human', async () => {
            account.focus();
            const text = 'TrustDecisionBehaviorPerformance2026'.slice(0, 32);
            await repeat(text.length, index => {
                account.value += text[index];
                account.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text[index] }));
            }, index => [145, 190, 125, 230, 165, 280][index % 6]);
            return { simulated: true, characters: text.length };
        }],
        ['focus_switch_6_human', async () => {
            await repeat(6, index => editable[index % editable.length].focus(),
                index => [520, 780, 640][index % 3]);
            password.blur();
            return { events: 6 };
        }],
        ['dialog_3_human', async () => {
            await repeat(3, async () => {
                const closed = showDialog('Account security review', 'Verifying this session and its interaction pattern.');
                try { await sleep(650); }
                finally { if (byId('modal').open) byId('modal').close(); await closed; }
            }, 500);
            return { events: 3 };
        }],
        ['screen_switch_4_human', async () => {
            const prior = location.href;
            try {
                await repeat(4, index => {
                    history.pushState(null, '', '#performance-detail-' + (index + 1));
                    window.dispatchEvent(new Event('popstate'));
                }, 550);
            } finally {
                history.replaceState(null, '', prior);
                window.dispatchEvent(new Event('popstate'));
            }
            return { events: 4 };
        }],
        ['orientation_switch_2_human', async () => {
            byId('perf-status').textContent = 'Rotate the device twice to exercise orientation collection';
            const initial = sensorCounts.orientation;
            for (let count = 0; count < 20 && sensorCounts.orientation - initial < 2; count++) await sleep(250);
            const observed = sensorCounts.orientation - initial;
            return observed >= 2 ? { events: observed } : { events: observed, skipped: 'Two device rotations were not observed' };
        }],
        ['collect_sync', async () => {
            if (baseline) return { skipped: 'SDK disabled in baseline' };
            const started = performance.now();
            const result = sdk.collect();
            syncCollectMs = performance.now() - started;
            collected = await result;
            return { callMs: Number(syncCollectMs.toFixed(3)), code: collected.code, msg: collected.msg };
        }]
    ];
    account.value = password.value = '';
    byId('perf-progress').value = 0;
    byId('perf-count').textContent = '0 / 11 scenarios';
    sdk?.stop();
    if (!baseline) sdk.start();
    window.addEventListener('devicemotion', motion);
    orientationTarget.addEventListener(orientationEvent, orientation);
    const frames = measureFrames();
    const initial = frames.read();
    const suiteStart = performance.now();
    try {
        for (const [index, [name, scenario]] of scenarios.entries()) {
            signal.throwIfAborted();
            byId('perf-status').textContent = `${index + 1}/11 · ${name}`;
            const before = frames.count();
            const start = performance.now();
            const detail = await scenario();
            results.push({ name, wall_ms: Math.round(performance.now() - start),
                ...frames.metrics(before), ...detail });
            byId('perf-progress').value = index + 1;
            byId('perf-count').textContent = `${index + 1} / 11 scenarios`;
        }
    } finally {
        frames.stop();
        window.removeEventListener('devicemotion', motion);
        orientationTarget.removeEventListener(orientationEvent, orientation);
        if (baseline && configured) sdk.start();
    }
    const ending = frames.read();
    const heapChangeBytes = ending.heapBytes === null || initial.heapBytes === null
        ? null : ending.heapBytes - initial.heapBytes;
    byId('cpu').textContent = ending.slowFrameTimeMs + ' ms';
    byId('memory').textContent = heapChangeBytes === null ? 'Unavailable' : (heapChangeBytes / 1048576).toFixed(2) + ' MB';
    byId('frames').textContent = ending.slowFrames + ' frames';
    byId('collect-time').textContent = baseline ? '—' : syncCollectMs.toFixed(2) + ' ms';
    return { sdk_enabled: !baseline, sdk_version: sdk?.sdkVersion() ?? null,
        suite_wall_ms: Math.round(performance.now() - suiteStart), ...ending, heapChangeBytes,
        overall: frames.metrics(), scenarios: results, collection: collected ? {
            code: collected.code, msg: collected.msg,
            metrics: collected.payload ? mapPayloadFields(decryptPayload(collected.payload, partner)) : null
        } : null };
}
