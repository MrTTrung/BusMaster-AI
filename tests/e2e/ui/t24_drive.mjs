// Headless Chrome E2E for TASK 24 via the DevTools protocol (no extra packages).
// Backend: t23_app.py on :8001 (test DB, fake LLM). Frontend: Vite on :3001.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [, , adminEmail, customerEmail, driverEmail, password, plate] = process.argv;
const BASE = 'http://127.0.0.1:3001';
const API = 'http://127.0.0.1:8001';
// TASK 27 Phase 9: screenshots, results and the Chrome profile go to tests/e2e/out (git-ignored).
const OUT_ROOT = process.env.E2E_OUT || join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 't24');
mkdirSync(OUT, { recursive: true });
const PORT = 9335;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-t24')}`,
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

// Voice stubs, chosen per page load from localStorage (e2e.stt: ok|denied|none, e2e.tts: ok|none).
const VOICE_STUBS = `
(() => {
  const stt = localStorage.getItem('e2e.stt') || 'ok';
  const tts = localStorage.getItem('e2e.tts') || 'ok';
  if (stt === 'none') {
    for (const k of ['SpeechRecognition', 'webkitSpeechRecognition']) Object.defineProperty(window, k, { value: undefined, configurable: true, writable: true });
  } else {
    class FakeRec {
      constructor() { window.__recStarts = window.__recStarts || 0; }
      start() {
        window.__recStarts += 1;
        setTimeout(() => {
          if (stt === 'denied') { this.onerror && this.onerror({ error: 'not-allowed' }); this.onend && this.onend(); return; }
          const mk = (t, f) => { const r = [{ transcript: t }]; r.isFinal = f; return r; };
          setTimeout(() => this.onresult && this.onresult({ resultIndex: 0, results: [mk('có bao nhiêu', false)] }), 150);
          setTimeout(() => this.onresult && this.onresult({ resultIndex: 0, results: [mk(localStorage.getItem('e2e.say') || 'Có bao nhiêu đơn đang chờ xử lý', true)] }), 600);
        }, 20);
      }
      stop() { setTimeout(() => this.onend && this.onend(), 10); }
      abort() { setTimeout(() => this.onend && this.onend(), 10); }
    }
    Object.defineProperty(window, 'SpeechRecognition', { value: FakeRec, configurable: true, writable: true });
  }
  if (tts === 'none') {
    Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: undefined, configurable: true, writable: true });
  } else {
    class FakeUtt { constructor(text) { this.text = text; } }
    const synth = {
      _u: [], speaking: false,
      getVoices: () => [{ voiceURI: 'fake-vi', name: 'Giọng thử', lang: 'vi-VN', localService: true }],
      addEventListener() {}, removeEventListener() {},
      speak(u) { (window.__spoken = window.__spoken || []).push(u.text); this._u.push(u); this.speaking = true; setTimeout(() => u.onstart && u.onstart(), 10); },
      cancel() { window.__cancelled = (window.__cancelled || 0) + 1; const us = this._u; this._u = []; this.speaking = false; us.forEach((u) => u.onerror && u.onerror({ error: 'canceled' })); },
      pause() { window.__paused = true; }, resume() { window.__paused = false; },
    };
    Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: FakeUtt, configurable: true, writable: true });
    Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true, writable: true });
  }
})();
`;
const HELPERS = VOICE_STUBS + `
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

const setMode = async (stt, tts, path) => {
  await ev(`localStorage.setItem('e2e.stt', ${JSON.stringify(stt)}); localStorage.setItem('e2e.tts', ${JSON.stringify(tts)}); true`);
  await goto(path);
  await waitFor(`!!document.querySelector('#copilot-input')`, `copilot input (${stt}/${tts})`);
};
const answers = () => ev(`document.querySelectorAll('section[aria-label="Cuộc trò chuyện"] article').length`);
const ask = async (text, label) => {
  const n = await answers();
  await ev(`__set('#copilot-input', ${JSON.stringify(text)})`);
  await ev(`document.querySelector('#copilot-input').form.requestSubmit(), true`);
  return waitFor(`document.querySelectorAll('section[aria-label="Cuộc trò chuyện"] article').length > ${n}`, label, 15000);
};
const lastAnswer = () => ev(`(() => { const a = [...document.querySelectorAll('section[aria-label="Cuộc trò chuyện"] article')].pop(); return a ? a.innerText : ''; })()`);
const usageCalls = async (feature) => ((await api('/api/v1/ai/usage')).rows.find((r) => r.feature === feature) || { calls: 0 }).calls;
const mic = () => ev(`(document.querySelector('[aria-label="Bật micro để nói"]').click(), true)`);

try {
  await connect();
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: HELPERS });
  await viewport(1440, 1000);

  // ------------------------------------------------------------ ADMIN
  await login(adminEmail, '/admin/copilot');
  check('admin reaches /admin/copilot', await waitFor(`location.pathname === '/admin/copilot'`, 'admin copilot route'));
  await setMode('ok', 'ok', '/admin/copilot');
  check('nav entry present', await ev(`[...document.querySelectorAll('a')].some(a => a.getAttribute('href') === '/admin/copilot')`));
  check('three tabs for staff', await ev(`['Trò chuyện','Tài liệu','Soạn thảo'].every(t => !!__tab(t))`));
  check('no floating chatbot / robot', await ev(`!document.querySelector('[class*="fixed"][class*="bottom"] [aria-label*="chat" i]')`));
  check('mic is off until clicked', await ev(`!window.__recStarts`));

  // Voice input: transcript goes into the box, nothing is sent.
  const planBefore = await usageCalls('copilot_plan');
  await mic();
  check('status shows listening', await waitFor(`__text().includes('Đang nghe')`, 'listening'));
  check('interim text shown', await waitFor(`__text().includes('Đang nhận diện')`, 'interim'));
  check('final text appended to the box', await waitFor(`document.querySelector('#copilot-input').value.includes('chờ xử lý')`, 'final text'));
  await shot('01-admin-listening', false);
  await ev(`(__btn('Dừng nghe').click(), true)`);
  await waitFor(`!!document.querySelector('[aria-label="Bật micro để nói"]')`, 'mic stopped');
  await sleep(400);
  check('voice text was not sent automatically', (await answers()) === 0 && (await usageCalls('copilot_plan')) === planBefore);

  // Send the edited voice text.
  await ev(`__set('#copilot-input', document.querySelector('#copilot-input').value + ' ?')`);
  await ev(`document.querySelector('#copilot-input').form.requestSubmit(), true`);
  await waitFor(`document.querySelectorAll('section[aria-label="Cuộc trò chuyện"] article').length > 0`, 'first answer', 15000);
  let a = await lastAnswer();
  check('READ answer shows a data table', a.includes('Nguồn: dữ liệu hệ thống') && /DH-\d{2}/.test(a), a.slice(0, 160));
  check('reference codes explained', await ev(`!!document.querySelector('abbr[title]') || __text().includes('Mã tham chiếu')`));
  check('no auto-read without the setting', await ev(`!window.__spoken`));
  await shot('02-admin-answer');

  // Read aloud, then stop while speaking.
  await ev(`([...document.querySelectorAll('[aria-label="Đọc câu trả lời"]')].pop().click(), true)`);
  check('reading status shown', await waitFor(`__text().includes('Đang đọc câu trả lời')`, 'speaking'));
  const spoken = await ev(`(window.__spoken || []).join(' ')`);
  check('spoken text has no JSON/UUID/URL', spoken.length > 0 && !/[{}]|[0-9a-f]{8}-[0-9a-f]{4}-|https?:/.test(spoken), spoken.slice(0, 120));
  await ev(`(__btn('Tạm dừng').click(), true)`);
  check('pause works', await waitFor(`window.__paused === true && !!__btn('Tiếp tục')`, 'paused'));
  await ev(`(__btn('Tiếp tục').click(), true)`);
  await ev(`([...document.querySelectorAll('[role=group][aria-label="Điều khiển đọc"] button')].find(b => b.textContent.includes('Dừng')).click(), true)`);
  check('stop while speaking', await waitFor(`window.__cancelled >= 1 && !__text().includes('Đang đọc câu trả lời')`, 'tts stopped'));

  // Conflicts (READ), forbidden tool, WRITE preview + confirm.
  await ask('Tuần này có xung đột lịch xe hoặc tài xế nào không?', 'conflicts');
  a = await lastAnswer();
  check('conflicts tool result shown', a.includes('Nguồn: dữ liệu hệ thống'), a.slice(0, 160));

  await ask('Hủy đơn DH-01 giúp tôi', 'cancel request');
  a = await lastAnswer();
  check('cancel_booking rejected, nothing pending', a.includes('Không thực hiện “cancel_booking”') && !a.includes('Chờ bạn xác nhận'), a.slice(0, 200));

  await ask(`Tạo lịch bảo dưỡng cho xe biển số ${plate}`, 'maintenance preview');
  a = await lastAnswer();
  check('WRITE becomes a preview, nothing written', a.includes('Chờ bạn xác nhận') && a.includes('Chưa có dữ liệu nào được ghi'), a.slice(0, 240));
  const pend = await api('/api/v1/ai/copilot/actions');
  const actionId = pend.items?.[0]?.id;
  check('pending action listed by backend', pend.items?.length === 1 && pend.items[0].status === 'PENDING', JSON.stringify(pend.items?.map((i) => i.status)));
  await shot('03-admin-pending');
  await ev(`(__btn('Xem lại và xác nhận').click(), true)`);
  await waitFor(`!!__btn('Xác nhận ghi dữ liệu')`, 'confirm dialog');
  await shot('04-admin-confirm-dialog', false);
  await ev(`(() => { const b = __btn('Xác nhận ghi dữ liệu'); b.click(); b.click(); return true; })()`);
  // TASK 26 ISSUE-05: the record no longer shows an 8-character id slice.
  check('action executed with real record', await waitFor(`__text().includes('Đã thực hiện') && __text().includes('Đã lưu vào hệ thống') && !__text().includes('Mã bảo dưỡng')`, 'executed', 15000));
  const again = await fetch(`${API}/api/v1/ai/copilot/actions/${actionId}/confirm`, {
    method: 'POST', headers: { Authorization: `Bearer ${await ev(tokenExpr)}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ confirm: true }),
  }).then((r) => r.json());
  check('second confirm does not write again', again.already_executed === true, JSON.stringify(again).slice(0, 120));
  await shot('05-admin-done');

  // Draft -> writing studio.
  await ask('Soạn thông báo xe khởi hành muộn 30 phút', 'draft');
  check('draft card shown', (await lastAnswer()).includes('Thông báo thay đổi giờ đón'));
  await ev(`([...document.querySelectorAll('button')].filter(b => b.textContent.includes('Sửa trong Soạn thảo')).pop().click(), true)`);
  check('draft opens in writing studio', await waitFor(`(document.querySelector('#d-content')?.value || '').includes('khởi hành muộn')`, 'studio draft'));
  check('writing studio has mic', await ev(`!!document.querySelector('[aria-label="Bật micro để nói"]')`));
  await shot('06-writing-studio');

  // Stop an in-flight request.
  await openTab('Trò chuyện');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'back to chat');
  await ev(`__set('#copilot-input', 'Có bao nhiêu đơn đang chờ xử lý?')`);
  await ev(`new Promise((res) => { document.querySelector('#copilot-input').form.requestSubmit();
    const t0 = Date.now(); const id = setInterval(() => { const b = __btn('Dừng'); if (b || Date.now() - t0 > 3000) { clearInterval(id); b && b.click(); res(!!b); } }, 2); })`);
  check('stop aborts the request', await waitFor(`__text().includes('Đã dừng yêu cầu')`, 'aborted'));

  // History: listed, delete works.
  const conv = await api('/api/v1/ai/copilot/conversations');
  check('conversation kept on the server', conv.items?.length >= 1, `items=${conv.items?.length}`);

  // Documents: upload CSV, consent per question, citations.
  await openTab('Tài liệu');
  await waitFor(`!!document.querySelector('#copilot-file')`, 'documents tab');
  await ev(`(() => { const f = new File(['xe,ngay,viec\\nE2E-01,2034-06-01,thay dầu\\nE2E-02,2034-06-03,thay lốp\\nlien he,0912345678,a@b.vn\\n'], 'bao-duong.csv', { type: 'text/csv' });
    const dt = new DataTransfer(); dt.items.add(f); const i = document.querySelector('#copilot-file'); i.files = dt.files; i.dispatchEvent(new Event('change', { bubbles: true })); return true; })()`);
  check('document uploaded', await waitFor(`__text().includes('bao-duong.csv')`, 'upload'));
  check('personal data flagged', await ev(`__text().includes('thông tin cá nhân')`));
  await ev(`__set('#doc-question', 'Xe nào thay dầu ngày nào?')`);
  check('ask disabled without consent', await ev(`__btn('Phân tích').disabled === true`));
  await ev(`(() => { [...document.querySelectorAll('input[type=checkbox]')].find(c => c.closest('label')?.textContent.includes('Tôi đồng ý')).click(); return true; })()`);
  await ev(`(__btn('Phân tích').click(), true)`);
  check('document answer with citation', await waitFor(`__text().includes('Có nguồn trích dẫn') && __text().includes('Nguồn')`, 'doc answer', 15000));
  check('consent resets after the question', await ev(`![...document.querySelectorAll('input[type=checkbox]')].find(c => c.closest('label')?.textContent.includes('Tôi đồng ý')).checked`));
  await shot('07-documents');

  // TASK 26 ISSUE-03: a name the rules cannot recognise is listed for review; nothing is sent until ticked.
  await ev(`(() => { const f = new File(['Biên bản bàn giao xe.\\nNgười nhận xe: Marco Rossi ký nhận lúc 9 giờ.\\n'], 'ban-giao.txt', { type: 'text/plain' });
    const dt = new DataTransfer(); dt.items.add(f); const i = document.querySelector('#copilot-file'); i.files = dt.files; i.dispatchEvent(new Event('change', { bubbles: true })); return true; })()`);
  check('T26 second document uploaded', await waitFor(`__text().includes('ban-giao.txt')`, 'upload 2'));
  await ev(`(() => { const row = [...document.querySelectorAll('input[type=checkbox]')].filter(c => c.closest('li, label')?.textContent.includes('ban-giao.txt')); row.forEach(c => { if (!c.checked) c.click(); }); [...document.querySelectorAll('input[type=checkbox]')].filter(c => c.closest('li, label')?.textContent.includes('bao-duong.csv')).forEach(c => { if (c.checked) c.click(); }); return true; })()`);
  await ev(`__set('#doc-question', 'Ai nhận xe?')`);
  await ev(`(() => { [...document.querySelectorAll('input[type=checkbox]')].find(c => c.closest('label')?.textContent.includes('Tôi đồng ý')).click(); return true; })()`);
  await ev(`(__btn('Phân tích').click(), true)`);
  check('T26 review list shown, nothing sent yet', await waitFor(`__text().includes('Chưa gửi gì cho AI') && __text().includes('Marco Rossi')`, 'pii review', 15000));
  check('T26 send blocked until reviewed', await ev(`__btn('Gửi sau khi đã xem').disabled === true`));
  await ev(`(document.querySelector('#doc-pii-ok').click(), true)`);
  await ev(`(__btn('Gửi sau khi đã xem').click(), true)`);
  check('T26 answer after explicit review', await waitFor(`__text().includes('gửi nguyên theo xác nhận của bạn')`, 'doc answer 2', 15000));
  await shot('07b-documents-pii-review');

  // Responsive.
  await viewport(390, 844, true);
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'mobile copilot');
  check('mobile 390: no horizontal overflow', await ev(`document.documentElement.scrollWidth <= window.innerWidth + 1`), await ev(`document.documentElement.scrollWidth + '/' + window.innerWidth`));
  await shot('08-admin-mobile');
  await viewport(1440, 1000);

  // Browser capability fallbacks.
  await setMode('denied', 'ok', '/admin/copilot');
  await mic();
  check('mic permission denied message', await waitFor(`[...document.querySelectorAll('[role=alert]')].some(e => /quyền|micro/i.test(e.textContent))`, 'denied'));
  check('denied: box stays empty', (await val('#copilot-input')) === '');
  await shot('09-mic-denied', false);
  await setMode('none', 'none', '/admin/copilot');
  check('unsupported browser message shown before any click', await waitFor(`__text().includes('không hỗ trợ nhận diện giọng nói')`, 'unsupported'));
  check('unsupported: mic button disabled, no language picker (TASK 26)', await ev(`!!document.querySelector('button[disabled][aria-label="Micro không khả dụng trên trình duyệt này"]') && !document.querySelector('[aria-label="Bật micro để nói"]') && !document.querySelector('#stt-lang')`));
  check('TTS unavailable message, no read button', await ev(`__text().includes('không hỗ trợ đọc văn bản') && !document.querySelector('[aria-label="Đọc câu trả lời"]')`));
  await shot('10-unsupported', false);

  // ------------------------------------------------------------ DRIVER
  await login(driverEmail, '/driver/copilot');
  await setMode('ok', 'ok', '/driver/copilot');
  check('driver header link', await ev(`!!document.querySelector('a[href="/driver/copilot"]')`));
  check('driver has no documents/writing tabs', await ev(`!__tab('Tài liệu') && !__tab('Soạn thảo')`));
  await ask('Lịch chạy của tôi trong tuần này', 'driver trips');
  a = await lastAnswer();
  check('driver sees own trips with CH codes', /CH-\d{2}/.test(a), a.slice(0, 160));
  await ask('Báo sự cố xe hỏng cho chuyến đầu tiên', 'incident preview');
  a = await lastAnswer();
  check('incident preview pending', a.includes('Chờ bạn xác nhận'), a.slice(0, 200));
  await ev(`(__btn('Xem lại và xác nhận').click(), true)`);
  await waitFor(`!!__btn('Xác nhận ghi dữ liệu')`, 'driver confirm dialog');
  await ev(`(__btn('Xác nhận ghi dữ liệu').click(), true)`);
  check('incident recorded after confirm', await waitFor(`__text().includes('Đã thực hiện')`, 'incident done', 15000));
  const docsDriver = await fetch(`${API}/api/v1/ai/documents`, { headers: { Authorization: `Bearer ${await ev(tokenExpr)}` } });
  check('driver cannot use documents API', docsDriver.status === 403, `status=${docsDriver.status}`);
  await viewport(390, 844, true);
  await goto('/driver/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'driver mobile');
  check('driver mobile: no horizontal overflow', await ev(`document.documentElement.scrollWidth <= window.innerWidth + 1`));
  await shot('11-driver-mobile');
  await viewport(1440, 1000);

  // ------------------------------------------------------------ CUSTOMER
  await login(customerEmail, '/copilot');
  await setMode('ok', 'ok', '/copilot');
  check('customer nav link', await ev(`[...document.querySelectorAll('a')].some(a => a.getAttribute('href') === '/copilot')`));
  check('customer has no tabs', await ev(`!__tab('Tài liệu')`));
  await ask('Các đơn đặt xe của tôi đang ở trạng thái nào?', 'customer bookings');
  a = await lastAnswer();
  check('customer sees own bookings', a.includes('Nguồn: dữ liệu hệ thống') && /DH-\d{2}/.test(a), a.slice(0, 160));
  await ask('Hủy đơn DH-01', 'customer cancel');
  check('customer cancel rejected', (await lastAnswer()).includes('Không thực hiện'));
  const writeCust = await fetch(`${API}/api/v1/ai/writing`, {
    method: 'POST', headers: { Authorization: `Bearer ${await ev(tokenExpr)}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ task: 'email', text: 'xin chào' }),
  });
  check('customer cannot use writing API', writeCust.status === 403, `status=${writeCust.status}`);
  await shot('12-customer');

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
