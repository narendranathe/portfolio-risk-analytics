"""Bounded smoke test against the owner's read-only service, no third-party endpoints."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, sleep
from urllib.request import urlopen
from math import ceil
ORIGIN='https://financial-data-lab.narendranath9.chatgpt.site'
paths=['/api/filings?ticker=NVDA&year=2024&asOf=2024-02-21&query=eps',
       '/api/settlement?case=offset','/api/filings?ticker=AAPL&year=2025&asOf=2025-11-01&query=fcf']
def get(i):
    start=perf_counter()
    with urlopen(ORIGIN+paths[i%3],timeout=12) as r:
        b=r.read(64000)
        result=json.loads(b)
        if i%3==1: assert result['result']['groups']['B-071/USD']['short']==14000
        else: assert result['value']==(11.93 if i%3==0 else 98767000000)
    return (perf_counter()-start)*1000,len(b)

report=[]
for workers in [1,3,6]:
    start=perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows=list(pool.map(get,range(24)))
    elapsed=perf_counter()-start
    times=sorted(r[0] for r in rows)
    report.append(dict(concurrency=workers,validated=len(times),bytes=sum(n for t,n in rows),
                  wall_s=round(elapsed,3),rps=round(len(times)/elapsed,2),
                  median_ms=round((times[11]+times[12])/2,2),p95_ms=round(times[ceil(.95*len(times))-1],2)))
    sleep(1)
print(json.dumps(report))
Path('tour/probe.json').write_text(json.dumps(report,indent=2)+'\n')
