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
for (const [path,name] of [['/risk/','v4-risk'],['/portfolio/','v4-portfolio'],['/plans/','v4-plans'],['/admin/','v4-admin']]){
  await p.goto(B+path,{waitUntil:'networkidle2',timeout:60000});
  await new Promise(r=>setTimeout(r,2500));
  await p.screenshot({path:`/downloads/ati/live/${name}.png`});
  const nums = await p.evaluate(()=>{const t=document.body.innerText; return (t.match(/[0-9]+/g)||[]).slice(0,8).join(',');});
  console.log(name, '| ascii digits sample:', nums || 'none');
}
await b.close();
