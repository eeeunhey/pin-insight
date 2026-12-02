// 화면 캡처 도구 (헤드리스 크롬, 설치 없이 Node 내장 WebSocket 사용)
// node tools/shot.mjs <저장폴더> <폭> <높이> <이름:스크롤위치>...
// 스크롤위치: 숫자(px) | "#id" | "#id@0.5" (스크롤 장면 안의 진행 정도)
// 환경 변수: URL=열 주소 (기본 http://127.0.0.1:8766/movo), PRE=캡처 전 실행할 JS, EVAL=끝나고 출력할 JS
// 예: URL=http://127.0.0.1:8766/v2  node tools/shot.mjs shots 1440 900 hero:0 cats:#cats@0.3
//     캐러셀: URL=file:///E:/AI직원/pin-insight-demo/carousel.html  node tools/shot.mjs carousel 1080 1350 01:0 02:1350 ... 07:8100
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [out, W, H, ...shots] = process.argv.slice(2);
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const prof = mkdtempSync(join(tmpdir(), 'cdp-'));
const proc = spawn(chrome, ['--headless=new', '--remote-debugging-port=9333', `--user-data-dir=${prof}`, '--hide-scrollbars', 'about:blank']);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ver;
for (let i = 0; i < 50; i++) { try { ver = await (await fetch('http://127.0.0.1:9333/json/list')).json(); break; } catch { await sleep(200); } }
const page = ver.find(t => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pend = {}; const logs = [];
ws.onmessage = e => { const m = JSON.parse(e.data);
  if (m.id && pend[m.id]) { pend[m.id](m); delete pend[m.id]; }
  if (m.method === 'Runtime.exceptionThrown') logs.push('EXC ' + JSON.stringify(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') logs.push('ERR ' + m.params.args.map(a => a.value || a.description).join(' '));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') logs.push('LOG ' + m.params.entry.text + ' ' + (m.params.entry.url || ''));
};
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: +W, height: +H, deviceScaleFactor: 1, mobile: +W < 600 });
await send('Page.navigate', { url: process.env.URL || 'http://127.0.0.1:8766/movo' });
await sleep(3500);
console.log('scrollWidth', await ev('document.documentElement.scrollWidth'), 'innerWidth', await ev('innerWidth'));
if (process.env.PRE) await ev(process.env.PRE);
for (const s of shots) {
  const [name, tgt] = s.split(':');
  let y;
  if (/^\d+$/.test(tgt)) y = +tgt;
  else { const [sel, p] = tgt.split('@');
    y = await ev(`(()=>{const e=document.querySelector('${sel}');const t=e.getBoundingClientRect().top+scrollY;return t+${p ? `(e.offsetHeight-innerHeight)*${p}` : '-80'}})()`); }
  await ev(`window.scrollTo({top:${y},behavior:'instant'})`);
  await sleep(1400);
  const r = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(out, `${name}-${W}.png`), Buffer.from(r.result.data, 'base64'));
}
if (process.env.EVAL) console.log('eval', JSON.stringify(await ev(process.env.EVAL)));
console.log(logs.join('\n') || 'no console errors');
ws.close(); proc.kill();
