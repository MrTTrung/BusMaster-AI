// Browser E2E on the STAGING stack (integration & staging validation, 2026-12-25).
// Headless Chrome via the DevTools protocol, like tests/e2e/ui/*.mjs: no extra packages.
// Every page is served through the staging Nginx proxy over HTTPS (self-signed staging
// certificate, hence --ignore-certificate-errors: local staging only).
//
//   node tests/e2e/staging/staging_ui.mjs
//
// Needs: staging_api_e2e.py run first (tests/e2e/out/staging_ids.json, staging_accounts.json).
// Output: tests/e2e/out/shots/staging/*.jpg and tests/e2e/out/staging_ui_results.json (git-ignored).
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const OUT_ROOT = join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 'staging');
mkdirSync(OUT, { recursive: true });
const { password } = JSON.parse(readFileSync(join(OUT_ROOT, 'staging_accounts.json'), 'utf8'));
const ids = JSON.parse(readFileSync(join(OUT_ROOT, 'staging_ids.json'), 'utf8'));
const BASE = 'https://bus-staging.localhost:28443';
const PORT = 9341;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-staging')}`,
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

const vnDay = (hoursAhead) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(Date.now() + hoursAhead * 3600e3));

try {
  await connect();
  for (const d of ['Page', 'Runtime', 'Network']) await send(`${d}.enable`);
  await send('Page.addScriptToEvaluateOnNewDocument', { source: HELPERS });
  await viewport(1440, 1000);

  // ------------------------------------------------ public pages (real company: no banner)
  await goto('/');
  check('Home renders over HTTPS (staging proxy)', await waitFor(`document.querySelector('#root')?.innerText.length > 50`));
  await sleep(800);
  check('Real company: no DEMO banner on public pages', !(await has(BANNER)));
  check('Home offers Charter and Shared Ride', /Thuê nguyên xe|thuê xe/i.test(await text()) && /Đi chung/i.test(await text()));
  await shot('01-home-desktop');
  await goto('/fleet');
  await waitFor(`!!__tab('Tài xế')`);
  await openTab('Tài xế');
  check('Fleet showcase lists the approved driver profile', await waitFor(`__text().includes('Tài xế STAGING')`));
  check('Fleet showcase shows no licence plate of staging vehicles', !(await ev(`/STG[0-9A-F]{6}[12]/.test(__text())`)));
  await shot('02-fleet');
  await goto('/blog');
  check('Blog lists an approved post', await waitFor(`__text().includes('STAGING Bài nháp')`));
  await goto('/rides');
  check('Ride search lists only approved stops', await waitFor(`document.querySelectorAll('#ride-from option').length > 1`)
    && !(await ev(`[...document.querySelectorAll('#ride-from option')].some(o => o.value === ${JSON.stringify(ids.stops[2])})`)));

  // ------------------------------------------------ login form validation, Vietnamese errors
  await goto('/login');
  await waitFor(`!!document.querySelector('#f-login-1')`);
  await ev(`document.querySelector('button[type=submit]').click(), true`);
  await sleep(500);
  check('Empty login form is not submitted (validation shown)', await ev(`location.pathname === '/login'`)
    && await ev(`!!document.querySelector('[aria-invalid=true]') || /Nhập|Vui lòng|bắt buộc/i.test(__text())`));
  await ev(`__set('#f-login-1', 'stg.admin.default@example.com') && __set('#f-login-2', 'sai-mat-khau-STG')`);
  await ev(`document.querySelector('button[type=submit]').click(), true`);
  check('Wrong password shows a Vietnamese error', await waitFor(`/không đúng|Sai|không chính xác/i.test(__text())`));
  await shot('03-login-error');

  // ------------------------------------------------ ADMIN (real company)
  check('ADMIN signs in to /admin', await login('stg.admin.default@example.com', '/admin'));
  check('Real company ADMIN: no DEMO banner', !(await has(BANNER)));
  const adminPages = ['dashboard', 'organization', 'users', 'vehicles', 'drivers', 'vehicle-documents', 'vehicle-costs',
    'profiles', 'reviews', 'blog', 'bookings', 'trips', 'schedule', 'shared-ride', 'customers', 'finance', 'operations'];
  const broken = [];
  for (const p of adminPages) {
    const before = serverErrors.length;
    await goto(`/admin/${p}`);
    await sleep(900);
    if (await errorShown() || serverErrors.length > before || !(await ev(`location.pathname === '/admin/${p}'`))) broken.push(p);
  }
  check(`ADMIN opens ${adminPages.length} admin screens without error or 5xx`, broken.length === 0, broken.join(', '));
  await goto('/admin/shared-ride');
  await waitFor(`!!__tab('Điểm dừng')`);
  await openTab('Điểm dừng');
  check('Stops tab shows the recorded approval basis (SM-K-Q1)', await waitFor(`__text().includes('Căn cứ:') && __text().includes('STAGING Sở Xây dựng')`));
  await shot('04-admin-stops-basis');
  await goto('/admin/vehicle-costs');
  check('Vehicle costs screen loads', await waitFor(`/Chi phí/.test(__text())`));
  await shot('05-admin-vehicle-costs');

  // Error state: the vehicles API fails -> the screen says so and offers a retry.
  await send('Network.setBlockedURLs', { urls: ['*/api/v1/vehicles*'] });
  await goto('/admin/vehicles');
  check('Error state shown when the API fails, with a retry', await waitFor(`__btn('Thử lại') && !__text().includes('STG')`, 8000), (await text()).slice(0, 200));
  check('Error state is in Vietnamese (no raw "Failed to fetch")', await has('Không kết nối được máy chủ') && !(await has('Failed to fetch')));
  await shot('06-error-state');
  await send('Network.setBlockedURLs', { urls: [] });
  await ev(`__btn('Thử lại')?.click(), true`);
  check('Retry recovers once the API is back', await waitFor(`/STG[0-9A-F]{6}/.test(__text())`));
  // Loading state: slow network -> a loading indicator before data.
  await send('Network.emulateNetworkConditions', { offline: false, latency: 2500, downloadThroughput: -1, uploadThroughput: -1 });
  await send('Page.navigate', { url: `${BASE}/admin/vehicles` });
  check('Loading state shown while data is on its way', await waitFor(`!!document.querySelector('[role=status],[aria-busy=true],.animate-pulse')`, 6000));
  await shot('07-loading-state');
  await send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  await sleep(3500);

  // ------------------------------------------------ company B (empty company) -> empty states, isolation
  check('Company B ADMIN signs in', await login('stg.admin.stgb@example.com', '/admin'));
  await goto('/admin/shared-ride');
  await waitFor(`!!__tab('Điểm dừng')`);
  await openTab('Điểm dừng');
  await sleep(1200);
  check('Company B sees an empty state, none of company A\'s stops', !(await has('STAGING Điểm')) && /Chưa có|Không có/.test(await text()));
  await shot('08-empty-state-company-b');

  // ------------------------------------------------ STAFF branch scope
  check('STAFF of branch B signs in', await login(ids.staff_b, '/admin'));
  await goto('/admin/shared-ride');
  await waitFor(`!!__tab('Điểm dừng')`);
  await openTab('Điểm dừng');
  await sleep(1200);
  check('STAFF of branch B does not see branch A stops', !(await ev(`__text().includes(${JSON.stringify(`STG-${ids.run}`.toUpperCase())})`)));
  await goto('/admin/users');
  await sleep(1200);
  check('STAFF cannot use the users screen', !(await ev(`location.pathname === '/admin/users'`)) || /không có quyền|403|Không được phép/i.test(await text()));
  await shot('09-staff-users-denied');

  // ------------------------------------------------ DRIVER
  check('DRIVER signs in to /driver', await login(ids.driver2, '/driver'));
  await goto('/driver/rides');
  check('DRIVER sees the Shared Ride trip assigned to them', await waitFor(`__text().includes(${JSON.stringify(`STAGING Tuyến ${ids.run}`)})`));
  await shot('10-driver-rides');
  const driverText = await text();
  check('DRIVER screen shows no other driver\'s licence', !driverText.includes(`STGL1${ids.run}`));

  // ------------------------------------------------ CUSTOMER: search and book a Shared Ride seat in the UI
  check('CUSTOMER signs in', await login(ids.customer, '/'));
  await goto('/rides');
  await waitFor(`document.querySelectorAll('#ride-from option').length > 1`);
  await ev(`__set('#ride-from', ${JSON.stringify(ids.stops[0])}) && __set('#ride-to', ${JSON.stringify(ids.stops[1])}) && __set('#ride-day', ${JSON.stringify(vnDay(72))})`);
  await ev(`__btn('Tìm chuyến').click(), true`);
  check('Search shows free seats on the trip', await waitFor(`__text().includes(${JSON.stringify(`STAGING Tuyến ${ids.run}`)}) && /Còn \\d+ ghế/.test(__text())`));
  await ev(`[...document.querySelectorAll('li')].find(li => li.innerText.includes(${JSON.stringify(`STAGING Tuyến ${ids.run}`)}))?.querySelector('button')?.click(), true`);
  await waitFor(`!!__btn('Xác nhận đặt')`);
  await shot('11-customer-book-dialog');
  await ev(`__btn('Xác nhận đặt').click(), true`);
  check('CUSTOMER books a seat in the browser', await waitFor(`/Đã đặt|thành công|Vé của tôi/i.test(__text()) || location.pathname === '/my-rides'`));
  await goto('/my-rides');
  check('Booking appears in My rides (stop pair, status "Đã đặt")', await waitFor(`/STAGING Điểm 0 → STAGING Điểm 1\\s*Đã đặt/.test(__text())`), JSON.stringify((await text()).slice(0, 300)));
  check('Completed ride shown as "Đã xuống xe" from the driver\'s confirmation', await has('Đã xuống xe'));
  await shot('12-my-rides');
  await goto('/my-bookings');
  check('Charter bookings listed separately (Đơn thuê xe)', await waitFor(`__text().includes('STAGING Đón 2') || __text().includes('STAGING Điểm đón Charter')`));
  await goto('/book');
  check('Charter booking form loads', await waitFor(`!!document.querySelector('form')`));
  check('Customer pages: no DEMO banner for the real company', !(await has(BANNER)));

  // ------------------------------------------------ DEMO organization
  check('Demo ADMIN signs in (staging allows demo)', await login('stg.admin.demo-staging@example.com', '/admin'));
  check('DEMO banner on the admin screens', await waitFor(`__text().includes(${JSON.stringify(BANNER)})`));
  await goto('/admin/shared-ride');
  check('DEMO banner stays on every admin screen', await waitFor(`__text().includes(${JSON.stringify(BANNER)})`));
  await shot('13-demo-banner-desktop');
  check('Desktop sidebar ends inside the window with the DEMO banner on top', await ev(`(() => {
    const a = document.querySelector('aside[aria-label="Điều hướng quản trị"]')?.getBoundingClientRect();
    const collapse = document.querySelector('[aria-label="Thu gọn thanh bên"]')?.getBoundingClientRect();
    return !!a && !!collapse && a.bottom <= window.innerHeight + 1 && collapse.bottom <= window.innerHeight + 1; })()`));
  await viewport(390, 844, true);
  await goto('/admin/dashboard');
  check('DEMO banner on mobile', await waitFor(`__text().includes(${JSON.stringify(BANNER)})`));
  check('Mobile admin: no horizontal scroll', await noHorizontalScroll());
  await ev(`[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mở menu điều hướng')?.click(), true`);
  check('Mobile admin navigation opens', await waitFor(`!!document.querySelector('[aria-label="Đóng menu điều hướng"]')`));
  await sleep(700);  // let the drawer finish sliding in
  check('Mobile navigation drawer fully on screen, below the DEMO banner and header', await ev(`(() => {
    const a = document.querySelector('aside[aria-label="Điều hướng quản trị"]')?.getBoundingClientRect();
    const h = document.querySelector('header')?.getBoundingClientRect();
    return !!a && !!h && a.left >= -1 && a.right <= window.innerWidth + 1 && a.top >= h.bottom - 1; })()`));
  await shot('14-demo-mobile-nav');

  // ------------------------------------------------ mobile public + customer
  await ev('sessionStorage.clear(); localStorage.clear(); true');
  for (const p of ['/', '/rides', '/fleet', '/blog', '/login', '/register']) {
    await goto(p);
    await sleep(600);
    check(`Mobile ${p}: renders without horizontal scroll`, await noHorizontalScroll() && !(await errorShown()));
  }
  await goto('/');
  check('Mobile public quick navigation present', await ev(`!!document.querySelector('nav[aria-label="Điều hướng nhanh"]')`));
  await shot('15-home-mobile');
  await viewport(1440, 1000);

  check('No HTTP 5xx during the whole run', serverErrors.length === 0, serverErrors.slice(0, 3).join(' | '));
  check('No Content-Security-Policy violation', cspViolations.length === 0, cspViolations.slice(0, 2).join(' | '));
  const realErrors = consoleErrors.filter((e) => !/Failed to load resource|ERR_BLOCKED_BY_CLIENT|net::ERR_/.test(e));
  check('No uncaught script error', realErrors.length === 0, realErrors.slice(0, 2).join(' | '));
} catch (e) {
  check('suite crashed', false, e.stack || e.message);
} finally {
  const passed = results.filter((r) => r.ok).length;
  writeFileSync(join(OUT_ROOT, 'staging_ui_results.json'), JSON.stringify({ passed, total: results.length, results }, null, 1));
  console.log(`\nSTAGING UI E2E: ${passed}/${results.length} PASS`);
  try { ws?.close(); } catch { /* closing */ }
  chrome.kill();
  process.exit(passed === results.length ? 0 : 1);
}
