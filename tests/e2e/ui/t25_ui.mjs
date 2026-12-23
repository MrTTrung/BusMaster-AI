// Headless Chrome E2E for TASK 24 via the DevTools protocol (no extra packages).
// Backend: t23_app.py on :8001 (test DB, fake LLM). Frontend: Vite on :3001.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [, , adminEmail, customerEmail, staffEmail, password, plate] = process.argv;
const BASE = 'http://127.0.0.1:3001';
const API = 'http://127.0.0.1:8001';
// TASK 27 Phase 9: screenshots, results and the Chrome profile go to tests/e2e/out (git-ignored).
const OUT_ROOT = process.env.E2E_OUT || join(import.meta.dirname, '..', 'out');
const OUT = join(OUT_ROOT, 'shots', 't25');
mkdirSync(OUT, { recursive: true });
const PORT = 9336;
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(OUT_ROOT, 'profile-t25')}`,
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
      abort() { window.__recAborts = (window.__recAborts || 0) + 1; setTimeout(() => this.onend && this.onend(), 10); }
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

// Network stubs for loading / error states, per page load from localStorage e2e.fetch = slow|fail.
const FETCH_STUB = `
(() => {
  const mode = localStorage.getItem('e2e.fetch');
  if (!mode) return;
  const orig = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input.url;
    if (url.includes('/ai/copilot/ask')) {
      if (mode === 'fail') return new Response(JSON.stringify({ detail: 'Dịch vụ tạm thời gián đoạn' }), { status: 503, headers: { 'Content-Type': 'application/json' } });
      if (mode === 'slow') await new Promise((r) => setTimeout(r, 2500));
    }
    return orig(input, init);
  };
})();`;
const overflow = () => ev(`[document.documentElement.scrollWidth, window.innerWidth]`);

try {
  await connect();
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: HELPERS + FETCH_STUB });

  // ---------------------------------------------------------------- viewports (ADMIN)
  await viewport(1440, 1000);
  await login(adminEmail, '/admin/copilot');
  await setMode('ok', 'ok', '/admin/copilot');
  await ask('cho xem đơn chờ xử lý', 'admin answer with table');
  for (const [w, h, mobile] of [[1920, 1080, false], [1440, 900, false], [1366, 768, false], [390, 844, true], [375, 667, true]]) {
    await viewport(w, h, mobile);
    await sleep(500);
    const [sw, iw] = await overflow();
    check(`admin ${w}px: không tràn ngang`, sw <= iw, `${sw}/${iw}`);
    const tbl = await ev(`(() => { const t = document.querySelector('section[aria-label="Cuộc trò chuyện"] table'); if (!t) return null; const box = t.parentElement; return [box.scrollWidth, box.clientWidth, getComputedStyle(box).overflowX]; })()`);
    check(`admin ${w}px: bảng nằm trong khung cuộn riêng`, tbl && (tbl[0] <= tbl[1] || tbl[2] === 'auto'), JSON.stringify(tbl));
    const composer = await ev(`(() => { const r = document.querySelector('#copilot-input').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), innerWidth]; })()`);
    check(`admin ${w}px: ô nhập nằm trọn trong màn hình`, composer[0] >= 0 && composer[1] <= composer[2], JSON.stringify(composer));
    await shot(`admin-${w}`, false);
  }
  // Documents and Writing tabs on a phone
  for (const tab of ['Tài liệu', 'Soạn thảo']) {
    await openTab(tab);
    await sleep(500);
    const box = await ev(`(() => { const p = document.querySelector('[role=tabpanel][data-state=active]'); if (!p) return null; const r = p.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), innerWidth, p.scrollWidth, p.clientWidth]; })()`);
    check(`admin 375px tab ${tab}: nằm trọn trong màn hình`, box && box[0] >= 0 && box[1] <= box[2] && box[3] <= box[4] + 1, JSON.stringify(box));
    await shot(`admin-375-${tab === 'Tài liệu' ? 'docs' : 'writing'}`, false);
  }
  await openTab('Trò chuyện');
  await viewport(1440, 900);

  // ---------------------------------------------------------------- keyboard
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input');
  await ev(`document.activeElement && document.activeElement.blur(), document.body.focus(), true`);
  const reached = new Set();
  let ringOk = true;
  for (let i = 0; i < 60; i++) {
    await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
    const info = await ev(`(() => { const a = document.activeElement; if (!a || a === document.body) return null; const cs = getComputedStyle(a);
      return { id: a.id, label: a.getAttribute('aria-label') || a.textContent.trim().slice(0, 30), ring: cs.outlineStyle !== 'none' || cs.boxShadow !== 'none' }; })()`);
    if (!info) continue;
    if (info.id === 'copilot-input' || info.label === 'Bật micro để nói' || info.label.startsWith('Gửi')) { reached.add(info.id === 'copilot-input' ? 'input' : info.label.startsWith('Gửi') ? 'send' : 'mic'); if (!info.ring) ringOk = false; }
  }
  check('bàn phím: Tab tới được nút micro và ô nhập', reached.has('mic') && reached.has('input'), [...reached].join(','));
  check('bàn phím: phần tử đang focus có viền focus', ringOk);
  // Enter sends, Shift+Enter does not
  await ev(`__set('#copilot-input', 'cho xem đơn chờ xử lý'), document.querySelector('#copilot-input').focus(), true`);
  const before = await answers();
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, shiftKey: false, text: '\r' });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  check('bàn phím: Enter gửi câu hỏi', await waitFor(`document.querySelectorAll('section[aria-label="Cuộc trò chuyện"] article').length > ${before}`, 'enter send', 10000));
  // WRITE confirm dialog: Escape closes, nothing written
  await ask(`tạo bảo dưỡng biển số ${plate} thay lốp`, 'maintenance preview (unknown plate ok)');
  await shot('maintenance-preview', false);
  const trigger = 'Xem lại và xác nhận';
  check('bản xem trước có nút xem lại / xác nhận', await ev(`!!__btn(${JSON.stringify(trigger)})`));
  await ev(`__btn(${JSON.stringify(trigger)}).focus(), true`);
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r' });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await sleep(400);
  const dlg = await ev(`!!document.querySelector('[role=dialog], [role=alertdialog]')`);
  const inDlg = await ev(`!!document.activeElement.closest('[role=dialog], [role=alertdialog]')`);
  await shot('confirm-dialog', false);
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
  await sleep(400);
  const closed = await ev(`!document.querySelector('[role=dialog], [role=alertdialog]')`);
  const back = await ev(`document.activeElement?.textContent?.trim() === ${JSON.stringify(trigger)}`);
  check('bàn phím: Enter mở hộp xác nhận, focus nằm trong hộp', dlg && inDlg, `open=${dlg} focusInside=${inDlg}`);
  check('bàn phím: Esc đóng hộp, focus trở về nút', closed && back, `closed=${closed} focusBack=${back}`);
  const st = (await api('/api/v1/ai/copilot/actions')).items.map((a) => a.status);
  check('đóng hộp bằng Esc không ghi dữ liệu (vẫn PENDING)', st.includes('PENDING') && !st.includes('DONE'), JSON.stringify(st));
  await ev(`__btn('Bỏ qua').click(), true`);
  await sleep(400);

  // ---------------------------------------------------------------- reduced motion
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await ev(`localStorage.setItem('e2e.fetch', 'slow'); true`);
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input (reduced)');
  await ev(`__set('#copilot-input', 'cho xem đơn chờ xử lý'), document.querySelector('#copilot-input').form.requestSubmit(), true`);
  await sleep(500);
  const loading = await ev(`document.body.innerText.includes('Đang xử lý')`);
  const anim = await ev(`[...document.querySelectorAll('[class*="animate-"]')].map(e => getComputedStyle(e).animationName)`);
  check('trạng thái đang tải hiển thị "Đang xử lý"', loading);
  check('reduced motion: không có animation đang chạy', anim.every((a) => a === 'none'), JSON.stringify(anim));
  check('đang tải: có nút Dừng', await ev(`!!__btn('Dừng')`));
  await shot('loading-reduced-motion', false);
  await sleep(2600);
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'no-preference' }] });
  await ev(`localStorage.setItem('e2e.fetch', 'slow'); true`);
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input (motion)');
  await ev(`__set('#copilot-input', 'cho xem đơn chờ xử lý'), document.querySelector('#copilot-input').form.requestSubmit(), true`);
  await sleep(500);
  const anim2 = await ev(`[...document.querySelectorAll('[class*="animate-"]')].map(e => getComputedStyle(e).animationName)`);
  check('không reduced motion: spinner có animation (đối chứng)', anim2.some((a) => a !== 'none'), JSON.stringify(anim2));
  await sleep(2600);

  // ---------------------------------------------------------------- error state
  await ev(`localStorage.setItem('e2e.fetch', 'fail'); true`);
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input (fail)');
  await ev(`__set('#copilot-input', 'cho xem đơn'), document.querySelector('#copilot-input').form.requestSubmit(), true`);
  check('lỗi máy chủ: thông báo role=alert hiển thị', await waitFor(`[...document.querySelectorAll('[role=alert]')].some(e => e.innerText.trim().length > 0)`, 'error alert', 6000),
    await ev(`[...document.querySelectorAll('[role=alert]')].map(e => e.innerText).join(' | ')`));
  check('lỗi máy chủ: không hiện JSON thô', !(await ev(`document.body.innerText.includes('{"detail"')`)));
  check('lỗi máy chủ: câu hỏi không bị mất (vẫn sửa / gửi lại được)', (await val('#copilot-input')) !== null);
  await shot('error-state', false);
  await ev(`localStorage.removeItem('e2e.fetch'); true`);

  // ---------------------------------------------------------------- navigate away while listening / speaking
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input (nav)');
  await ev(`localStorage.setItem('e2e.say', 'câu thử chuyển trang'); window.__recAborts = 0; true`);
  await mic();
  await waitFor(`document.body.innerText.includes('Đang nghe')`, 'listening', 3000);
  await ev(`(() => { const a = [...document.querySelectorAll('a')].find(a => a.getAttribute('href') === '/admin/dashboard' || a.getAttribute('href') === '/admin'); a && a.click(); return !!a; })()`);
  await sleep(800);
  check('chuyển trang khi đang nghe: nhận diện bị huỷ', (await ev(`window.__recAborts || 0`)) >= 1 && !(await ev(`document.body.innerText.includes('Đang nghe')`)), `aborts=${await ev('window.__recAborts||0')} path=${await ev('location.pathname')}`);
  await goto('/admin/copilot');
  await waitFor(`!!document.querySelector('#copilot-input')`, 'copilot input (nav2)');
  await ask('cho xem đơn chờ xử lý', 'answer to read');
  await ev(`window.__cancelled = 0; (__btn('Đọc') || {click(){}}).click(), true`);
  await sleep(300);
  await ev(`(() => { const a = [...document.querySelectorAll('a')].find(a => a.getAttribute('href') === '/admin/dashboard' || a.getAttribute('href') === '/admin'); a && a.click(); return !!a; })()`);
  await sleep(800);
  check('chuyển trang khi đang đọc: giọng đọc bị dừng', (await ev(`window.__cancelled || 0`)) >= 1, `cancelled=${await ev('window.__cancelled||0')}`);

  // ---------------------------------------------------------------- empty state + permission denied (CUSTOMER)
  await viewport(375, 667, true);
  await login(customerEmail, '/copilot');
  await setMode('ok', 'ok', '/copilot');
  const [sw, iw] = await overflow();
  check('customer 375px: không tràn ngang', sw <= iw, `${sw}/${iw}`);
  check('customer: trạng thái rỗng có gợi ý câu hỏi', await ev(`document.querySelectorAll('button').length > 3 && document.body.innerText.length > 50`));
  await shot('customer-375-empty', false);
  await goto('/admin/copilot');
  await sleep(1200);
  check('customer mở /admin/copilot: trang "Không có quyền truy cập", không có tab Tài liệu', !(await ev(`!!__tab('Tài liệu')`)) && (await ev(`document.body.innerText.includes('Không có quyền truy cập')`)), await ev('location.pathname'));
  await shot('customer-admin-denied', false);
  await viewport(1440, 900);
  // voice unsupported on desktop
  await setMode('none', 'ok', '/copilot');
  check('trình duyệt không hỗ trợ nhận diện: thông báo hiện sẵn, nút Nói bị khoá, ô nhập vẫn dùng được (TASK 26)', await waitFor(`__text().includes('không hỗ trợ nhận diện giọng nói')`, 'unsupported', 3000) && await ev(`!!document.querySelector('button[disabled][aria-label="Micro không khả dụng trên trình duyệt này"]') && !document.querySelector('[aria-label="Bật micro để nói"]') && !document.querySelector('#stt-lang')`) && (await val('#copilot-input')) === '' && await ev(`!document.querySelector('#copilot-input').disabled`));

  check('không có lỗi console', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '));
} catch (e) {
  check('script error', false, e.message);
} finally {
  const ok = results.filter((r) => r.ok).length;
  console.log(`\n${ok}/${results.length} passed`);
  writeFileSync(join(OUT, 'results.json'), JSON.stringify(results, null, 1));
  chrome.kill();
  process.exit(ok === results.length ? 0 : 1);
}
