// Views use gateway aggregates only; no record-level data enters the console.
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = v => Number.isFinite(v) ? v.toLocaleString('en-US', {maximumFractionDigits: 4}) : '—';
const fmt = (v, metric) => metric === 'accuracy' ? `${(v * 100).toFixed(1)}%` : num(v);
const name = (items, id) => items.find(x => x.id === id)?.name || id;
const panel = (title, note, body, controls = '') => `<section class="viz-panel"><div class="viz-heading"><div><h2>${title}</h2><p>${note}</p></div>${controls}</div>${body}</section>`;
const placeholder = text => `<p class="viz-empty">${text}</p>`;
function bars(items, max = Math.max(1, ...items.map(x => x.value))) {
  return `<div class="bar-list">${items.map(x => `<div class="bar-row"><div class="bar-caption">${x.id ? `<button class="chart-link" data-action="inspect" data-id="${esc(x.id)}">${esc(x.label)}</button>` : `<span>${esc(x.label)}</span>`}<strong>${esc(x.display ?? num(x.value))}</strong></div><svg viewBox="0 0 600 12" preserveAspectRatio="none" aria-hidden="true"><rect width="600" height="12" class="bar-track"/><rect width="${Math.max(0, Math.min(600, x.value / max * 600))}" height="12" class="bar-fill ${x.tone || ''}"/></svg>${x.note ? `<small>${esc(x.note)}</small>` : ''}</div>`).join('')}</div>`;
}
function select(label, attr, items, selected) {
 return `<label class="viz-select">${label}<select ${attr}>${items.map(([id, title]) => `<option value="${esc(id)}" ${id === selected ? 'selected' : ''}>${esc(title)}</option>`).join('')}</select></label>`;
}
const metrics = [['accuracy','Accuracy'],['brier','Brier score'],['log_loss','Log loss']];
function cohortKey(r) { return JSON.stringify([r.dataset_id, Object.entries(r.datasets || {}).sort(), [...r.node_ids].sort()]); }
export function comparison(data, metric = 'accuracy', cohort = '') {
 const runs = data.runs.filter(r => r.operation === 'evaluate' && r.status === 'succeeded' && Number.isFinite(r.summary?.[metric]));
 const groups = [...new Set(runs.map(cohortKey))];
 const key = groups.includes(cohort) ? cohort : groups[0];
 const chosen = runs.filter(r => cohortKey(r) === key).sort((a,b) => a.created - b.created).slice(-8);
 const provenance = [...new Set(chosen.flatMap(r => Object.values(r.dataset_provenance || {}).map(p => p.text)))];
 const controls = select('Compare metric','data-viz="comparison-metric"',metrics,metric) + (groups.length > 1 ? select('Pinned cohort','data-viz="comparison-cohort"',groups.map((g,i) => [g,`${runs.find(r=>cohortKey(r)===g).dataset_id} · cohort ${i+1}`]),key) : '');
 return panel('Evaluation comparison', `${metric === 'accuracy' ? 'Higher' : 'Lower'} is better. Latest eight completed evaluations on the same pinned nodes and dataset versions.`, chosen.length ? bars(chosen.map(r=>({label:r.name,value:r.summary[metric],display:fmt(r.summary[metric],metric),id:r.id,note:`${r.summary.n} test records · ${r.summary.nodes} nodes`})),metric === 'log_loss' ? undefined : 1) + `<p class="viz-footnote">${esc(provenance.join(' ') || 'Provenance not recorded. Verify the dataset source before interpreting results.')}</p>` : placeholder('Complete an evaluation to compare held-out results here.'),controls);
}
export function runStates(data) {
 const states = ['running','succeeded','failed','cancelled'];
 return panel('Execution state','Current state of all runs in this workspace.',data.runs.length ? bars(states.map(s=>({label:s[0].toUpperCase()+s.slice(1),value:data.runs.filter(r=>r.status===s).length,tone:s==='failed'?'bar-error':''})),data.runs.length) : placeholder('Launch an experiment to populate the execution view.'));
}
export function topology(data) {
 return panel('Compute topology','Signed tasks travel outward. Permitted aggregates return to the gateway.', `<div class="topology"><div class="topology-hub"><img src="/assets/mark.svg" alt="" width="40" height="40"><strong>Control plane</strong><span>${data.nodes.filter(n=>n.online && n.enabled).length} / ${data.nodes.length} nodes available</span><a href="#runs">Launch an experiment</a></div><div class="topology-branches">${data.nodes.length ? data.nodes.slice(0,8).map(n=>`<a class="topology-node" href="#nodes"><span class="connection-dot ${n.online && n.enabled ? 'connected' : ''}"></span><span><strong>${esc(n.name)}</strong><small>${n.enabled ? (n.online ? 'Online' : 'Offline') : 'Disabled'} · ${n.datasets.length} datasets · ${esc(n.kernels.join(' / ') || 'Awaiting heartbeat')}</small></span><span class="local-boundary">Local data</span></a>`).join('') : placeholder('Enroll a node to connect your first local data boundary.')}</div></div>${data.nodes.length>8?'<p class="viz-footnote">Showing eight nodes. View all in Nodes.</p>':''}`);
}
export function nodeMatrix(data) {
 const capabilities = ['evaluate','train'];
 return panel('Node capability map','Reported kernels and current availability. Local policy can still reject a task.',data.nodes.length ? `<div class="table-wrap"><table class="capability-map"><thead><tr><th>Node</th><th>Available</th>${capabilities.map(k=>`<th>${k==='train'?'Train':'Evaluate'}</th>`).join('')}<th>Datasets</th></tr></thead><tbody>${data.nodes.map(n=>`<tr><th scope="row">${esc(n.name)}</th>${[n.online && n.enabled,...capabilities.map(k=>n.kernels.includes(k))].map(v=>`<td><span class="capability ${v?'present':''}">${v?'Yes':'No'}</span></td>`).join('')}<td>${n.datasets.length}</td></tr>`).join('')}</tbody></table></div>` : placeholder('Nodes report capabilities after their first heartbeat.'));
}
export function modelWeights(data, id) {
 const model = data.models.find(m=>m.id===id) || data.models[0];
 const controls = model ? select('Inspect model','data-viz="model"',data.models.map(m=>[m.id,m.name]),model.id) : '';
 if(!model) return panel('Model coefficients','Signed weights in the model’s input feature space.',placeholder('Register a model to inspect its coefficients.'));
 if(model.spec.kind==='onnx-binary-v1') return panel('Pinned ONNX classifier','Administrator-provisioned graph; single-record binary probabilities. No logistic coefficients to display.',`<p><strong>Artifact SHA-256</strong><code>${esc(model.spec.artifact_sha256)}</code></p><p>Input: ${esc(model.spec.input_name)} · Output: ${esc(model.spec.output_name)}</p><p>Features: ${esc(model.spec.features.join(', '))}</p>`,controls);
 const points = [...model.spec.features.map((f,i)=>({label:f,value:model.spec.weights[i]})),{label:'Intercept',value:model.spec.intercept}];
 const max = Math.max(1,...points.map(p=>Math.abs(p.value)));
 return panel('Model coefficients','Coefficient sign and magnitude, not feature importance. Input scaling affects these values.',`<div class="bar-list">${points.map(p=>`<div class="bar-row"><div class="bar-caption"><span>${esc(p.label)}</span><strong>${num(p.value)}</strong></div><svg viewBox="0 0 600 16" preserveAspectRatio="none" aria-hidden="true"><rect width="600" height="16" class="bar-track"/><rect x="${p.value<0?300+p.value/max*290:300}" y="3" width="${Math.abs(p.value)/max*290}" height="10" class="bar-fill"/><line x1="300" y1="0" x2="300" y2="16" class="zero-line"/></svg></div>`).join('')}</div><div class="axis-ends"><span>−${num(max)}</span><span>0</span><span>+${num(max)}</span></div>`,controls);
}
export function deploymentMap(data) {
 return panel('Serving paths','Model → deployment → authorized nodes. Authorization does not indicate inference-server health.',data.deployments.length ? `<div class="serving-paths">${data.deployments.slice(0,12).map(d=>`<div class="serving-path"><div><small>Model</small><strong>${esc(name(data.models,d.model_id))}</strong></div><span class="path-arrow" aria-hidden="true">→</span><div><small>${d.active?'Active deployment':'Revoked deployment'}</small><strong>${esc(d.name)}</strong></div><span class="path-arrow" aria-hidden="true">→</span><div><small>Authorized destinations</small>${d.node_ids.map(id=>`<span class="destination ${d.active?'':'revoked'}">${esc(name(data.nodes,id))}</span>`).join('')}</div></div>`).join('')}</div>${data.deployments.length>12?'<p class="viz-footnote">Showing twelve paths; all deployments are listed below.</p>':''}` : placeholder('Create a deployment to see the model’s node-local serving paths.'));
}
export function auditChart(events) {
 const counts = new Map();events.forEach(e=>counts.set(e.action,(counts.get(e.action)||0)+1));
 return panel('Activity by action',`Counts from the ${events.length} loaded events only; this is not a complete-history rate chart.`,events.length ? bars([...counts].sort((a,b)=>b[1]-a[1]).slice(0,8).map(([label,value])=>({label,value}))) : placeholder('Workspace events appear here as actions are recorded.'));
}
export function roundPoints(run, feature) {
 const grouped = new Map();
 for(const j of run.jobs) if(j.status==='succeeded' && j.result) { if(!grouped.has(j.round)) grouped.set(j.round,[]);grouped.get(j.round).push(j.result); }
 return [...grouped].sort((a,b)=>a[0]-b[0]).filter(([,items])=>items.length === run.node_ids.length).map(([round,items])=>{
  const total = items.reduce((sum,r)=>sum+r.n,0);
  return {round,value:items.reduce((sum,r)=>sum+r.n*(feature==='intercept'?r.intercept:r.weights[Number(feature)]),0)/total};
 });
}
export function trainingChart(run, models, feature = '0', selectedRound) {
 const model = models.find(m=>m.id===run.model_id);
 if(!model) return placeholder('The source model is unavailable. Inspect the job results below.');
 const points=roundPoints(run,feature);
 const options=model.spec.features.map((f,i)=>[String(i),f]).concat([['intercept','Intercept']]);
 const active=points.find(p=>p.round===Number(selectedRound)) || points.at(-1);
 const values=points.map(p=>p.value);let lo=Math.min(0,...values), hi=Math.max(0,...values);if(hi===lo)hi=lo+1;
 const x=r=>56+(r-1)/Math.max(1,run.rounds-1)*608, y=v=>180-(v-lo)/(hi-lo)*140;
 const ticks=[lo,(lo+hi)/2,hi];
 const svg=`<div class="chart-scroll"><svg class="round-chart" viewBox="0 0 700 225" role="img" aria-label="Record-weighted coefficient by completed training round"><title>Record-weighted coefficient by completed training round. Exact values follow below.</title>${ticks.map(v=>`<line x1="56" x2="664" y1="${y(v)}" y2="${y(v)}" class="chart-grid"/><text x="45" y="${y(v)+4}" text-anchor="end">${v.toFixed(2)}</text>`).join('')}<polyline points="${points.map(p=>`${x(p.round)},${y(p.value)}`).join(' ')}" class="chart-line"/>${points.map(p=>`<circle cx="${x(p.round)}" cy="${y(p.value)}" r="${p.round===active?.round?6:4}" class="chart-point"/><text x="${x(p.round)}" y="204" text-anchor="middle">${p.round}</text>`).join('')}<text x="360" y="224" text-anchor="middle">Training round</text></svg></div>`;
 return panel('Federated parameter trajectory','Record-weighted local coefficients after each completed round. This is not a loss or validation curve.',points.length ? svg+`<div class="round-picker" aria-label="Inspect completed round">${points.map(p=>`<button class="secondary" data-action="viz-round" data-round="${p.round}" aria-pressed="${p.round===active.round}">Round ${p.round}</button>`).join('')}</div><p class="round-readout" aria-live="polite">Round ${active.round} · ${esc(options.find(o=>o[0]===feature)?.[1])}: <strong>${num(active.value)}</strong></p><details><summary>Exact round values</summary><table class="ledger"><thead><tr><th>Round</th><th>Coefficient</th></tr></thead><tbody>${points.map(p=>`<tr><td>${p.round}</td><td>${num(p.value)}</td></tr>`).join('')}</tbody></table></details>` : placeholder('The trajectory appears after every selected node completes a round. Partial rounds are excluded.'),select('Parameter','data-viz="feature"',options,feature));
}
export function resultCharts(run,data,feature='0',round) {
 const rounds=run.jobs.filter(j=>j.status==='succeeded' && j.result).map(j=>j.round);
 const completedRounds = run.operation === 'train' ? roundPoints(run,feature).map(p=>p.round) : rounds;
 const selected=Number(round)||Math.max(1,...completedRounds);
 const jobs=run.jobs.filter(j=>j.round===selected);
 const complete=jobs.filter(j=>j.status==='succeeded' && j.result);
 const contributions=panel(`Node contributions · round ${selected}`,`${run.operation==='train'?'Training':'Test'} records from completed jobs in this round; repeated rounds are not summed.`,complete.length ? bars(complete.map(j=>({label:name(data.nodes,j.node),value:j.result.n,note:`${j.result.subjects} distinct local entities`}))) : placeholder('Waiting for node results.'));
 if(run.operation==='train')return trainingChart(run,data.models,feature,selected)+contributions;
 const s=run.summary;
 if(!s)return contributions;
 const cells=[['tn','True negative','Actual 0 · Predicted 0'],['fp','False positive','Actual 0 · Predicted 1'],['fn','False negative','Actual 1 · Predicted 0'],['tp','True positive','Actual 1 · Predicted 1']];
 return `<div class="viz-pair">${panel('Prediction outcomes','Pooled test counts at the registered model threshold.',`<div class="confusion-matrix">${cells.map(([k,label,axis])=>`<div class="confusion-cell ${k==='fp'||k==='fn'?'incorrect':''}"><small>${axis}</small><strong>${s[k]}</strong><span>${label}</span><small>${(s[k]/s.n*100).toFixed(1)}% of test records</small></div>`).join('')}</div>`)}${contributions}</div>`+panel('Node-level accuracy','Test accuracy by data node. Cohorts can differ in size and composition.',bars(complete.map(j=>({label:name(data.nodes,j.node),value:(j.result.tp+j.result.tn)/j.result.n,display:fmt((j.result.tp+j.result.tn)/j.result.n,'accuracy'),note:`${j.result.n} test records`})),1));
}
