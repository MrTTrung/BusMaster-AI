// Headless Chrome E2E for TASK 23 via the DevTools protocol (no extra packages).
// Backend: t23_app.py on :8001 (test DB, fake LLM). Frontend: Vite on :3001.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [, , adminEmail, customerEmail, password] = process.argv;
const BASE = 'http://127.0.0.1:3001';
const API = 'http://127.0.0.1:8001';
// TASK 27 Phase 9: screenshots, results and the Chrome profile go to tests/e2e/out (git-ignored).
const OUT_ROOT = process.env.E2E_OUT || join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 't23');
mkdirSync(OUT, { recursive: true });
const PORT = 9334;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-t23')}`,
  '--no-first-run', '--window-size=1440,1000', 'about:blank'], { stdio: 'ignore' });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: Boolean(ok), detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' – ' + detail : ''}`); };
const consoleErrors = [];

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
    if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') consoleErrors.push(msg.params.args.map((a) => a.value ?? a.description).join(' '));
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
    try { if (await ev(expression)) return true; } catch { /* navigating */ }
    await sleep(150);
  }
  check(`wait: ${label}`, false, 'timeout');
  return false;
};
const goto = async (path) => { await send('Page.navigate', { url: BASE + path }); await sleep(700); };
const shot = async (name, full = true) => {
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
window.__tab = (text) => [...document.querySelectorAll('[role=tab]')].find((b) => b.textContent.trim().startsWith(text));
window.__text = () => document.body.innerText;
`;
const val = (sel) => ev(`document.querySelector(${JSON.stringify(sel)})?.value ?? null`);
const tokenExpr = 'sessionStorage.getItem(Object.keys(sessionStorage).find(k=>/token/i.test(k)))';
const api = async (path) => (await fetch(`${API}${path}`, { headers: { Authorization: `Bearer ${await ev(tokenExpr)}` } })).json();
// The tabs are Radix: they activate on mousedown, not on a synthetic click.
const openTab = (text) => ev(`(() => { const t = __tab(${JSON.stringify(text)}); if (!t) return false;
  t.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 0 })); t.click(); return true; })()`);

