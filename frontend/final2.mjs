import puppeteer from 'puppeteer-core';
const B='https://ai-trading-intelligence-ten.vercel.app';
const b = await puppeteer.launch({ executablePath:'/usr/bin/google-chrome', headless:'new', args:['--no-sandbox','--disable-dev-shm-usage'] });
const p = await b.newPage();
await p.setViewport({width:1440,height:900});
await p.goto(B+'/login/', {waitUntil:'networkidle2', timeout:60000});
await new Promise(r=>setTimeout(r,1500));
await p.type('#email','demo@ati.local',{delay:12});
await p.type('#password','Demo#2026',{delay:12});
await Promise.all([p.waitForNavigation({waitUntil:'networkidle2',timeout:60000}).catch(()=>{}), p.click('button[type=submit]')]);
await new Promise(r=>setTimeout(r,5000));
for (const [path,name] of [['/signals/','v3-signals'],['/orders/','v3-orders'],['/dashboard/','v3-dashboard']]){
  await p.goto(B+path,{waitUntil:'networkidle2',timeout:60000});
  await new Promise(r=>setTimeout(r,2500));
  await p.screenshot({path:`/downloads/ati/live/${name}.png`});
  console.log(name, p.url().replace(B,''));
}
await b.close();
