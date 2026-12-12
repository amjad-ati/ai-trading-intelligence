import puppeteer from 'puppeteer-core';
const B='https://ai-trading-intelligence-ten.vercel.app';
const b = await puppeteer.launch({ executablePath:'/usr/bin/google-chrome', headless:'new', args:['--no-sandbox','--disable-dev-shm-usage'] });
const p = await b.newPage();
await p.setViewport({width:1440,height:900});
await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
await new Promise(r=>setTimeout(r,2000));
await p.screenshot({path:'/downloads/ati/live/v2-login.png'});
await p.type('#email','demo@ati.local',{delay:12});
await p.type('#password','Demo#2026',{delay:12});
await Promise.all([p.waitForNavigation({waitUntil:'networkidle2',timeout:60000}).catch(()=>{}), p.click('button[type=submit]')]);
await new Promise(r=>setTimeout(r,5000));
const cycle = await p.evaluate(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.innerText.includes('تشغيل دورة')); if(b){b.click();return true;} return false;});
await new Promise(r=>setTimeout(r,10000));
const pages = [['/dashboard/','v2-dashboard'],['/signals/','v2-signals'],['/risk/','v2-risk'],['/orders/','v2-orders'],['/portfolio/','v2-portfolio']];
for (const [path,name] of pages){
  await p.goto(B+path,{waitUntil:'networkidle2',timeout:60000});
  await new Promise(r=>setTimeout(r,2500));
  await p.screenshot({path:`/downloads/ati/live/${name}.png`});
  const t = await p.evaluate(()=>document.body.innerText.replace(/\s+/g,' ').slice(0,150));
  console.log(name, '|', p.url().replace(B,''), '|', t.slice(0,100));
}
await b.close();
