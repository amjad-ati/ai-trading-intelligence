import puppeteer from 'puppeteer-core';
const BASE = 'https://ai-trading-intelligence-ten.vercel.app';
const OUT = '/downloads/ati/live';
const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: 'new', args: ['--no-sandbox','--disable-dev-shm-usage','--lang=ar'] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });

await page.goto(BASE + '/login/', { waitUntil: 'networkidle2', timeout: 60000 });
await page.type('#email', 'demo@ati.local', { delay: 20 });
await page.type('#password', 'Demo#2026', { delay: 20 });
await Promise.all([
  page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 60000 }).catch(() => {}),
  page.click('button[type=submit]'),
]);
await new Promise(r => setTimeout(r, 4000));
console.log('after login:', page.url());
await page.screenshot({ path: `${OUT}/live-dashboard.png`, fullPage: true });

// شغّل دورة تداول من زر الواجهة
const clicked = await page.evaluate(() => {
  const b = Array.from(document.querySelectorAll('button')).find(x => x.innerText.includes('تشغيل دورة'));
  if (b) { b.click(); return true; } return false;
});
console.log('cycle button clicked:', clicked);
await new Promise(r => setTimeout(r, 9000));
await page.screenshot({ path: `${OUT}/live-dashboard-after-cycle.png`, fullPage: true });

await page.goto(BASE + '/signals/', { waitUntil: 'networkidle2', timeout: 60000 });
await new Promise(r => setTimeout(r, 3000));
console.log('signals url:', page.url());
await page.screenshot({ path: `${OUT}/live-signals.png`, fullPage: true });

await page.goto(BASE + '/portfolio/', { waitUntil: 'networkidle2', timeout: 60000 });
await new Promise(r => setTimeout(r, 2500));
await page.screenshot({ path: `${OUT}/live-portfolio.png`, fullPage: true });
await browser.close();
console.log('done');
