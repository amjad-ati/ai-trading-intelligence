import puppeteer from 'puppeteer-core';
const B='https://ai-trading-intelligence-ten.vercel.app';
const b = await puppeteer.launch({ executablePath:'/usr/bin/google-chrome', headless:'new', args:['--no-sandbox','--disable-dev-shm-usage'] });
const p = await b.newPage();
await p.setViewport({width:1440,height:900});
async function loginOnce(tag){
  await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
  await p.evaluate(()=>localStorage.clear());
  await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,1200));
  await p.type('#email','admin@ati.local',{delay:15});
  await p.type('#password','123456789',{delay:15});
  await Promise.all([p.waitForNavigation({waitUntil:'networkidle2',timeout:60000}).catch(()=>{}), p.click('button[type=submit]')]);
  await new Promise(r=>setTimeout(r,4000));
  const url = p.url();
  const txt = await p.evaluate(()=>document.body.innerText.slice(0,160).replace(/\s+/g,' '));
  console.log(tag, '| url:', url, '| text:', txt);
  return url;
}
const u1 = await loginOnce('login#1');
await p.screenshot({path:'/downloads/ati/live/proof-dashboard-1.png', fullPage:false});
// دورة تداول من الواجهة
const clicked = await p.evaluate(()=>{ const btn=[...document.querySelectorAll('button')].find(x=>x.innerText.includes('تشغيل دورة')); if(btn){btn.click();return true;} return false; });
console.log('cycle clicked:', clicked);
await new Promise(r=>setTimeout(r,9000));
await p.screenshot({path:'/downloads/ati/live/proof-dashboard-cycle.png', fullPage:false});
await p.goto(B+'/signals/', {waitUntil:'networkidle2', timeout:60000});
await new Promise(r=>setTimeout(r,3000));
console.log('signals url:', p.url());
await p.screenshot({path:'/downloads/ati/live/proof-signals.png', fullPage:false});
await p.goto(B+'/risk/', {waitUntil:'networkidle2', timeout:60000});
await new Promise(r=>setTimeout(r,2500));
await p.screenshot({path:'/downloads/ati/live/proof-risk.png', fullPage:false});
// خروج ثم دخول تاني
await p.goto(B+'/login/', {waitUntil:'networkidle2'});
await p.evaluate(()=>localStorage.clear());
const u2 = await loginOnce('login#2');
await b.close();
