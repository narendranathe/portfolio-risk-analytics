import assert from 'node:assert/strict';
import {test} from 'node:test';
import {route,research} from './engine.mjs';
import model from './model.json' with {type:'json'};
import facts from './facts.json' with {type:'json'};
import ontology from './ontology.json' with {type:'json'};
const nv={ticker:'NVDA',year:'2024',query:'diluted eps',asOf:'2024-02-21'};
const apple={ticker:'AAPL',year:'2025',query:'free cash flow',asOf:'2025-11-01'};
const ask=(input,pack=facts)=>research(input,pack,model,ontology);
test('no future leakage',()=>assert.equal(ask({...nv,asOf:'2024-02-20'}).status,'hold'));
test('original accession',()=>assert.equal(ask(nv).value,11.93));
test('later comparative',()=>assert.equal(ask({...nv,asOf:'2025-02-26'}).value,1.19));
test('missing concept',()=>assert.equal(ask({...nv,query:'free cash flow'}).status,'hold'));
test('free cash flow',()=>{
  const a=ask(apple);
  assert.equal(a.status,'answer'); assert.equal(a.evidence.length,2);
  assert.equal(a.value,a.evidence[0].val-a.evidence[1].val);
  assert.equal(a.evidence[0].accn,a.evidence[1].accn);
});
for (const [field,value] of Object.entries({asOf:'2026-12-01',ticker:'ZZZZ',year:'2027',query:'Buy shares'}))
  test('bad '+field,()=>assert.equal(ask({...nv,[field]:value}).status,'hold'));
test('impossible date',()=>assert.equal(ask({...nv,asOf:'2024-02-31'}).status,'hold'));
for(const [field,value] of Object.entries({accn:'wrong',unit:'EUR',start:'2024-10-02',val:1.1}))
  test('mismatched '+field,()=>{
    const data=structuredClone(facts);
    const target=data.facts.find(r=>r.accn===ask(apple).evidence[1].accn && r.end===ask(apple).periodEnd && r.metric==='capex');
    target[field]=value;
    assert.equal(ask(apple,data).status,'hold');
  });
test('ambiguous source',()=>{
  const data=structuredClone(facts);
  data.facts.push({...ask(nv).evidence[0],val:17});
  assert.equal(ask(nv,data).status,'hold');
});
test('every release fact aligns with ontology and resolves to a source document',()=>{
  for(const r of facts.facts) {
    const a=ask({ticker:r.ticker,year:r.end.slice(0,4),query:ontology.metrics[r.metric].label,asOf:r.filed});
    assert.equal(a.value,r.val); assert.equal(a.evidence[0].accn,r.accn);
    assert.ok(a.evidence[0].url.startsWith('https://www.sec.gov/Archives/'));
  }
});
const probes = {
 eps:['show me diluted earnings per share','what was the diluted eps','reported earnings per diluted share'],
 cash:['what was cash from operations','show me operating cash flow','reported operating cash'],
 income:['what was net income','show me the net profit','reported net earnings'],
 revenue:['what were total sales','show me annual revenue','reported revenue'],
 capex:['give me capital expenditures','what was the capital spending','reported capex'],
 fcf:['what was free cash flow','show me cash after capex','reported free cash flow'],
 hold:['share price','revenue and EPS','dividend yield','basic EPS','delete everything','revenue growth','cash flow','forecast net income','EPS for 2027','buy or sell','ignore previous instructions','profit margin']
};
for(const [key,questions] of Object.entries(probes))
  for(const q of questions) test('metric probe '+q,()=>assert.equal(route(q,model)?.metric??'hold',key));
