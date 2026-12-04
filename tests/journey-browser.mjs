// Read-only UI acceptance against the populated public-data demo.
import {createRequire} from 'node:module';
import {readFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const url=process.env.COHORTPLANE_URL || 'http://127.0.0.1:8787';
const credential=(await readFile(process.env.COHORTPLANE_TOKEN_FILE || '.state/demo/owner.token','utf8')).trim();
const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
try {
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await mkdir('.impeccable/review/journey',{recursive:true});
 async function capture(name){
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(350);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`page overflow ${name} ${width}`);
   await page.screenshot({path:`.impeccable/review/journey/${name}-${width}.png`,fullPage:true,animations:'disabled'});
  }
  await page.setViewportSize({width:320,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`320px overflow ${name}`);
  await page.setViewportSize({width:1440,height:1000});
 }
 await page.goto(url);await page.evaluate(()=>document.fonts.ready);await capture('login');
 await page.locator('#credential').fill(credential);await page.getByRole('button',{name:'Open console'}).click();
 await page.getByRole('heading',{name:'Train models where health data lives.'}).waitFor();assert.equal(await page.locator('nav .icon').count(),10);
 for(const stage of ['nodes','evaluate','deploy','train']){
  await page.locator(`[data-action="workflow-stage"][data-id="${stage}"]`).click();
  assert.equal(await page.locator(`[data-action="workflow-stage"][data-id="${stage}"]`).getAttribute('aria-pressed'),'true');
 }
 await capture('overview');
 await page.getByRole('button',{name:'Start a training run',exact:true}).click();
 assert.equal(await page.locator('select[name="operation"]').inputValue(),'train');assert.equal(await page.locator('input[name="rounds"]').inputValue(),'6');
 await page.getByRole('button',{name:'Close',exact:true}).click();
 await page.locator('nav a[href="#overview"]').click();await page.locator('[data-action="open-node"]').first().click();
 await page.locator('.node-dossier').waitFor();await page.locator('.dataset-record summary').first().click();
 assert((await page.locator('.dataset-body').first().innerText()).includes('Provenance') || (await page.locator('.dataset-body').first().innerText()).includes('UCI'));
 await page.locator('[data-action="select-node"]').last().click();await page.locator('.dataset-record summary').first().click();await capture('nodes');
 await page.locator('nav a[href="#models"]').click();await page.getByLabel('Trace model').waitFor();
 await page.getByLabel('Trace model').selectOption({label:'Federated logistic / 6 rounds / trained'});
 assert.equal(await page.locator('.lineage-model').count(),2);await capture('lineage');
 await page.locator('.lineage-model').first().click();assert.equal(await page.getByLabel('Inspect model').inputValue(),await page.getByLabel('Trace model').inputValue());
 await page.getByLabel('Trace model').selectOption({label:'Federated logistic / 6 rounds / trained'});
 await page.getByRole('button',{name:'Inspect training',exact:true}).click();await page.getByRole('heading',{name:'Execution timeline'}).waitFor();
 await page.locator('[data-action="timeline-round"][data-id="2"]').click();await page.locator('[data-action="select-job"]').last().click();
 assert((await page.locator('.job-facts').innerText()).includes('2 of 6'));
 assert((await page.locator('.round-readout').innerText()).includes('Round 2'));
 await page.getByLabel('Only issues').check();await page.getByText('No reported issues in this round.',{exact:true}).waitFor();
 await page.getByLabel('Only issues').uncheck();await capture('execution');
 await page.getByRole('button',{name:'Refresh',exact:true}).click();await page.getByRole('heading',{name:'Execution timeline'}).waitFor();
 assert.equal(await page.locator('[data-action="timeline-round"][data-id="2"]').getAttribute('aria-pressed'),'true');
 await page.locator('nav a[href="#deployments"]').click();await capture('deployments');
 assert.deepEqual(errors,[]);
 console.log('Journey browser PASS: workflow stages, guided training form, node metadata, lineage navigation, linked model selection, round/job selection, issue filter, refresh persistence and 320/390/1440 layouts.');
} finally {await browser.close();}
