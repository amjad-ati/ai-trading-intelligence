import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({ executablePath:'/usr/bin/google-chrome', headless:'new', args:['--no-sandbox','--disable-dev-shm-usage'] });
const p = await b.newPage();
await p.setViewport({width:1440,height:900});
await p.goto('https://ai-trading-intelligence-ten.vercel.app/login/', {waitUntil:'networkidle2', timeout:60000});
await new Promise(r=>setTimeout(r,1500));
await p.screenshot({path:'/downloads/ati/live/live-login-brand.png', fullPage:true});
await b.close();
console.log('shot ok');
