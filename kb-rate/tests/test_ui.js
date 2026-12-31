// Lightweight DOM harness: verifies generated markup and status, not layout.
const vm = require('node:vm'), fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const script = fs.readFileSync(path.join(__dirname,'../../interest/script.js'),'utf8');
const elements = Object.fromEntries(['top-summary','main-content','rate-status'].map(k=>[k,{innerHTML:'',textContent:''}]));
const context = vm.createContext({
  document:{getElementById:k=>elements[k]||null,addEventListener(){}},
  window:{addEventListener(){}},navigator:{onLine:true},console,
  fetch:async()=>({ok:true,json:async()=>({state:'manual_initial',rate_revision:'manual-initial'})}),
  setTimeout,Intl,Date,
});
vm.runInContext(script,context);
vm.runInContext('renderSummary(); renderContent();',context);
assert.equal((elements['main-content'].innerHTML.match(/<article class="rate-card/g)||[]).length,21);
assert.equal((elements['top-summary'].innerHTML.match(/class="summary-item/g)||[]).length,9);
assert.match(elements['main-content'].innerHTML,/4\.96<small>%<\/small>/);
assert.match(elements['main-content'].innerHTML,/3\.89 \+ 2\.17 − 1\.10/);
assert.match(elements['main-content'].innerHTML,/3\.89 \+ 2\.17 − 0\.90/);
(async()=>{
  await vm.runInContext('renderRateStatus()',context);
  assert.match(elements['rate-status'].textContent,/수동 보존/);
  console.log('PASS: 21 rate cards, 9 summary items, existing formula, initial manual status');
})().catch(e=>{console.error(e);process.exitCode=1;});
