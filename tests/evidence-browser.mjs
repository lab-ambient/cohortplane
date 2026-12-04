import {createRequire} from 'node:module';
import {readFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const base=process.env.COHORTPLANE_URL||'http://127.0.0.1:8800';
const root=process.env.COHORTPLANE_DEMO||'.state/evidence-demo';
const planName=`Browser-reviewed plan ${Date.now()}`;
const token=(await readFile(root+'/owner.token','utf8')).trim();
const report=JSON.parse(await readFile(root+'/evidence-report.json','utf8'));
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await mkdir('.impeccable/review/evidence',{recursive:true});
 async function capture(name){for(const width of [1440,390,320]){await page.setViewportSize({width,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(350);assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${name} overflow ${width}`);if(width!==320)await page.screenshot({path:`.impeccable/review/evidence/${name}-${width}.png`,fullPage:true});}await page.setViewportSize({width:1440,height:1000});}
 await page.goto(base+'/#evidence');await page.locator('#credential').fill(token);await page.getByRole('button',{name:'Open console',exact:true}).click();
 await page.getByRole('heading',{name:'Evidence & applicability'}).waitFor();
 await page.locator(`[data-action="select-scope"][data-id="${report.current_scope_id}"]`).click();
 assert.equal(await page.locator('.scope-inspector .evidence-status').innerText(),'Eligible');
 await page.locator('.scope-inspector summary').click();await capture('eligible');
 await page.locator(`[data-action="select-scope"][data-id="${report.strict_scope_id}"]`).click();
 assert((await page.locator('.reason-list').innerText()).includes('criteria not met'));await capture('blocked');
 await page.getByRole('button',{name:'Define scope',exact:true}).click();await capture('scope-form');
 await page.getByRole('button',{name:'Close',exact:true}).click();
 await page.locator('nav a[href="#validation"]').click();await page.getByRole('heading',{name:'Budgeted validation'}).waitFor();await capture('plans');
 await page.getByRole('button',{name:'Plan validation',exact:true}).click();await page.getByLabel('Name',{exact:true}).fill(planName);await page.getByRole('button',{name:'Save',exact:true}).click();await page.getByRole('heading',{name:planName,exact:true}).waitFor();
 // The draft should launch real evaluations, never just change a client-side badge.
 const plan=page.locator('.validation-plan').filter({has:page.getByRole('heading',{name:planName,exact:true})});
 await plan.getByRole('button',{name:'Launch selected evaluations'}).click();await plan.getByRole('button',{name:'Inspect evaluation'}).waitFor();
 await plan.getByRole('button',{name:'Inspect evaluation'}).click();await page.getByRole('heading',{name:'Execution timeline'}).waitFor();
 await page.locator('nav a[href="#evidence"]').click();await page.getByRole('button',{name:'Register measurement',exact:true}).click();
 await page.getByLabel('Name',{exact:true}).fill('Browser measurement');await page.getByLabel('Device / source',{exact:true}).fill('Synthetic browser source');await page.getByLabel('Firmware / transform version',{exact:true}).fill('v1');
 await page.getByRole('button',{name:'Save',exact:true}).click();await page.locator('.definition-list summary').filter({hasText:'Browser measurement'}).last().waitFor();
 await page.locator('nav a[href="#deployments"]').click();await page.getByRole('button',{name:'Create deployment'}).click();assert.equal(await page.getByLabel('Evidence scope').getAttribute('required'),'');
 assert.deepEqual(errors,[]);console.log('Evidence browser PASS: applicability states, checks, scope form, plan creation and real launch, run navigation, measurement registration, required deployment scope, 320/390/1440 layouts.');
}finally{await browser.close();}
