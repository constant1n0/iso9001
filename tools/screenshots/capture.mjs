// Takes the README screenshots from a running installation loaded with the demo data.
//
//   ISO9001_DEMO_PASSWORD=... node tools/screenshots/capture.mjs [base URL] [output directory]
//
// Defaults: http://localhost:8000 and docs/img. Needs Node 22 or later and Google Chrome
// (CHROME_BIN names another binary); `pdftoppm` (poppler) turns the PDF minutes into an image.
// No npm dependency: Chrome is driven through the DevTools protocol. See README.md here.
import { spawn, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const WIDTH = 1440;
const HEIGHT = 900;
const HEADROOM = 88;
const ADMINISTRATOR = 'admin.demo';

// Record ids are those of a freshly seeded database: `flask seed-demo` is deterministic.
// `top` scrolls that element to the top of the window, below the page header.
// `user` signs in as another demo user: the auditor is the one who verifies corrective actions.
const SCREENS = [
  { path: '/dashboard/', name: 'dashboard' },
  { path: '/dashboard/', name: 'dashboard-trends', top: '#tendencias' },
  { path: '/no_conformidades/5', name: 'nonconformity', top: '#acciones', user: 'auditor.demo' },
  { path: '/documents/3', name: 'document-revisions', top: '#historial' },
  { path: '/riesgos/', name: 'risk-heat-map' },
  { path: '/competencias/matriz', name: 'competence-matrix' },
  { path: '/registro-auditoria/', name: 'audit-log' },
  { path: '/configuracion/', name: 'settings' },
];
const PDF = { path: '/revisiones-direccion/1/pdf', name: 'management-review-minutes' };

const base = (process.argv[2] ?? 'http://localhost:8000').replace(/\/$/, '');
const outDir = resolve(process.argv[3] ?? 'docs/img');
const password = process.env.ISO9001_DEMO_PASSWORD;
if (!password) {
  console.error('Set ISO9001_DEMO_PASSWORD to the password of the demo users.');
  process.exit(2);
}
mkdirSync(outDir, { recursive: true });

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const work = mkdtempSync(join(tmpdir(), 'iso9001-screenshots-'));
const port = 9300 + Math.floor(Math.random() * 500);
const chrome = spawn(process.env.CHROME_BIN ?? 'google-chrome', [
  '--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${join(work, 'profile')}`,
  '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', '--lang=es-ES', 'about:blank',
], { stdio: 'ignore' });

async function finish(code, message) {
  if (message) console.error(message);
  const exited = new Promise((done) => chrome.once('exit', done));
  chrome.kill();
  await Promise.race([exited, sleep(3000)]);
  try {
    rmSync(work, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  } catch {
    // Chrome may still be writing its profile; it lives in the system temporary directory.
  }
  process.exit(code);
}

let targets;
for (let attempt = 0; attempt < 80 && !targets; attempt += 1) {
  try {
    targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  } catch {
    await sleep(250);
  }
}
if (!targets) await finish(1, 'Chrome did not start.');

const socket = new WebSocket(targets.find((target) => target.type === 'page').webSocketDebuggerUrl);
await new Promise((opened) => socket.addEventListener('open', opened, { once: true }));
let sequence = 0;
const pending = new Map();
const listeners = new Set();
socket.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  } else {
    listeners.forEach((listener) => listener(message));
  }
});
const send = (method, params = {}) => new Promise((answered) => {
  sequence += 1;
  pending.set(sequence, answered);
  socket.send(JSON.stringify({ id: sequence, method, params }));
});
const loaded = () => new Promise((fired) => {
  const listener = (message) => {
    if (message.method === 'Page.loadEventFired') {
      listeners.delete(listener);
      fired();
    }
  };
  listeners.add(listener);
});
const evaluate = async (expression) => {
  const answer = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  return answer.result?.result?.value;
};
// After the load event: web fonts ready and chart animations finished.
const settle = async () => {
  await evaluate('document.fonts.ready.then(() => true)');
  await sleep(1500);
};
const go = async (url) => {
  const done = loaded();
  await send('Page.navigate', { url });
  await done;
  await settle();
};

let signedInAs;
async function signIn(user) {
  if (user === signedInAs) return;
  await send('Network.clearBrowserCookies');
  await go(`${base}/login`);
  await evaluate(`(() => {
    document.querySelector('[name=username]').value = ${JSON.stringify(user)};
    document.querySelector('[name=password]').value = ${JSON.stringify(password)};
    return true;
  })()`);
  const done = loaded();
  await evaluate("document.querySelector('[name=password]').form.submit()");
  await done;
  await settle();
  if ((await evaluate('location.pathname')).startsWith('/login')) {
    await finish(1, `Sign-in as ${user} failed. Check the password, and use http://localhost: `
      + 'the session cookie is Secure, so another plain-HTTP address does not keep the session.');
  }
  signedInAs = user;
}

await send('Page.enable');
await send('Network.enable');
await send('Emulation.setDeviceMetricsOverride', {
  width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false,
});

for (const screen of SCREENS) {
  await signIn(screen.user ?? ADMINISTRATOR);
  await go(base + screen.path);
  if (screen.top) {
    await evaluate(`(() => {
      document.querySelector(${JSON.stringify(screen.top)}).scrollIntoView(true);
      window.scrollBy(0, -${HEADROOM});
      return true;
    })()`);
    await sleep(300);
  }
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(outDir, `${screen.name}.png`), Buffer.from(shot.result.data, 'base64'));
  console.log('saved', `${screen.name}.png`);
}

// The minutes are a PDF: fetch it with the session, then render its first page.
await signIn(ADMINISTRATOR);
const pdfBase64 = await evaluate(`fetch(${JSON.stringify(PDF.path)}).then(async (response) => {
  const type = response.headers.get('content-type') ?? '';
  if (!response.ok || !type.includes('pdf')) return '';
  const bytes = new Uint8Array(await response.arrayBuffer());
  let binary = '';
  for (let start = 0; start < bytes.length; start += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(start, start + 0x8000));
  }
  return btoa(binary);
})`);
if (!pdfBase64) await finish(1, `${PDF.path} did not return a PDF.`);
const pdfFile = join(work, `${PDF.name}.pdf`);
writeFileSync(pdfFile, Buffer.from(pdfBase64, 'base64'));
const rendered = spawnSync('pdftoppm', [
  '-png', '-r', '110', '-f', '1', '-l', '1', '-singlefile', pdfFile, join(outDir, PDF.name),
]);
if (rendered.status !== 0) {
  await finish(1, 'pdftoppm (poppler) could not render the PDF minutes: '
    + (rendered.error?.message ?? String(rendered.stderr)));
}
console.log('saved', `${PDF.name}.png`);

socket.close();
await finish(0);
