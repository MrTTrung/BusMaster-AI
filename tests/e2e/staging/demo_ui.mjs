// Browser check of the staging DEMO organization seeded by scripts/seed_staging_demo.py.
// Headless Chrome via the DevTools protocol (same helpers as staging_ui.mjs), through the
// staging proxy over HTTPS. Runs per role: public visitor, ADMIN, STAFF of each branch,
// DRIVER, CUSTOMER; desktop 1440 px and mobile 390 px.
//
//   node tests/e2e/staging/demo_ui.mjs
//
// Needs: staging with PUBLIC_ORGANIZATION_CODE=demo-busmaster and the seed applied
// (tests/e2e/out/demo_seed_accounts.json). Output: tests/e2e/out/shots/demo/*.jpg and
// tests/e2e/out/demo_ui_results.json (git-ignored).
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const OUT_ROOT = join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 'demo');
mkdirSync(OUT, { recursive: true });
const { password } = JSON.parse(readFileSync(join(OUT_ROOT, 'demo_seed_accounts.json'), 'utf8'));
const BASE = 'https://bus-staging.localhost:28443';
const PORT = 9343;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-demo')}`,
  '--ignore-certificate-errors', '--no-first-run', '--window-size=1440,1000', 'about:blank'], { stdio: 'ignore' });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: Boolean(ok), detail: String(detail).slice(0, 300) }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail && !ok ? ' - ' + String(detail).slice(0, 200) : ''}`); };
const consoleErrors = []; const serverErrors = []; const cspViolations = [];

let ws; let seq = 0; const pending = new Map();
async function connect() {
  for (let i = 0; i < 50; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const page = list.find((t) => t.type === 'page');
      if (page) { ws = new WebSocket(page.webSocketDebuggerUrl); break; }
    } catch { /* not up yet */ }
    await sleep(200);
  }
  await new Promise((r) => ws.addEventListener('open', r, { once: true }));
  ws.addEventListener('message', (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
    if (msg.method === 'Runtime.exceptionThrown') consoleErrors.push(msg.params.exceptionDetails?.exception?.description || 'exception');
    if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
      const text = msg.params.args.map((a) => a.value ?? a.description).join(' ');
      (/Content Security Policy/i.test(text) ? cspViolations : consoleErrors).push(text);
    }
    if (msg.method === 'Network.responseReceived' && msg.params.response.status >= 500) serverErrors.push(`${msg.params.response.status} ${msg.params.response.url}`);
  });
}
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq;
  pending.set(id, (m) => (m.error ? reject(new Error(`${method}: ${m.error.message}`)) : resolve(m.result)));
  ws.send(JSON.stringify({ id, method, params }));
});
const ev = async (expression) => {
  const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || 'eval error');
  return r.result.value;
};
const waitFor = async (expression, timeout = 12000) => {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    try { if (await ev(expression)) return true; } catch { /* navigating */ }
    await sleep(150);
  }
  return false;
};
const goto = async (path) => { await send('Page.navigate', { url: BASE + path }); await sleep(900); };
const shot = async (name) => {
  const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 65, captureBeyondViewport: false });
  writeFileSync(join(OUT, `${name}.jpg`), Buffer.from(r.data, 'base64'));
};
const viewport = (width, height, mobile = false) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
const HELPERS = `
window.__set = (sel, v) => { const el = document.querySelector(sel); if (!el) return false;
  const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
  el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return true; };
