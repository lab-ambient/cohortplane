const percent=value=>`${(value*100).toFixed(1)}%`;
const number=value=>value.toFixed(2);
const table=(label,head,rows)=>`<p class="table-hint">Scroll horizontally to inspect all results.</p><div class="comparison-scroll" tabindex="0" role="region" aria-label="${label}"><table><caption>${label}</caption><thead><tr>${head.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((x,i)=>`<${i?'td':'th'}>${x}</${i?'td':'th'}>`).join('')}</tr>`).join('')}</tbody></table></div>`;
try{
 const response=await fetch('assets/experiments.json');if(!response.ok)throw new Error('report unavailable');
 const data=await response.json();
 document.querySelector('#experiment-status').textContent='Recorded results · All measurements are local, not live traffic.';
 document.querySelector('#kernel-results').innerHTML=data.kernel.map(row=>{
  const max=Math.max(row.scalar.median_ms,row.numpy.median_ms);
  return `<article class="timing-comparison"><h3>${row.rows.toLocaleString()} records × ${row.features} features <small>${row.median_speedup.toFixed(2)}× faster</small></h3>${['scalar','numpy'].map(backend=>`<div class="timing-line"><span>${backend==='scalar'?'Scalar':'NumPy'}</span><svg viewBox="0 0 400 22" preserveAspectRatio="none" aria-hidden="true"><rect width="${400*row[backend].median_ms/max}" height="22" class="${backend}"></rect></svg><strong>${number(row[backend].median_ms)} ms</strong></div>`).join('')}</article>`;
 }).join('');
 function selectDomain(){
  const row=data.domains[document.querySelector('#domain-choice').value];
  const labels={cohortplane_fedavg:'Cohortplane · our FedAvg implementation',flower_fedavg:'Flower 1.45.0 · official FedAvg',flower_fedadam:'Flower 1.45.0 · official FedAdam',centralized_gradient_descent:'Centralized gradient descent · reference'};
  const paired=data.method_comparison.datasets[document.querySelector('#domain-choice').value];
  document.querySelector('#domain-results').innerHTML=`<h3>${row.label}</h3><p>Source: UCI creators · ${row.rows.toLocaleString()} records · ${row.features} features. Experiment author: Lab Ambient · ${row.cases} paired cases per method.</p>`+table('Matched held-out results; higher accuracy and lower losses are better',['Implementation / method','Mean accuracy','Observed range','Mean log loss','Mean Brier score'],paired.map(p=>[labels[p.method],percent(p.accuracy),`${percent(p.min_accuracy)}–${percent(p.max_accuracy)}`,p.log_loss.toFixed(4),p.brier.toFixed(4)]));
 }
 document.querySelector('#domain-choice').addEventListener('change',selectDomain);selectDomain();
 const policy=data.policy_comparison;
 const decision=value=>value?'Allow':'Block';
 document.querySelector('#policy-results').innerHTML=`<p>${policy.cases} fixture cases per implementation · MLflow ${policy.mlflow_version} · same metadata and thresholds</p>`+table('Decision-rule comparison; each scenario repeated three times',['Scenario','Expected','Cohortplane','Explicit policy','MLflow + custom adapter'],policy.events.map(row=>[row.event.replaceAll('_',' '),decision(row.expected_allow),decision(row.cohortplane_allow),decision(row.explicit_reference_allow),decision(row.mlflow_with_adapter_allow)]));
 document.querySelector('#http-results').innerHTML=`<p>${data.http_requests.toLocaleString()} measured requests · ${data.http_errors} HTTP errors. Throughput varies by load; read separation is not a universal throughput win.</p>`+table('Median throughput and median per-run read p95',['Clients','Before requests/s','After requests/s','Before read p95','After read p95'],data.http.map(r=>[r.clients,r.before.requests_per_second.toFixed(0),r.after.requests_per_second.toFixed(0),`${number(r.before.read_p95_ms)} ms`,`${number(r.after.read_p95_ms)} ms`]));
 document.querySelector('#isolation-results').innerHTML=`<h3>Readers no longer wait behind a reserved writer</h3><p>With a deliberately held 250 ms write transaction, median authenticated read latency changed from <strong>${number(data.writer_isolation.before)} ms</strong> to <strong>${number(data.writer_isolation.after)} ms</strong>. Eighteen trials per version. This is a controlled contention test, not a typical production latency.</p>`;
 document.querySelector('#scale-results').innerHTML=table('Training → evidence → deployment → revocation; three trials per size',['Simulated nodes','Completed jobs / run pair','Median workflow time'],data.scale.map(r=>[r.nodes,r.jobs_per_case,`${number(r.median_ms)} ms`]));
 document.querySelector('#regression-results').innerHTML=`<p>${data.governed_cases} cross-domain and scale workflows passed inference-then-revocation checks. ${data.algorithm_cases} matched Flower aggregation cases retained numerical agreement. ${data.recovery_trials}/${data.recovery_trials} between-round controller crash trials recovered the expected model.</p>`;
}catch{
 document.querySelector('#experiment-status').textContent='Recorded results could not load. Reload this page or open the complete reports linked below.';
}
