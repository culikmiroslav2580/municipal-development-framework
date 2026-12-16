/* Rendered map zoom acceptance audit (optional tool; needs Node + Playwright).
 *
 * Usage:
 *   PLAYWRIGHT_MODULE=/path/to/playwright node tools/publication_zoom_audit.cjs SITE_DIR OUT_DIR
 * Optional: CHROMIUM_PATH=/path/to/chromium-or-headless-shell
 *
 * Verifies pointer-over-map wheel/trackpad zoom (no toggle button), unified zoom
 * step for buttons/keys/double-click, trackpad ctrl+wheel pinch sensitivity,
 * deltaMode normalisation, rAF burst clamping, cursor/pinch-midpoint anchoring,
 * Safari gesture events and unchanged map scale during page scroll outside map.
 */
function loadPlaywright() {
  const candidates = [process.env.PLAYWRIGHT_MODULE, 'playwright'].filter(Boolean);
  for (const candidate of candidates) {
    try { return require(candidate); } catch (err) { /* try next */ }
  }
  throw new Error('Install Playwright or set PLAYWRIGHT_MODULE to its module directory.');
}
const { chromium } = loadPlaywright();
const path = require('path');
const fs = require('fs');
const site = path.resolve(process.argv[2]);
const out = path.resolve(process.argv[3]);
fs.mkdirSync(out, { recursive: true });
const problems = [];
const errors = [];
function check(cond, msg) { if (!cond) problems.push(msg); }
(async () => {
  const executablePath = process.env.CHROMIUM_PATH && fs.existsSync(process.env.CHROMIUM_PATH)
    ? process.env.CHROMIUM_PATH : undefined;
  const browser = await chromium.launch({ ...(executablePath ? { executablePath } : {}), headless: true, args: ['--no-sandbox'] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, hasTouch: true, offline: true });
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push('pageerror: ' + String(e)));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('request', r => { if (!r.url().startsWith('file://')) errors.push('external: ' + r.url()); });
  await page.goto('file://' + path.join(site, 'mapy.html'), { waitUntil: 'load' });
  await page.waitForTimeout(350);
  const vbox = () => page.evaluate(() => document.querySelector('.geo-map svg.geo-svg').getAttribute('viewBox'));
  const vb = async () => (await vbox()).split(' ').map(Number);
  const mapAt = (x, y) => page.evaluate(([cx, cy]) => {
    const svg = document.querySelector('.geo-map svg.geo-svg');
    const pt = svg.createSVGPoint(); pt.x = cx; pt.y = cy;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    return { x: p.x, y: p.y };
  }, [x, y]);
  const resetView = async () => { await page.locator('.geo-map [aria-label="Zobrazit celou mapu"]').click(); await page.waitForTimeout(100); };
  const measurements = {};
  await page.locator('#geo-map').scrollIntoViewIfNeeded();
  await page.waitForTimeout(150);
  // UI: the old explicit wheel toggle button is gone; only +, -, reset controls remain.
  const ui = await page.evaluate(() => {
    const root = document.querySelector('.geo-map');
    const buttons = Array.from(root.querySelectorAll('button')).map(b => (b.textContent || '').trim());
    return {
      wheelToggle: root.querySelectorAll('.geo-wheel-toggle').length,
      hasKoleckoButton: buttons.some(t => /Kolečko myši/i.test(t)),
      controls: Array.from(root.querySelectorAll('.geo-mapcontrols button')).map(b => b.getAttribute('aria-label'))
    };
  });
  check(ui.wheelToggle === 0 && !ui.hasKoleckoButton, 'explicit wheel toggle button still present');
  check(ui.controls.length === 3, 'map controls should be +, -, reset only: ' + JSON.stringify(ui.controls));
  const box = await page.locator('.geo-map svg.geo-svg').boundingBox();
  const c = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  // Pointer over map: wheel zooms directly without click, keeps cursor anchor and does not scroll page.
  await resetView();
  const beforeWheel = await vb();
  const anchorBefore = await mapAt(c.x + 40, c.y - 20);
  const scrollBefore = await page.evaluate(() => window.scrollY);
  await page.mouse.move(c.x + 40, c.y - 20);
  await page.mouse.wheel(0, -100);
  await page.waitForTimeout(120);
  const afterWheel = await vb();
  const anchorAfter = await mapAt(c.x + 40, c.y - 20);
  const scrollAfter = await page.evaluate(() => window.scrollY);
  measurements.hoverWheel = { before: beforeWheel, after: afterWheel, anchorBefore, anchorAfter, scrollBefore, scrollAfter };
  check(afterWheel[2] < beforeWheel[2], 'wheel over map (no click) did not zoom in');
  check(Math.hypot(anchorAfter.x - anchorBefore.x, anchorAfter.y - anchorBefore.y) < 0.6, 'wheel zoom drifted cursor anchor');
  check(scrollAfter === scrollBefore, 'wheel zoom over map scrolled page');
  // Pointer leaves map: wheel scrolls page and leaves map scale unchanged.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(100);
  const h1 = await page.locator('h1').first().boundingBox();
  await page.mouse.move(h1.x + 10, h1.y + 10);
  const outBefore = await vb();
  const outScroll0 = await page.evaluate(() => window.scrollY);
  await page.mouse.wheel(0, 240);
  await page.waitForTimeout(220);
  const outAfter = await vb();
  const outScroll1 = await page.evaluate(() => window.scrollY);
  measurements.outsideMapWheel = { before: outBefore, after: outAfter, scroll0: outScroll0, scroll1: outScroll1 };
  check(outAfter.join(' ') === outBefore.join(' '), 'wheel outside map changed map view');
  check(outScroll1 > outScroll0, 'wheel outside map did not scroll page');
  // Unified step: buttons, keyboard and double-click use same +17.65 % step; + then - restores view.
  await page.locator('#geo-map').scrollIntoViewIfNeeded();
  await page.waitForTimeout(120);
  await resetView();
  const base = await vb(); const baseScale = 1000 / base[2];
  await page.locator('.geo-map [aria-label="Přiblížit"]').click(); await page.waitForTimeout(80);
  const plusBox = await vb(); const step = (1000 / plusBox[2]) / baseScale;
  await page.locator('.geo-map [aria-label="Oddálit"]').click(); await page.waitForTimeout(80);
  const minusBox = await vb();
  measurements.buttons = { base, plus: plusBox, minus: minusBox, step };
  check(step >= 1.15 && step <= 1.20, 'button zoom step not 15-20%: ' + step);
  check(Math.abs(minusBox[2] - base[2]) < 0.02 && Math.abs(minusBox[0] - base[0]) < 0.02 && Math.abs(minusBox[1] - base[1]) < 0.02, 'button + then - did not restore view');
  await page.locator('.geo-map svg.geo-svg').focus();
  await page.keyboard.press('+'); await page.waitForTimeout(80);
  const keyPlus = await vb(); const keyStep = (1000 / keyPlus[2]) / baseScale;
  await page.keyboard.press('-'); await page.waitForTimeout(80);
  const keyBack = await vb();
  measurements.keyboard = { plus: keyPlus, back: keyBack, step: keyStep };
  check(Math.abs(keyStep - step) < 0.002, 'keyboard + step differs from button');
  check(Math.abs(keyBack[2] - base[2]) < 0.02, 'keyboard + then - did not restore view');
  await resetView();
  const dblBase = await vb();
  await page.mouse.dblclick(c.x, c.y); await page.waitForTimeout(120);
  const dblBox = await vb(); const dblStep = (1000 / dblBox[2]) / (1000 / dblBase[2]);
  measurements.dblclick = { base: dblBase, after: dblBox, step: dblStep };
  check(Math.abs(dblStep - step) < 0.002, 'double-click step differs from button');
  // Small trackpad-like wheel series over map: smooth small monotonic changes (no activation click).
  await resetView();
  const track = [];
  await page.mouse.move(c.x - 25, c.y + 15);
  for (let i = 0; i < 8; i++) {
    const before = await vb();
    await page.mouse.wheel(0, -8); await page.waitForTimeout(35);
    const after = await vb();
    track.push({ before, after, ratio: before[2] / after[2] });
  }
  measurements.trackpadSeries = track;
  check(track.every((t, i) => t.after[2] <= t.before[2] + 0.001 && (i === 0 || t.after[2] <= track[i - 1].after[2] + 0.001)), 'trackpad series not monotonic zoom-in');
  check(track.every(t => t.ratio > 1.0005 && t.ratio < 1.05), 'trackpad small step out of range');
  // macOS ctrl+wheel pinch gesture (small deltaY) is fast and needs no toggle button.
  await resetView();
  const pinchWheel = await page.evaluate(() => {
    const root = document.querySelector('.geo-map');
    const svg = root.querySelector('svg.geo-svg'); const r = svg.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const before = svg.getAttribute('viewBox').split(' ').map(Number);
    svg.dispatchEvent(new WheelEvent('wheel', { deltaY: -2, ctrlKey: true, deltaMode: 0, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
    return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => res({ before, after: svg.getAttribute('viewBox').split(' ').map(Number) }))));
  });
  measurements.trackpadPinch = { before: pinchWheel.before, after: pinchWheel.after, ratio: pinchWheel.before[2] / pinchWheel.after[2] };
  check(pinchWheel.after[2] < pinchWheel.before[2], 'ctrl+wheel trackpad pinch did not zoom');
  check(pinchWheel.before[2] / pinchWheel.after[2] > 1.03, 'ctrl+wheel trackpad pinch too slow');
  // Safari gesturestart/gesturechange/gestureend path.
  const safari = await page.evaluate(() => {
    const root = document.querySelector('.geo-map');
    const stage = root.querySelector('.geo-mapstage');
    const svg = root.querySelector('svg.geo-svg'); const r = svg.getBoundingClientRect();
    function fire(type, scale) {
      const ev = new Event(type, { bubbles: true, cancelable: true });
      Object.defineProperty(ev, 'scale', { value: scale });
      Object.defineProperty(ev, 'clientX', { value: r.left + r.width / 2 });
      Object.defineProperty(ev, 'clientY', { value: r.top + r.height / 2 });
      stage.dispatchEvent(ev);
    }
    const before = svg.getAttribute('viewBox').split(' ').map(Number);
    fire('gesturestart', 1); fire('gesturechange', 1.25); fire('gestureend', 1.25);
    return { before, after: svg.getAttribute('viewBox').split(' ').map(Number) };
  });
  measurements.safariGesture = { before: safari.before, after: safari.after };
  check(safari.after[2] < safari.before[2], 'Safari gesturechange did not zoom');
  // Rapid burst is batched/clamped in requestAnimationFrame.
  await resetView();
  const burst = await page.evaluate(() => {
    const svg = document.querySelector('.geo-map svg.geo-svg'); const r = svg.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const before = svg.getAttribute('viewBox').split(' ').map(Number);
    for (let i = 0; i < 12; i++) svg.dispatchEvent(new WheelEvent('wheel', { deltaY: -200, deltaMode: 0, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
    return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => res({ before, after: svg.getAttribute('viewBox').split(' ').map(Number) }))));
  });
  measurements.wheelBurst = { before: burst.before, after: burst.after, ratio: burst.before[2] / burst.after[2] };
  check(burst.after[2] < burst.before[2], 'wheel burst did not zoom');
  check(burst.before[2] / burst.after[2] <= Math.exp(0.25) + 0.01, 'wheel burst exceeded frame limit');
  // deltaMode line/page normalisation.
  await resetView();
  const dm = await page.evaluate(() => {
    const svg = document.querySelector('.geo-map svg.geo-svg'); const r = svg.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    function vb() { return svg.getAttribute('viewBox').split(' ').map(Number); }
    svg.dispatchEvent(new WheelEvent('wheel', { deltaY: -3, deltaMode: 1, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
    return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => {
      const line = vb();
      svg.dispatchEvent(new WheelEvent('wheel', { deltaY: -1, deltaMode: 2, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
      requestAnimationFrame(() => requestAnimationFrame(() => res({ line, page: vb() })));
    })));
  });
  measurements.deltaModes = dm;
  check(dm.line[2] < 1000 && dm.page[2] < dm.line[2], 'deltaMode normalisation failed');
  // Two-finger pointer pinch keeps the gesture midpoint.
  await resetView();
  const cBox = await page.locator('.geo-map svg.geo-svg').boundingBox();
  const cx2 = cBox.x + cBox.width / 2, cy2 = cBox.y + cBox.height / 2;
  const midBefore = await mapAt(cx2, cy2);
  const pinch = await page.evaluate(({ cx, cy }) => {
    const svg = document.querySelector('.geo-map svg.geo-svg');
    function fire(type, id, x, y) {
      svg.dispatchEvent(new PointerEvent(type, { pointerId: id, pointerType: 'touch', clientX: x, clientY: y, bubbles: true, cancelable: true, isPrimary: id === 31, button: 0, buttons: type === 'pointerup' ? 0 : 1 }));
    }
    function vb() { return svg.getAttribute('viewBox').split(' ').map(Number); }
    const before = vb();
    fire('pointerdown', 31, cx - 30, cy);
    fire('pointerdown', 32, cx + 30, cy);
    fire('pointermove', 31, cx - 50, cy + 8);
    fire('pointermove', 32, cx + 50, cy + 8);
    fire('pointerup', 31, cx - 50, cy + 8);
    fire('pointerup', 32, cx + 50, cy + 8);
    return new Promise(res => requestAnimationFrame(() => res({ before, after: vb() })));
  }, { cx: cx2, cy: cy2 });
  const midAfter = await mapAt(cx2, cy2 + 8);
  measurements.pinch = { before: pinch.before, after: pinch.after, midBefore, midAfter };
  check(pinch.after[2] < pinch.before[2], 'pointer pinch did not zoom in');
  check(Math.hypot(midAfter.x - midBefore.x, midAfter.y - midBefore.y) < 1.0, 'pointer pinch drifts gesture midpoint');
  await resetView();
  await page.locator('#geo-map').scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(out, 'desktop-zoom-controls.png'), fullPage: false });
  if (errors.length) problems.push(...errors);
  const result = { problems, errors, measurements };
  fs.writeFileSync(path.join(out, 'zoom-verification.json'), JSON.stringify(result, null, 2));
  console.log(JSON.stringify({ problemsCount: problems.length, problems, errors, measurements: { buttons: measurements.buttons.step, hoverZoomRatio: measurements.hoverWheel.before[2] / measurements.hoverWheel.after[2], trackpadPinchRatio: measurements.trackpadPinch.ratio } }, null, 2));
  await browser.close();
  process.exit(problems.length ? 1 : 0);
})();
