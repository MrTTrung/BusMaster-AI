// Headless Chrome E2E for TASK 20 via the DevTools protocol (no extra packages).
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [, , adminEmail, customerEmail, password] = process.argv;
const BASE = 'http://127.0.0.1:3001';
const API = 'http://127.0.0.1:8001';
// TASK 27 Phase 9: screenshots, results and the Chrome profile go to tests/e2e/out (git-ignored).
const OUT_ROOT = process.env.E2E_OUT || join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 't20');
mkdirSync(OUT, { recursive: true });
const PORT = 9333;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-t20')}`,
  '--no-first-run', '--window-size=1440,1000', 'about:blank'], { stdio: 'ignore' });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: Boolean(ok), detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' – ' + detail : ''}`); };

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
const waitFor = async (expression, label, timeout = 10000) => {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    try { if (await ev(expression)) return true; } catch { /* page navigating */ }
    await sleep(150);
  }
  check(`wait: ${label}`, false, 'timeout');
  return false;
};
const goto = async (path) => { await send('Page.navigate', { url: BASE + path }); await sleep(600); };
const shot = async (name, full = false) => {
  const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 70, captureBeyondViewport: full });
  writeFileSync(join(OUT, `${name}.jpg`), Buffer.from(r.data, 'base64'));
};
const viewport = (width, height, mobile = false) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
const HELPERS = `
window.__set = (sel, v) => { const el = document.querySelector(sel); if (!el) return false;
  const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
  el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return true; };
