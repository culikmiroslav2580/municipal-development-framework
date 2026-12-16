/* Rendered publication acceptance audit (optional tool; needs Node + Playwright).
 *
 * Usage:
 *   PLAYWRIGHT_MODULE=/path/to/playwright node tools/publication_browser_audit.cjs SITE_DIR OUT_DIR
 * Optional: CHROMIUM_PATH=/path/to/chromium-or-headless-shell
 *
 * Checks 390/768/1440 px renders with JavaScript, keyboard table scrolling, disabled
 * JavaScript, viewport overflow, narrow text columns, accessible
 * tables, clipped SVG/chart labels, and failed or external requests.
 * It never modifies the generated site.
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
const outDir = path.resolve(process.argv[3]);
fs.mkdirSync(outDir, { recursive: true });

const pages = [
  'index.html','obyvatelstvo.html','finance.html','rud.html','fiskalni-scenare.html',
  'bydleni.html','potreba-bydleni.html','uzemi.html','uzemni-plany.html','kapacita.html',
  'souvislosti.html','mapy.html','zdroje-metodika-a-omezeni.html'
].filter(p => fs.existsSync(path.join(site, p)));
if (!pages.includes('index.html')) {
  console.error('No publication found: ' + site + ' has no index.html');
  process.exit(2);
}
const viewports = [
  { name: 'mobile', width: 390, height: 844 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'desktop', width: 1440, height: 1000 },
];
const screenshotPages = new Set(['index.html','obyvatelstvo.html','finance.html','potreba-bydleni.html','fiskalni-scenare.html','kapacita.html','souvislosti.html','mapy.html']);

(async () => {
  const executablePath = process.env.CHROMIUM_PATH && fs.existsSync(process.env.CHROMIUM_PATH) ? process.env.CHROMIUM_PATH : undefined;
  const browser = await chromium.launch({ ...(executablePath ? { executablePath } : {}), headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  const report = { site, executablePath, checks: [], problems: [] };
  const addProblem = (scope, problem) => report.problems.push({ scope, problem });

  for (const vp of viewports) {
    const context = await browser.newContext({ offline: true, viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1 });
    for (const pageName of pages) {
      const page = await context.newPage();
      const consoleErrors = [];
      const pageErrors = [];
      const failedRequests = [];
      const externalRequests = [];
      page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
      page.on('pageerror', err => pageErrors.push(String(err)));
      page.on('requestfailed', req => failedRequests.push(req.url()));
      page.on('request', req => { if (!req.url().startsWith('file://')) externalRequests.push(req.url()); });
      await page.goto('file://' + path.join(site, pageName), { waitUntil: 'load' });
      await page.waitForTimeout(300);
      const metrics = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const issues = [];
        const docOverflow = document.documentElement.scrollWidth - vw;
        if (docOverflow > 2) issues.push({ type: 'page_overflow', amount: docOverflow });
        // visible elements outside viewport (exclude descendants of scrollable wrappers)
        const visible = el => {
          if (!el) return false;
          const s = getComputedStyle(el);
          if (s.display === 'none' || s.visibility === 'hidden' || s.opacity === '0') return false;
          const r = el.getBoundingClientRect();
          return r.width > 0 && r.height > 0;
        };
        const inScroller = el => !!el.closest('.table-wrap, .geo-panel, .lvd-panel, .geo-mapstage');
        for (const el of document.querySelectorAll('main *')) {
          if (!visible(el) || inScroller(el)) continue;
          const r = el.getBoundingClientRect();
          if (r.right > vw + 3 || r.left < -3) {
            if (!el.closest('svg') && !el.closest('.geo-map') && !el.closest('.lvd-explorer')) {
              issues.push({ type: 'element_overflow', tag: el.tagName, cls: el.className && String(el.className).slice(0,80), left: Math.round(r.left), right: Math.round(r.right) });
              if (issues.length > 8) break;
            }
          }
        }
        // narrow text columns in tables
        for (const cell of document.querySelectorAll('table th, table td')) {
          if (!visible(cell)) continue;
          const text = (cell.innerText || '').trim();
          const r = cell.getBoundingClientRect();
          if (text.length > 14 && r.width < 42) {
            issues.push({ type: 'narrow_text_cell', width: Math.round(r.width), text: text.slice(0, 50) });
            if (issues.filter(i => i.type === 'narrow_text_cell').length > 6) break;
          }
          if (cell.scrollWidth > cell.clientWidth + 2 && getComputedStyle(cell).overflow !== 'visible') {
            issues.push({ type: 'cell_clipped', text: text.slice(0,40) });
          }
        }
        // SVG label clipping relative to viewBox
        for (const svg of document.querySelectorAll('svg')) {
          if (!visible(svg)) continue;
          const vb = svg.getAttribute('viewBox');
          if (!vb) continue;
          const parts = vb.split(/[ ,]+/).map(Number);
          const [vx, vy, vw, vh] = parts;
          for (const t of svg.querySelectorAll('text')) {
            if (!visible(t) || !t.textContent.trim()) continue;
            let b;
            try { b = t.getBBox(); } catch (e) { continue; }
            if (b.x < vx - 2 || b.y < vy - 2 || b.x + b.width > vx + vw + 2 || b.y + b.height > vy + vh + 2) {
              issues.push({ type: 'svg_label_clipped', text: t.textContent.slice(0, 50), bbox: [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)], viewBox: parts });
              if (issues.filter(i => i.type === 'svg_label_clipped').length > 6) break;
            }
          }
        }
        // Table accessibility basics
        for (const table of document.querySelectorAll('table')) {
          if (!visible(table)) continue;
          const wrap = table.closest('.table-wrap');
          if (!table.querySelector('caption')) issues.push({ type: 'table_no_caption' });
          if (wrap && (wrap.tabIndex < 0 || !wrap.getAttribute('role'))) {
            issues.push({ type: 'table_wrap_inaccessible' });
          }
        }
        const tables = [...document.querySelectorAll('table')].map(t => ({ visible: visible(t), caption: (t.querySelector('caption')?.innerText || '').slice(0,80), rows: t.rows.length, cols: t.rows[0] ? t.rows[0].cells.length : 0 }));
        return {
          docOverflow,
          issues,
          tableCount: document.querySelectorAll('table').length,
          visibleTableCount: tables.filter(t => t.visible).length,
          maxCols: tables.filter(t => t.visible).reduce((m, t) => Math.max(m, t.cols), 0),
          explorerReady: !!document.querySelector('.lvd-explorer.is-ready'),
          geoReady: !!document.querySelector('.geo-map.is-ready'),
          scrollableTables: [...document.querySelectorAll('.table-wrap')].filter(w => w.scrollWidth > w.clientWidth + 4).length,
        };
      });
      if (consoleErrors.length) addProblem(`${vp.name}/${pageName}`, `console errors: ${consoleErrors.slice(0,3).join(' | ')}`);
      if (pageErrors.length) addProblem(`${vp.name}/${pageName}`, `page errors: ${pageErrors.slice(0,3).join(' | ')}`);
      if (failedRequests.length) addProblem(`${vp.name}/${pageName}`, `failed requests: ${failedRequests.slice(0,3).join(' | ')}`);
      if (externalRequests.length) addProblem(`${vp.name}/${pageName}`, `external requests: ${externalRequests.slice(0,3).join(' | ')}`);
      for (const issue of metrics.issues) addProblem(`${vp.name}/${pageName}`, JSON.stringify(issue));
      report.checks.push({ viewport: vp.name, page: pageName, ...metrics });
      if (vp.name === 'mobile' || vp.name === 'desktop') {
        if (screenshotPages.has(pageName)) {
          await page.screenshot({ path: path.join(outDir, `${vp.name}-${pageName.replace('.html','')}.png`), fullPage: pageName !== 'mapy.html' });
        } else if (vp.name === 'mobile' && ['rud.html','bydleni.html','uzemi.html','uzemni-plany.html'].includes(pageName)) {
          await page.screenshot({ path: path.join(outDir, `mobile-${pageName.replace('.html','')}.png`), fullPage: true });
        }
      }
      await page.close();
    }
    await context.close();
  }

  // Keyboard test on a wide table at mobile viewport
  {
    const context = await browser.newContext({ offline: true, viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    // souvislosti.html exists only for multi-domain editions; fall back to the first page with a table.
    const keyboardPage = ['souvislosti.html', ...pages].find(p => fs.existsSync(path.join(site, p)) &&
      fs.readFileSync(path.join(site, p), 'utf8').includes('table-wrap'));
    if (!keyboardPage) { report.keyboard = { found: false, page: null }; await context.close(); }
    else {
    await page.goto('file://' + path.join(site, keyboardPage), { waitUntil: 'load' });
    await page.waitForTimeout(200);
    const kb = await page.evaluate(() => {
      const wraps = [...document.querySelectorAll('.table-wrap')].filter(w => w.checkVisibility ? w.checkVisibility() : w.offsetParent !== null);
      const target = wraps.find(w => w.scrollWidth > w.clientWidth + 4) || wraps[0];
      if (!target) return { found: false };
      target.focus();
      return { found: true, focused: document.activeElement === target, before: target.scrollLeft, scrollable: target.scrollWidth > target.clientWidth + 4, hintVisible: (() => { const h = [target.nextElementSibling, target.previousElementSibling].find(x => x && x.classList && x.classList.contains('table-hint')); return !!h && !h.hidden; })() };
    });
    if (kb.found && kb.scrollable) {
      await page.keyboard.press('ArrowRight');
      await page.waitForTimeout(100);
      kb.after = await page.evaluate(() => document.activeElement.scrollLeft);
      if (!(kb.after > kb.before)) addProblem('keyboard/' + keyboardPage, `ArrowRight did not scroll focused table (${kb.before} -> ${kb.after})`);
    }
    if (kb.found && !kb.focused) addProblem('keyboard/' + keyboardPage, 'table wrapper not focusable');
    kb.page = keyboardPage;
    report.keyboard = kb;
    await context.close();
    }
  }

  // No-JS checks (mobile and desktop subsets)
  for (const vp of [{ name: 'mobile', width: 390, height: 844 }, { name: 'desktop', width: 1440, height: 1000 }]) {
    const context = await browser.newContext({ offline: true, viewport: { width: vp.width, height: vp.height }, javaScriptEnabled: false });
    for (const pageName of ['index.html','obyvatelstvo.html','finance.html','potreba-bydleni.html','kapacita.html','souvislosti.html','mapy.html','zdroje-metodika-a-omezeni.html'].filter(p => fs.existsSync(path.join(site, p)))) {
      const page = await context.newPage();
      await page.goto('file://' + path.join(site, pageName), { waitUntil: 'load' });
      const metrics = await page.evaluate((pageName) => {
        const vw = document.documentElement.clientWidth;
        const nojs = [];
        if (document.documentElement.scrollWidth - vw > 2) nojs.push('page_overflow');
        const visible = el => { if (!el) return false; const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
        const tables = [...document.querySelectorAll('table')].filter(visible);
        if (tables.length === 0) nojs.push('no_visible_tables');
        if (pageName === 'mapy.html' && ![...document.querySelectorAll('.geo-static-fallback svg')].some(visible)) nojs.push('map_static_fallback_hidden');
        if (pageName === 'potreba-bydleni.html' && !document.body.innerText.includes('Roční průběh scénářů bydlení')) nojs.push('missing annual table');
        if (pageName === 'obyvatelstvo.html' && !document.body.innerText.includes('Roční průběh demografických scénářů')) nojs.push('missing demography annual table');
        const empty = [...document.querySelectorAll('table')].filter(visible).filter(t => t.rows.length < 2).length;
        return { tables: tables.length, empty, nojs };
      }, pageName);
      for (const item of metrics.nojs) addProblem(`nojs/${vp.name}/${pageName}`, item);
      report.checks.push({ mode: 'nojs', viewport: vp.name, page: pageName, ...metrics });
      await page.close();
    }
    await context.close();
  }

  await browser.close();
  report.summary = { problems: report.problems.length, checks: report.checks.length };
  fs.writeFileSync(path.join(outDir, 'audit-report.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify({ summary: report.summary, problems: report.problems.slice(0, 60), keyboard: report.keyboard }, null, 2));
  process.exitCode = report.problems.length ? 1 : 0;
})().catch(err => { console.error(err); process.exit(1); });
