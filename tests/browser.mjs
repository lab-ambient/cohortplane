import { createRequire } from 'node:module';
import { readFile, mkdir } from 'node:fs/promises';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const token=(await readFile(process.env.COHORTPLANE_TOKEN_FILE || '.state/demo/owner.token','utf8')).trim();
const url=process.env.COHORTPLANE_URL || 'http://127.0.0.1:8787';
const workspace='Browser acceptance '+Date.now();
const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await mkdir('docs/screenshots',{recursive:true});
 await page.goto(url);await page.waitForTimeout(250);await page.screenshot({animations:'disabled',path:'docs/screenshots/login-1440.png',fullPage:true});
 await page.locator('#credential').fill('wrong');await page.getByRole('button',{name:'Open console'}).click();await page.getByRole('status').filter({hasText:'credential invalid'}).waitFor();
 await page.locator('#credential').fill(token);await page.getByRole('button',{name:'Open console'}).click();await page.locator('#shell').waitFor({state:'visible'});await page.evaluate(()=>document.fonts.ready);await page.getByRole('heading',{name:'Recent experiments'}).waitFor();
 for(const width of [1440,390]){await page.setViewportSize({width,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(250);await page.screenshot({animations:'disabled',path:`docs/screenshots/overview-${width}.png`,fullPage:true});}
 await page.setViewportSize({width:1440,height:1000});
 await page.locator('nav a[href="#runs"]').click();await page.getByRole('heading',{name:'Experiment ledger'}).waitFor();await page.getByRole('button',{name:'Inspect',exact:true}).first().click();await page.locator('#detail .measurements').waitFor();
 for(const width of [1440,390]){await page.setViewportSize({width,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(250);await page.screenshot({animations:'disabled',path:`docs/screenshots/run-${width}.png`,fullPage:true});}
 for(const route of ['nodes','models','deployments','apps','access','audit']){await page.locator(`nav a[href="#${route}"]`).click();await page.waitForTimeout(150);assert.equal(await page.locator(`nav a[href="#${route}"]`).getAttribute('aria-current'),'page');for(const width of [1440,390,320]){await page.setViewportSize({width,height:1000});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`overflow ${route} ${width}`);}if(['nodes','apps','audit'].includes(route)){await page.setViewportSize({width:1440,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(250);await page.screenshot({animations:'disabled',path:`docs/screenshots/${route}-1440.png`,fullPage:true});}}
 // Exercise real mutations in an isolated project; existing research runs are untouched.
 await page.locator('nav a[href="#access"]').click();await page.getByLabel('Workspace name').fill(workspace);await page.getByRole('button',{name:'Create workspace',exact:true}).click();await page.waitForTimeout(250);
 await page.locator('#project').selectOption({label:workspace});await page.waitForTimeout(200);
 await page.locator('nav a[href="#models"]').click();await page.getByRole('button',{name:'Register model',exact:true}).click();await page.getByLabel('Model name',{exact:true}).fill('Browser baseline');await page.getByRole('button',{name:'Save',exact:true}).click();await page.locator('.ledger').getByText('Browser baseline',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Register model',exact:true}).click();
 await page.getByLabel('Model name',{exact:true}).fill('Browser ONNX');
 await page.locator('textarea[name="spec"]').fill(JSON.stringify({kind:'onnx-binary-v1',features:['x'],artifact_sha256:'a'.repeat(64),input_name:'features',output_name:'probabilities'}));
 await page.getByRole('button',{name:'Save',exact:true}).click();
 await page.locator('.ledger').getByText('Browser ONNX',{exact:true}).waitFor();
 await page.getByLabel('Inspect model').selectOption({label:'Browser ONNX'});
 await page.getByRole('heading',{name:'Pinned ONNX classifier',exact:true}).waitFor();
 for(const width of [1440,390,320]){await page.setViewportSize({width,height:1000});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`ONNX overflow ${width}`);}
 await page.locator('nav a[href="#nodes"]').click();await page.getByRole('button',{name:'Enroll node'}).click();await page.getByLabel('Node name',{exact:true}).fill('Browser node');await page.getByRole('button',{name:'Save',exact:true}).click();await page.getByRole('heading',{name:'Save this credential'}).waitFor();
 const enrollment=JSON.parse(await page.locator('#issued-secret').inputValue());assert(enrollment.token.startsWith('cp_'));
 await page.getByRole('button',{name:'Refresh',exact:true}).click();await page.getByRole('button',{name:'Disable',exact:true}).click();await page.getByRole('button',{name:'Enable',exact:true}).click();await page.getByRole('button',{name:'Disable',exact:true}).waitFor();
 await page.locator('nav a[href="#runs"]').click();await page.getByRole('button',{name:'New run'}).click();await page.getByLabel('Run name',{exact:true}).fill('Invalid offline run');await page.getByRole('checkbox').check();await page.getByRole('button',{name:'Launch run'}).click();await page.getByRole('alert').filter({hasText:'Selected node unavailable'}).waitFor();
 await page.setViewportSize({width:390,height:1000});await page.evaluate(()=>scrollTo(0,0));await page.waitForTimeout(250);await page.screenshot({animations:'disabled',path:'docs/screenshots/run-form-390.png',fullPage:true});
 await page.getByRole('button',{name:'Sign out',exact:true}).click();await page.locator('#login').waitFor({state:'visible'});assert.equal(await page.evaluate(()=>sessionStorage.getItem('cohortplane-token')),null);assert.deepEqual(errors,[]);
 console.log('Browser PASS: all routes, login failures, scoped workspace creation, model/node creation, node disable, offline-run rejection, sign-out, desktop/mobile layout.');
}finally{await browser.close();}
