import puppeteer from 'puppeteer-core';
const B='https://ai-trading-intelligence-ten.vercel.app';
const b = await puppeteer.launch({ executablePath:'/usr/bin/google-chrome', headless:'new', args:['--no-sandbox','--disable-dev-shm-usage'] });
const p = await b.newPage();
await p.setViewport({width:1440,height:900});
async function login(email,pw,tag){
  await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
  await p.evaluate(()=>localStorage.clear());
  await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,1200));
  await p.type('#email',email,{delay:15});
  await p.type('#password',pw,{delay:15});
  await Promise.all([p.waitForNavigation({waitUntil:'networkidle2',timeout:60000}).catch(()=>{}), p.click('button[type=submit]')]);
  await new Promise(r=>setTimeout(r,5000));
  console.log(tag, p.url());
}
await login('demo@ati.local','Demo#2026','demo-login#1');
await p.screenshot({path:'/downloads/ati/live/final-dashboard.png', fullPage:false});
const c = await p.evaluate(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.innerText.includes('تشغيل دورة')); if(b){b.click();return true;} return false;});
console.log('cycle clicked:',c);
await new Promise(r=>setTimeout(r,10000));
await p.screenshot({path:'/downloads/ati/live/final-dashboard-after-cycle.png', fullPage:false});
await p.goto(B+'/signals/',{waitUntil:'networkidle2'}); await new Promise(r=>setTimeout(r,3000));
await p.screenshot({path:'/downloads/ati/live/final-signals.png', fullPage:false});
console.log('signals:', p.url());
await p.goto(B+'/risk/',{waitUntil:'networkidle2'}); await new Promise(r=>setTimeout(r,2500));
await p.screenshot({path:'/downloads/ati/live/final-risk.png', fullPage:false});
await login('admin@ati.local','123456789','admin-login#2');
await b.close();
