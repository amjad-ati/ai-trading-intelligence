import puppeteer from 'puppeteer-core';

const BASE = 'http://127.0.0.1:8123';
const OUT = '/downloads/ati/shots';

async function api(path, opts = {}, token) {
  const r = await fetch(BASE + path, {
    ...opts,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}), ...(opts.headers || {}) },
  });
  return r.json();
}

const demo = await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ email: 'demo@ati.local', password: 'Demo#2026' }) });
const admin = await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ email: 'admin@ati.local', password: 'Admin#2026' }) });
console.log('login ok', !!demo.access_token, !!admin.access_token);

const cycle = await api('/api/cycles/run', { method: 'POST', body: '{}' }, demo.access_token);
console.log('cycle', cycle.status, JSON.stringify(cycle.summary && { signals: cycle.summary.signals, executed: cycle.summary.executed, rejected: cycle.summary.rejected }));

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/google-chrome',
  headless: 'new',
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--lang=ar'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });

async function session(tok, user, pages) {
  await page.goto(BASE + '/login/', { waitUntil: 'networkidle0' });
  await page.evaluate((t, u) => {
    localStorage.setItem('ati_access_token', t);
    localStorage.setItem('ati_refresh_token', 'x');
    localStorage.setItem('ati_user', JSON.stringify(u));
  }, tok, user);
  for (const p of pages) {
    await page.goto(BASE + p, { waitUntil: 'networkidle0' });
    await new Promise(r => setTimeout(r, 1500));
    const name = p.replace(/\//g, '') || 'root';
    await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
    const title = await page.title();
    const txt = await page.evaluate(() => document.body.innerText.slice(0, 120).replace(/\s+/g, ' '));
    console.log(p, '|', title, '|', txt);
  }
}

const me = await api('/api/auth/me', {}, demo.access_token);
await session(demo.access_token, me, ['/dashboard/', '/signals/', '/portfolio/', '/orders/', '/activity/', '/risk/']);
const meAdmin = await api('/api/auth/me', {}, admin.access_token);
await session(admin.access_token, meAdmin, ['/admin/']);
await browser.close();
console.log('done');
