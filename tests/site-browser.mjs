import {createRequire} from 'node:module';
import {mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
const base=process.env.SITE_URL||'http://127.0.0.1:8796/';
try{
 const page=await browser.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(`${r.status()} ${r.url()}`);});
 await mkdir('.impeccable/review/site',{recursive:true});
 for(const route of ['index','platform','developers','experiments','compare']){
  await page.goto(`${base}${route}.html`);await page.evaluate(()=>document.fonts.ready);
  assert.equal(await page.locator('nav [aria-current]').count(),1);
  assert((await page.locator('header .brand').innerText()).includes('Lab Ambient'));
  for(const width of [1440,390,320]){
   await page.setViewportSize({width,height:1000});await page.waitForTimeout(350);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${route} overflow ${width}`);
   if(width!==320)await page.screenshot({path:`.impeccable/review/site/${route}-${width}.png`,fullPage:true});
  }
 }
 await page.goto(base+'experiments.html');
 await page.locator('.timing-comparison').first().waitFor({state:'attached'});
 assert((await page.locator('#domain-results').innerText()).includes('Flower 1.45.0'));
 assert((await page.locator('#policy-results').innerText()).includes('MLflow'));
 await page.locator('.engineering-appendix summary').click();
 await page.locator('.timing-comparison').first().waitFor();
 assert.equal(await page.locator('.timing-comparison').count(),3);
 for(const value of ['banknote','wine','wdbc']){
  await page.getByLabel('Dataset',{exact:true}).selectOption(value);
  assert((await page.locator('#domain-results').innerText()).includes(value==='banknote'?'Banknote':value==='wine'?'Red wine':'WDBC'));
 }
 assert((await page.locator('#regression-results').innerText()).includes('45 cross-domain'));
 await page.goto(base);
 for(const stage of ['1','2','3','0']){
  await page.locator(`[data-stage="${stage}"]`).click();
  assert.equal(await page.locator(`[data-stage="${stage}"]`).getAttribute('aria-pressed'),'true');
 }
 await page.getByRole('link',{name:'Run your first network'}).click();
 await page.getByRole('button',{name:'Copy commands'}).click();
 await page.waitForFunction(()=>document.querySelector('#copy-status').textContent.length>0);
 assert.match(await page.locator('#copy-status').innerText(),/Commands copied|Copy is unavailable/);
 assert.deepEqual(errors,[]);
 console.log('Site PASS: five pages, measured result charts and domain selection, 320/390/1440 layouts, branded navigation, preview stages, setup navigation, clipboard feedback, no browser/resource errors.');
}finally{await browser.close();}