window.__btn = (text) => [...document.querySelectorAll('button')].find((b) => b.textContent.trim().includes(text));
window.__text = () => document.body.innerText;
`;
const helpers = () => ev(HELPERS);
const val = (sel) => ev(`document.querySelector(${JSON.stringify(sel)})?.value ?? null`);

async function login(email, redirect) {
  await goto('/');
  await ev('sessionStorage.clear(); localStorage.clear(); true');
  await goto(`/login${redirect ? `?redirect=${encodeURIComponent(redirect)}` : ''}`);
  await waitFor(`!!document.querySelector('#f-login-1')`, 'login form');
  await helpers();
  await ev(`__set('#f-login-1', ${JSON.stringify(email)}) && __set('#f-login-2', ${JSON.stringify(password)})`);
  await ev(`document.querySelector('button[type=submit]').click(), true`);
  await sleep(1200);
}

try {
  await connect();
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: HELPERS });
  await viewport(1440, 1000);

  // ------------------------------------------------------------ CUSTOMER
  await login(customerEmail, '/book');
  check('customer login returns to /book', await waitFor(`location.pathname === '/book'`, '/book after login'));
  await waitFor(`!!document.querySelector('#booking-chat-input')`, 'chat input');
  await helpers();
  await shot('01-customer-book-empty');

  await ev(`__set('#booking-chat-input', 'Tôi muốn thuê xe 29 chỗ đi từ Thái Nguyên đến Hà Nội vào ngày mai, có khoảng 25 người')`);
  await ev(`document.querySelector('[aria-label="Gửi tin nhắn"]').click(), true`);
  await waitFor(`__text().includes('Còn thiếu')`, 'assistant asks for missing time');
  check('AI fills pickup', (await val('#sb-pickup')) === 'Thái Nguyên', await val('#sb-pickup'));
  check('AI fills destination', (await val('#sb-destination')) === 'Hà Nội');
  check('AI fills passengers', (await val('#sb-passengers')) === '25');
  check('AI fills seats', (await val('#sb-seats')) === '29');
  check('AI resolves "ngày mai"', Boolean(await val('#sb-dep-date')), await val('#sb-dep-date'));
  check('assistant asks for departure time', await ev(`__text().includes('Giờ khởi hành')`));
  check('no fleet data shown to customer', !(await ev(`__text().includes('E2E') && /E2E[0-9a-f]{6}\\d/.test(__text())`)));
  await shot('02-customer-chat-turn1');

  await ev(`__set('#booking-chat-input', '7h sáng')`);
  await ev(`document.querySelector('[aria-label="Gửi tin nhắn"]').click(), true`);
  await waitFor(`document.querySelector('#sb-dep-time')?.value === '07:00'`, 'follow-up fills time');
  check('follow-up keeps earlier fields', (await val('#sb-pickup')) === 'Thái Nguyên' && (await val('#sb-passengers')) === '25');
  check('assistant reports complete draft', await ev(`__text().includes('Thông tin bắt buộc đã đủ')`));
  await shot('03-customer-chat-turn2');

  // Manual edit must stay editable and validation must catch seats < passengers.
  await ev(`__set('#sb-seats', '20')`);
  await ev(`__btn('Xem lại và gửi yêu cầu').click(), true`);
  await sleep(300);
  check('validation: seats < passengers blocked', await ev(`__text().includes('Số chỗ xe không được ít hơn số khách')`));
  await shot('04-customer-validation');
  await ev(`__set('#sb-seats', '29')`);

  const before = (await (await fetch(`${API}/api/v1/bookings`, { headers: { Authorization: `Bearer ${await ev('sessionStorage.getItem(Object.keys(sessionStorage).find(k=>/token/i.test(k)))')}` } })).json()).total;
  await ev(`__btn('Xem lại và gửi yêu cầu').click(), true`);
  await waitFor(`__text().includes('Xác nhận yêu cầu đặt xe')`, 'confirmation dialog');
  check('confirm disabled before acknowledgement', await ev(`__btn('Xác nhận gửi yêu cầu').disabled`));
  await shot('05-customer-confirm-dialog');
  await ev(`document.querySelector('[role=dialog] input[type=checkbox]').click(), true`);
  await sleep(100);
  // Double click in the same frame: only one booking may be created.
  await ev(`(() => { const b = __btn('Xác nhận gửi yêu cầu'); b.click(); b.click(); return true; })()`);
  await waitFor(`__text().includes('Đã gửi yêu cầu đặt xe')`, 'booking result');
  check('result shows PENDING status', await ev(`__text().includes('Chờ xử lý (PENDING)')`));
  await shot('06-customer-result');
  const tokenExpr = 'sessionStorage.getItem(Object.keys(sessionStorage).find(k=>/token/i.test(k)))';
  const token = await ev(tokenExpr);
  const after = (await (await fetch(`${API}/api/v1/bookings`, { headers: { Authorization: `Bearer ${token}` } })).json()).total;
  check('exactly one booking created (double click guarded)', after === before + 1, `before=${before} after=${after}`);

  await ev(`__btn('Xem chi tiết đơn').click(), true`);
  await waitFor(`location.pathname.startsWith('/my-bookings/') && __text().includes('Chi tiết đơn')`, 'booking detail');
  await shot('07-customer-booking-detail');
  await goto('/my-bookings');
  await waitFor(`__text().includes('Đơn của tôi') && document.querySelectorAll('main li').length > 0`, 'my bookings list');
  check('my bookings lists own bookings', (await ev(`document.querySelectorAll('main ul li').length`)) === after, `${await ev(`document.querySelectorAll('main ul li').length`)} vs ${after}`);
  await shot('08-customer-my-bookings');

  await goto('/admin/booking-analytics');
  await sleep(800);
  check('customer cannot open admin analytics', !(await ev(`location.pathname.startsWith('/admin') && __text().includes('Phân tích đặt xe')`)), await ev('location.pathname'));
  const apiAnalytics = await fetch(`${API}/api/v1/bookings/analytics`, { headers: { Authorization: `Bearer ${token}` } });
  check('customer gets 403 from analytics API', apiAnalytics.status === 403, String(apiAnalytics.status));

  await viewport(390, 844, true);
  await goto('/book');
  await sleep(800);
  await helpers();
  check('mobile: no horizontal overflow on /book', await ev(`document.documentElement.scrollWidth <= window.innerWidth + 1`), `${await ev('document.documentElement.scrollWidth')}px`);
  await shot('09-customer-book-mobile', true);
  await viewport(1440, 1000);

  // ------------------------------------------------------------ ADMIN
  await login(adminEmail);
  await waitFor(`location.pathname.startsWith('/admin')`, 'admin area');
  await goto('/admin/booking-analytics');
  await waitFor(`document.body.innerText.includes('Đơn trong kỳ')`, 'analytics KPIs');
  await helpers();
  await sleep(600);
  check('analytics renders charts', (await ev(`document.querySelectorAll('.recharts-bar-rectangle, .recharts-rectangle').length`)) > 0);
  await shot('10-admin-analytics', true);
  await ev(`__btn('Kỳ này có bao nhiêu booking?').click(), true`);
  await waitFor(`__text().includes('Số liệu gốc AI đã dùng')`, 'AI analytics answer');
  check('AI answer cites backend metrics', await ev(`__text().includes('Tổng số đơn trong kỳ')`));
  await goto('/admin/booking-analytics');
  await waitFor(`document.body.innerText.includes('Mức dùng AI')`, 'usage card');
  check('admin sees AI usage', await ev(`document.body.innerText.includes('Hỏi AI về số liệu') && document.body.innerText.includes('Trợ lý đặt xe (khách hàng)')`));
  await shot('11-admin-analytics-usage', true);

  await goto('/admin/ai-assistant');
  await waitFor(`!!document.querySelector('#ai-request')`, 'AI assistant');
  await helpers();
  await ev(`__set('#ai-request', 'Thuê xe 29 chỗ từ Thái Nguyên đi Hà Nội ngày mai 7h, 25 người')`);
  await ev(`__btn('Phân tích bằng AI').click(), true`);
  await waitFor(`!!document.querySelector('#ai-vehicle') && document.querySelector('#ai-vehicle').options.length > 1`, 'vehicle candidates');
  check('vehicle options show score', await ev(`[...document.querySelector('#ai-vehicle').options].some(o => o.text.includes('điểm'))`));
  check('score breakdown shown', await ev(`__text().includes('Điểm phù hợp')`));
  await shot('12-admin-ai-assistant', true);
  await ev(`__set('#ai-follow-up', 'đổi sang 9h30')`);
  await ev(`__btn('Gửi bổ sung').click(), true`);
  await waitFor(`document.querySelector('#ai-dep-time')?.value === '09:30'`, 'admin follow-up applies');
  check('admin follow-up keeps route', (await val('#ai-pickup')) === 'Thái Nguyên');
  await shot('13-admin-ai-follow-up', true);
} catch (err) {
  check('driver error', false, String(err));
} finally {
  writeFileSync(join(OUT, 'results.json'), JSON.stringify(results, null, 2));
  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} checks passed`);
  try { ws?.close(); } catch { /* ignore */ }
  chrome.kill();
  process.exit(failed ? 1 : 0);
}