window.__btn = (text) => [...document.querySelectorAll('button')].find((b) => b.textContent.trim().includes(text) && !b.disabled);
window.__tab = (text) => [...document.querySelectorAll('[role=tab]')].find((b) => b.textContent.trim().startsWith(text));
window.__text = () => document.body.innerText;
`;
const text = () => ev('__text()');
const has = (s) => ev(`__text().includes(${JSON.stringify(s)})`);
const BANNER = 'DEMO · Dữ liệu minh hoạ';
const openTab = (t) => ev(`(() => { const x = __tab(${JSON.stringify(t)}); if (!x) return false;
  x.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 0 })); x.click(); return true; })()`);
const noHorizontalScroll = () => ev('document.documentElement.scrollWidth <= window.innerWidth + 1');
const errorShown = () => ev(`/Không tải được|Đã xảy ra lỗi|Something went wrong|Lỗi máy chủ/.test(__text())`);

async function login(email, expectPath) {
  await goto('/login');
  await ev('sessionStorage.clear(); localStorage.clear(); true');
  await goto('/login');
  await waitFor(`!!document.querySelector('#f-login-1')`);
  await ev(`__set('#f-login-1', ${JSON.stringify(email)}) && __set('#f-login-2', ${JSON.stringify(password)})`);
  await ev(`document.querySelector('button[type=submit]').click(), true`);
  return waitFor(`!location.pathname.startsWith('/login') && location.pathname.startsWith(${JSON.stringify(expectPath)})`, 15000);
}


try {
  await connect();
  for (const d of ['Page', 'Runtime', 'Network']) await send(`${d}.enable`);
  await send('Page.addScriptToEvaluateOnNewDocument', { source: HELPERS });
  const LEAK = /STAGING Công ty B|STAGING Nhà xe Demo|DEMO-IMP|STG[0-9A-F]{6}|Default organization/;
  const leakFree = async () => !LEAK.test(await text());
  const pageOk = async (path, expect, name) => {
    await goto(path);
    const found = await waitFor(`${JSON.stringify(expect)}.every((s) => __text().includes(s))`, 12000);
    await sleep(500);
    const err = await errorShown(); const leak = !(await leakFree());
    check(name, found && !err && !leak, `found=${found} error=${err} leak=${leak} ${(await text()).slice(0, 160)}`);
    return found && !err && !leak;
  };
  const mobilePass = async (paths, prefix) => {
    await viewport(390, 844, true);
    const bad = [];
    for (const [p, file] of paths) {
      await goto(p); await sleep(900);
      if (!(await noHorizontalScroll()) || (await errorShown())) bad.push(p);
      await shot(`${prefix}-${file}-mobile`);
    }
    await viewport(1440, 1000);
    return bad;
  };

  // ------------------------------------------------ public site = the demo organization
  await goto('/');
  check('Public home renders (demo company)', await waitFor(`document.querySelector('#root')?.innerText.length > 50`));
  check('Public pages carry the DEMO banner', await waitFor(`__text().includes(${JSON.stringify(BANNER)})`));
  await shot('01-home-desktop');
  await goto('/fleet');
  check('Fleet showcase lists demo vehicles', await waitFor(`__text().includes('Limousine 9 chỗ êm ái')`));
  await shot('02-fleet-desktop');
  await openTab('Tài xế');
  check('Fleet showcase lists demo drivers', await waitFor(`__text().includes('Anh Hùng')`));
  check('Fleet showcase shows no licence plate', !(await has('DEMO-29B01')));
  await pageOk('/blog', ['[DEMO] Giới thiệu bản trình diễn BusMaster', '[DEMO] Lên và xuống xe an toàn'], 'Journal lists the 6 approved [DEMO] posts');
  check('Journal shows all 6 posts', (await ev(`(__text().match(/\\[DEMO\\]/g) || []).length`)) >= 6);
  await shot('03-blog-desktop');
  await goto('/rides');
  check('Ride search offers approved demo stops', await waitFor(`[...document.querySelectorAll('#ride-from option')].some((o) => o.textContent.includes('Mỹ Đình'))`));
  await shot('04-rides-desktop');
  const pubBad = await mobilePass([['/', 'home'], ['/fleet', 'fleet'], ['/blog', 'blog'], ['/rides', 'rides']], '05-public');
  check('Public pages on mobile: no horizontal scroll, no error', pubBad.length === 0, pubBad.join(', '));

  // ------------------------------------------------ ADMIN
  check('Demo ADMIN signs in', await login('demo.admin@example.com', '/admin'));
  check('DEMO banner on admin screens', await waitFor(`__text().includes(${JSON.stringify(BANNER)})`));
  await goto('/admin/dashboard');
  await waitFor(`/Tổng quan|Dashboard|Bảng điều khiển/.test(__text())`);
  await sleep(2500);
  const dash = await text();
  check('Dashboard has data (6 vehicles, 5 drivers, 18 customers)', /\b6\b/.test(dash) && /\b5\b/.test(dash) && /\b18\b/.test(dash), dash.slice(0, 400));
  check('Dashboard shows no revenue invented for the demo', !/[1-9][\d.,]*\s*(₫|đ|VND)/.test(dash.replace(/0\s*(₫|đ|VND)/g, '')), dash.slice(0, 400));
  check('Dashboard: no error, no cross-company data', !(await errorShown()) && (await leakFree()));
  check('Dashboard counts Shared Ride separately (5 open, 1 running, 3 scheduled)', await ev(`(() => {
    const g = document.querySelector('[aria-label="Chỉ số đi chung theo tuyến"]'); if (!g) return false;
    const t = g.innerText; return /Chuyến đang mở bán\\s*5/.test(t) && /Chuyến đang chạy\\s*1/.test(t) && /Chuyến đã lên lịch\\s*3/.test(t); })()`),
    await ev(`document.querySelector('[aria-label="Chỉ số đi chung theo tuyến"]')?.innerText || 'strip missing'`));
  check('Dashboard system data lists 11 Shared Ride trips', /Chuyến đi chung\s*11/.test(await text()));
  await shot('10-admin-dashboard-desktop');
  await pageOk('/admin/vehicles', ['DEMO-29B01', 'DEMO-45C01'], 'Vehicles list shows the 6 demo vehicles');
  await shot('11-admin-vehicles-desktop');
  await pageOk('/admin/drivers', ['Nguyễn Văn Hùng', 'Hoàng Minh Đức'], 'Drivers list shows the 5 demo drivers');
  await pageOk('/admin/customers', ['Nguyễn Thị Hồng', 'Ngô Thị Lan'], 'Customers list shows demo customers');
  await pageOk('/admin/users', ['demo.staff.hn@example.com', 'demo.driver.duc@example.com'], 'Users screen shows the demo accounts');
  await pageOk('/admin/organization', ['Chi nhánh Hà Nội (DEMO)', 'Chi nhánh Đà Nẵng (DEMO)'], 'Organization lists 3 demo branches');
  await pageOk('/admin/vehicle-documents', ['DEMO-REGI-B01'], 'Vehicle documents listed (unverified)');
  await pageOk('/admin/vehicle-costs', ['Chi phí'], 'Vehicle costs screen loads');
  await goto('/admin/blog');
  check('Admin Journal: review queue empty (all demo posts approved)', await waitFor(`__text().includes('Không có bài viết ở trạng thái này')`));
  await ev(`__set('select[aria-label="Lọc trạng thái bài viết"]', 'PUBLISHED')`);
  check('Admin Journal: 6 published demo posts', await waitFor(`(__text().match(/\\[DEMO\\]/g) || []).length >= 6`));
  await pageOk('/admin/shared-ride', ['Hà Nội – Hải Phòng (DEMO)'], 'Shared Ride screen shows the demo routes');
  await shot('12-admin-shared-ride-desktop');
  const adminBad = await mobilePass([['/admin/dashboard', 'dashboard'], ['/admin/vehicles', 'vehicles'], ['/admin/shared-ride', 'shared-ride']], '13-admin');
  check('Admin pages on mobile: no horizontal scroll, no error', adminBad.length === 0, adminBad.join(', '));

  // ------------------------------------------------ STAFF: only its branch
  for (const [who, mine, other] of [['staff.hn', 'Hà Nội – Hải Phòng (DEMO)', 'Vũng Tàu'], ['staff.hcm', 'TP. Hồ Chí Minh – Vũng Tàu (DEMO)', 'Hải Phòng']]) {
    check(`STAFF ${who} signs in`, await login(`demo.${who}@example.com`, '/admin'));
    await goto('/admin/shared-ride');
    check(`STAFF ${who} sees its branch routes`, await waitFor(`__text().includes(${JSON.stringify(mine)})`));
    await sleep(800);
    check(`STAFF ${who} does not see another branch`, !(await has(other)) && (await leakFree()));
    await shot(`20-${who}-shared-ride-desktop`);
  }

  // ------------------------------------------------ DRIVER: its own trips
  check('DRIVER signs in', await login('demo.driver.hung@example.com', '/driver'));
  await goto('/driver/rides');
  check('DRIVER sees its trips (Hà Nội – Hải Phòng)', await waitFor(`__text().includes('Hà Nội – Hải Phòng (DEMO)')`));
  await sleep(600);
  check('DRIVER sees no other driver\'s route', !(await has('Vũng Tàu')) && !(await has('Hội An')) && (await leakFree()));
  await shot('30-driver-rides-desktop');
  const drvBad = await mobilePass([['/driver/rides', 'rides']], '31-driver');
  check('Driver page on mobile: no horizontal scroll, no error', drvBad.length === 0, drvBad.join(', '));

  // ------------------------------------------------ CUSTOMER: profile and public content
  check('CUSTOMER signs in', await login('demo.kh.lan@example.com', '/'));
  await pageOk('/profile', ['Ngô Thị Lan'], 'CUSTOMER sees its profile');
  await shot('40-customer-profile-desktop');
  await pageOk('/blog', ['[DEMO] Giới thiệu bản trình diễn BusMaster'], 'CUSTOMER sees the public Journal');
  await goto('/my-rides');
  await sleep(1500);
  check('CUSTOMER My rides: empty state, no error (demo cannot book)', !(await errorShown()) && (await leakFree()));
  const cusBad = await mobilePass([['/profile', 'profile'], ['/my-rides', 'my-rides']], '41-customer');
  check('Customer pages on mobile: no horizontal scroll, no error', cusBad.length === 0, cusBad.join(', '));

  await goto('/fleet/vehicles/00000000-0000-0000-0000-000000000000');
  await sleep(1500);
  check('Unknown vehicle page: Vietnamese message, no raw English "not found"', !/not found/i.test(await text()), (await text()).slice(0, 200));
  check('No 5xx response during the run', serverErrors.length === 0, serverErrors.join(' | '));
  check('No uncaught browser error', consoleErrors.length === 0, consoleErrors.join(' | '));
  check('No CSP violation', cspViolations.length === 0, cspViolations.join(' | '));
} catch (err) {
  check('run completed', false, err.stack || err.message);
} finally {
  writeFileSync(join(OUT_ROOT, 'demo_ui_results.json'), JSON.stringify(results, null, 1));
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} PASS`);
  try { ws?.close(); } catch { /* closed */ }
  chrome.kill();
  process.exitCode = failed ? 1 : 0;
}
