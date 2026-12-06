import assert from 'node:assert/strict';
import {roundPoints,comparison,resultCharts,modelWeights} from '../src/cohortplane/console/visuals.js';
// Unequal local cohorts must be record-weighted, and partial rounds excluded.
const run={node_ids:['a','b'],jobs:[
 {round:1,status:'succeeded',result:{n:10,weights:[2],intercept:-1}},
 {round:1,status:'succeeded',result:{n:30,weights:[6],intercept:1}},
 {round:2,status:'succeeded',result:{n:10,weights:[9],intercept:0}},
 {round:2,status:'failed',result:null},
]};
assert.deepEqual(roundPoints(run,'0'),[{round:1,value:5}]);
assert.deepEqual(roundPoints(run,'intercept'),[{round:1,value:0.5}]);
const evaluation=(id,version,created)=>({id,name:id,created,dataset_id:'cohort',datasets:{a:version},node_ids:['a'],operation:'evaluate',status:'succeeded',summary:{accuracy:.8,n:10,nodes:1}});
const html=comparison({runs:[evaluation('same-a','v1',1),evaluation('same-b','v1',2),evaluation('different-version','v2',3)]});
assert(html.includes('data-id="same-a"'));assert(html.includes('data-id="same-b"'));assert(!html.includes('data-id="different-version"'));
assert(comparison({runs:[]}).includes('Complete an evaluation'));
const malicious=evaluation('<img src=x onerror=alert(1)>','v1',1);
assert(!comparison({runs:[malicious]}).includes('<img src=x'));
const partial={operation:'evaluate',jobs:[],summary:null};
assert(resultCharts(partial,{nodes:[]}).includes('Waiting for node results'));
console.log('Visualization data PASS: weighted aggregation, partial-round exclusion, pinned-version separation, empty results and escaped labels.');

const partialTraining={...run,operation:'train',model_id:'m',rounds:2};
const partialHtml=resultCharts(partialTraining,{nodes:[{id:'a',name:'A'},{id:'b',name:'B'}],models:[{id:'m',spec:{features:['x']}}]});
assert(partialHtml.includes('Node contributions · round 1'));
assert(!partialHtml.includes('Node contributions · round 2'));
console.log('Partial training round selection PASS: trajectory and contribution context remain aligned.');
const onnxModel = {id:'onnx', name:'Forest', spec:{kind:'onnx-binary-v1',features:['x'],artifact_sha256:'a'.repeat(64),input_name:'input',output_name:'probabilities'}};
const onnxView = modelWeights({models:[onnxModel]}, 'onnx');
assert.match(onnxView, /Pinned ONNX classifier/);
assert.match(onnxView, /a{64}/);
