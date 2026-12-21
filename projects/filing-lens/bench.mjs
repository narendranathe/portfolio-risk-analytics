// All calls execute in-process with Request and Response objects. No external network load.
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads';
import {once} from 'node:events';
import {availableParallelism} from 'node:os';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';

const count = 24000;
const examples=[
 ['/api/filings?ticker=NVDA&year=2024&asOf=2024-02-21&query=diluted+eps',11.93],
 ['/api/filings?ticker=NVDA&year=2024&asOf=2024-02-20&query=eps','hold'],
 ['/api/settlement?case=offset','review'],
 ['/api/settlement?case=conflict','quarantine'],
 ['/api/filings?ticker=AAPL&year=2025&asOf=2025-11-01&query=fcf',98767000000],
 ['/api/settlement?case=retry','clear'],
];
if(!isMainThread) {
  const {default:app}=await import(workerData.path);
  async function cycle(n) {
    for(let i=0;i<n;i++) {
      const [path,value]=examples[i%examples.length];
      const r=await app.fetch(new Request('https://bench.invalid'+path));
      assert.equal(r.status,200);
      const data=await r.json();
      assert.equal(data.value??data.result?.status??data.status,value);
    }
  }
  await cycle(600);
  parentPort.postMessage('ready');
  await once(parentPort,'message');
  await cycle(workerData.n);
  parentPort.postMessage('pass');
} else {
  const path=pathToFileURL(resolve(process.argv[2])).href;
  const results=[];
  for(const workers of [1,2,4]) {
    const rates=[];
    for(let repetition=0;repetition<3;repetition++) {
      const pool=Array.from({length:workers},()=>new Worker(new URL(import.meta.url),
        {workerData:{path,n:count/workers}}));
      for(const [ready] of await Promise.all(pool.map(w=>once(w,'message')))) assert.equal(ready,'ready');
      const finished=Promise.all(pool.map(w=>once(w,'message')));
      const start=performance.now();
      for(const worker of pool) worker.postMessage('start');
      for(const [result] of await finished) assert.equal(result,'pass');
      rates.push(Math.round(1000*count/(performance.now()-start)));
      await Promise.all(pool.map(w=>w.terminate()));
    }
    results.push({workers,rates,median_per_second:[...rates].sort((a,b)=>a-b)[1]});
  }
  console.log(JSON.stringify({runtime:process.version,available_parallelism:availableParallelism(),
    calls_per_trial:count,warmup_per_worker:600,network:false,results},null,2));
}