async function login(email, redirect) {
  await goto('/');
  await ev('sessionStorage.clear(); localStorage.clear(); true');
  await goto(`/login${redirect ? `?redirect=${encodeURIComponent(redirect)}` : ''}`);
  await waitFor(`!!document.querySelector('#f-login-1')`, 'login form');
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

  // ------------------------------------------------------------ Phase 1: customer copilot
  await login(customerEmail, '/book');
  check('customer reaches /book', await waitFor(`location.pathname === '/book'`, '/book'));
  await waitFor(`!!document.querySelector('#booking-chat-input')`, 'chat input');
  await ev(`__set('#booking-chat-input', 'Thuê xe 29 chỗ từ Thái Nguyên đi Hà Nội ngày mai, 25 người, 7h sáng, 18h về')`);
  // Two clicks in the same tick: only one AI request may be sent.
  await ev(`(() => { const b = document.querySelector('[aria-label="Gửi tin nhắn"]'); b.click(); b.click(); return true; })()`);
  await waitFor(`__text().includes('Tôi hiểu và đã điền')`, 'assistant reply with values');
  check('reply lists understood values', await ev(`__text().includes('Điểm đón: Thái Nguyên') && __text().includes('Số khách: 25')`));
  check('return clock kept without a date', (await val('#sb-ret-time')) === '18:00' && (await val('#sb-ret-date')) === '', `${await val('#sb-ret-time')} / "${await val('#sb-ret-date')}"`);
  check('assistant asks for the return date', await ev(`__text().includes('Quý khách về ngày nào?')`));
  check('form asks for both return fields', await ev(`(__btn('Xem lại và gửi yêu cầu').click(), true)`) && await ev(`__text().includes('Nhập đủ cả ngày và giờ về')`));
  const userBubbles = await ev(`[...document.querySelectorAll('[role=log] p')].filter(p => p.textContent.startsWith('Thuê xe 29 chỗ')).length`);
  check('double click sent one message', userBubbles === 1, `user messages=${userBubbles}`);
  await shot('01-customer-return-clock');

  // ------------------------------------------------------------ Phase 2/4/6: operations copilot
  await login(adminEmail, '/admin/ai-operations');
  check('admin reaches the operations copilot', await waitFor(`location.pathname === '/admin/ai-operations'`, 'ops route'));
  check('nav entry present', await ev(`[...document.querySelectorAll('a')].some(a => a.getAttribute('href') === '/admin/ai-operations')`));
  await waitFor(`__text().includes('Dữ liệu lấy lúc')`, 'snapshot loaded');
  check('KPI strip shows conflicts', await ev(`__text().includes('Cặp chuyến trùng')`));
  const before = { b: (await api('/api/v1/bookings?limit=1')).total, t: (await api('/api/v1/trips?limit=1')).total };
  await shot('02-ops-overview');

  check('no apply/confirm button on the page', await ev(`![...document.querySelectorAll('button')].some(b => /Áp dụng|Xác nhận|Phân công/.test(b.textContent))`));

  await openTab('Xung đột');
  await waitFor(`__text().includes('Trùng lịch')`, 'conflict card');
  check('conflict card has vehicle alternatives with reasons', await ev(`__text().includes('Xe có thể thay') && __text().includes('đủ cho yêu cầu')`));
  check('conflict card has driver alternatives', await ev(`__text().includes('Tài xế có thể thay') && __text().includes('E2E Tài Xế Hai')`));
  check('inactive-resource card shown', await ev(`__text().includes('Xe/tài xế không hoạt động')`));
  check('link to trips screen, not an action', await ev(`[...document.querySelectorAll('a')].some(a => a.getAttribute('href') === '/admin/trips' && a.textContent.includes('Mở màn hình Chuyến đi'))`));
  await shot('03-ops-conflicts');

  await openTab('Xe và');
  await waitFor(`__text().includes('Xe cần kiểm tra')`, 'vehicles tab');
  check('MAINTENANCE vehicle flagged', await ev(`__text().includes('Trạng thái MAINTENANCE')`));
  check('ongoing maintenance listed', await ev(`__text().includes('Đang bảo dưỡng') && __text().includes('E2E thay dầu')`));
  check('load is labelled as a count, not utilisation', await ev(`__text().includes('không phải hiệu suất sử dụng')`));
  await shot('04-ops-vehicles');

  await openTab('Hỏi');
  await waitFor(`!!document.querySelector('#ops-question')`, 'ask tab');
  const callsBefore = ((await api('/api/v1/ai/usage')).rows.find((r) => r.feature === 'operations_copilot') || { calls: 0 }).calls;
  await ev(`__set('#ops-question', 'Những chuyến nào cần xử lý trước?')`);
  await ev(`(() => { const f = document.querySelector('#ops-question').form; f.requestSubmit(); f.requestSubmit(); return true; })()`);
  await waitFor(`__text().includes('Dữ liệu thực tế')`, 'structured answer', 15000);
  check('four labelled sections', await ev(`['Dữ liệu thực tế','Nhận định của AI','Đề xuất của AI','Chưa đủ dữ liệu để kết luận'].every(s => __text().includes(s))`));
  check('aliases resolved (no TX-/CH- codes)', await ev(`!/\\b(TX|CH)-\\d{2}\\b/.test(__text())`));
  check('invented number flagged', await ev(`__text().includes('4242')`) && await ev(`__text().includes('không có trong dữ liệu gốc')`));
  check('suggestion without reason dropped', await ev(`!__text().includes('Huỷ đơn ngay')`));
  check('unknown metric key not shown', await ev(`!__text().includes('made_up_key')`));
  await shot('05-ops-answer');
  const usage = await api('/api/v1/ai/usage');
  const row = usage.rows.find((r) => r.feature === 'operations_copilot');
  check('double submit made one provider call', row && row.calls - callsBefore === 1, JSON.stringify(row && { before: callsBefore, calls: row.calls, reused: row.reused_calls }));
  const after = { b: (await api('/api/v1/bookings?limit=1')).total, t: (await api('/api/v1/trips?limit=1')).total };
  check('operations copilot wrote nothing', before.b === after.b && before.t === after.t, `${JSON.stringify(before)} -> ${JSON.stringify(after)}`);

  await viewport(390, 844, true);
  await goto('/admin/ai-operations');
  await waitFor(`__text().includes('Dữ liệu lấy lúc')`, 'mobile snapshot');
  check('mobile: no horizontal page overflow', await ev(`document.documentElement.scrollWidth <= window.innerWidth + 1`), await ev(`document.documentElement.scrollWidth + '/' + window.innerWidth`));
  await shot('06-ops-mobile');
  await viewport(1440, 1000);

  // ------------------------------------------------------------ Phase 3: analytics comparison
  await goto('/admin/booking-analytics');
  await waitFor(`!!document.querySelector('#ba-question')`, 'analytics page');
  await ev(`__set('#ba-question', 'So với kỳ trước, số đơn thay đổi thế nào?')`);
  await ev(`document.querySelector('#ba-question').form.requestSubmit(), true`);
  await waitFor(`__text().includes('So với kỳ trước (')`, 'comparison block', 15000);
  check('data scope shown', await ev(`__text().includes('Phạm vi dữ liệu:') && __text().includes('lấy lúc')`));
  check('usage card shows reuse column', await ev(`__text().includes('Dùng lại')`));
  await shot('07-analytics-comparison');

  check('no console errors', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '));
} catch (err) {
  check('script error', false, String(err));
} finally {
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} passed`);
  writeFileSync(join(OUT, 'results.json'), JSON.stringify(results, null, 2));
  try { ws?.close(); } catch { /* ignore */ }
  chrome.kill();
  process.exit(failed.length ? 1 : 0);
}
