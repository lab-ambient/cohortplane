import {icon} from './icons.js';
const aliases={chart:'evaluate',deploy:'deployments',copy:'audit',code:'apps'};
for(const element of document.querySelectorAll('[data-icon]')) element.innerHTML=icon(aliases[element.dataset.icon]||element.dataset.icon);
const stages=[
 ['Connect the sites. Keep their boundaries.','Each node announces its datasets and capabilities. Its operator controls which tasks and outputs are allowed.','Enroll nodes · Declare capabilities'],
 ['Send the model. Collect permitted updates.','Local kernels train on local records. Cohortplane combines permitted updates after each round and registers the final model.','Model out · Updates back'],
 ['Evaluate against declared criteria.','Inspect per-site results and pinned inputs. Scoped evaluations create evidence against the configured criteria.','Model out · Aggregate metrics back'],
 ['Put the model to work at the node.','Governed inference checks evidence and input context. Recorded definition changes, stale evidence or revoked access block subsequent deployment checks.','Deployment out · Inference stays local']
];
for(const button of document.querySelectorAll('[data-stage]')) button.addEventListener('click',()=>{
 const [title,description,flow]=stages[Number(button.dataset.stage)];
 for(const item of document.querySelectorAll('[data-stage]')) item.setAttribute('aria-pressed',String(item===button));
 document.querySelector('#stage-title').textContent=title;
 document.querySelector('#stage-description').textContent=description;
 document.querySelector('#flow-label').textContent=flow;
});
const copy=document.querySelector('[data-copy]');
copy?.addEventListener('click',async()=>{
 const code=document.querySelector('.setup pre code').textContent;
 try{await navigator.clipboard.writeText(code);document.querySelector('#copy-status').textContent='Commands copied.';}
 catch{document.querySelector('#copy-status').textContent='Copy is unavailable. Select the commands above and copy them manually.';}
});
