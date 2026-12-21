const el=id=>document.getElementById(id);
const pay=new URLSearchParams(location.search).get('view')==='settlement';
el('filings').hidden=pay; el('settlement').hidden=!pay;
el(pay?'payTab':'filingTab').setAttribute('aria-current','page');
el('source').href='https://github.com/narendranathe/'+(pay?'fraud-detection-ml-platform/tree/main/projects/settlement-control':'portfolio-risk-analytics/tree/main/projects/filing-lens');
el('coverage').textContent=pay?'Batch B-071 · Synthetic events · Read-only':'SEC Companyfacts · 117 facts · Through Nov 30, 2026';
const dollar=(v,c='USD',decimals=0)=>v.toLocaleString('en-US',{style:'currency',currency:c,minimumFractionDigits:decimals,maximumFractionDigits:decimals});
const short=n=>Math.abs(n)>=1e9?'$'+(n/1e9).toFixed(3)+'B':dollar(n,'USD',2);
const split='https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-First-Quarter-Fiscal-2025/';
let serial=0;
async function run(id,path,fn) {
  const ticket=++serial;
  el('api').href=path; el(id).setAttribute('aria-busy','true');
  try {
    const res=await fetch(path);
    if(!res.ok) throw Error();
    const result=await res.json();
    if(ticket===serial) el(id).innerHTML=fn(result);
  } catch {
    if(ticket===serial) el(id).innerHTML='<p class="result">The evidence is unavailable. Please try again.</p>';
  } finally { if(ticket===serial) el(id).removeAttribute('aria-busy'); }
}
function answer(r) {
  if(r.status==='hold') return `<div class="result"><p class="status warning">Held for review</p><h2>No supported answer</h2>${r.reason}</div>`;
  const isSplit=r.ticker==='NVDA' && r.year==='2024' && r.metric==='eps';
  const extra=isSplit?(r.filed<'2025-02-26'?'This is the original share basis. Move the cutoff forward to see how the same period is presented later.':`This comparison uses the new share count after the <a href="${split}">10-for-1 stock split ↗</a>. The fiscal period is unchanged.`):r.formula||'As reported in the latest eligible annual filing.';
  return `<div class="split"><div class="highlight"><div class="small">${r.ticker} · FY ${r.year} · ${r.unit==='USD'?'USD':'USD per share'}</div>
    <strong class="big">${short(r.value)}</strong><strong>${r.label}</strong><p>${extra}</p></div>
    <div><div class="row"><h2>Source evidence</h2><span class="status">Verified inputs</span></div>
    <div class="sub">Period ended ${r.periodEnd} &nbsp; / &nbsp; Filed ${r.filed}</div>
    ${r.evidence.map(e=>`<div class="fact"><strong>${dollar(e.val,'USD',e.unit==='USD'?0:2)}</strong><br><span>us-gaap / ${e.tag}</span></div>`).join('')}
    <a href="${r.evidence[0].url}">Open SEC filing ↗</a> <span class="sub"> &nbsp; ${r.evidence[0].accn}</span></div></div>
    <div class="trace">${r.trace.map(t=>t.tool.replaceAll('_',' ')).join(' &nbsp; → &nbsp; ')} &nbsp; · &nbsp; Linear SVM</div>`;
}
const presets={before:['NVDA','2024','2024-02-20','Diluted EPS'],first:['NVDA','2024','2024-02-21','Diluted EPS'],later:['NVDA','2024','2025-02-26','Diluted EPS'],apple:['AAPL','2025','2025-11-01','Free cash flow']};
function search(preset) {
  for(const b of document.querySelectorAll('[data-preset]')) b.setAttribute('aria-pressed',String(b.dataset.preset===preset));
  if(preset) [...el('form').elements].slice(0,4).forEach((input,i)=>input.value=presets[preset][i]);
  run('answer','/api/filings?'+new URLSearchParams(new FormData(el('form'))),answer);
}
for (const b of document.querySelectorAll('[data-preset]')) b.onclick=()=>search(b.dataset.preset);
el('form').onsubmit=e=>{e.preventDefault();search()};
function audit(r) {
  const {events,result:a,scenario}=r;
  const labels={offset:'Review the payout mapping. Harbor is $140 short and Birch received the same amount in excess. Count the discrepancy once.',retry:'One identical retry was ignored. Both merchants received the expected amount.',clear:'Both merchants match. This batch passes the allocation check.',currency:'Hold the close. The EUR payout cannot settle a USD obligation. Ask operations to confirm the currency.'};
  el('events').innerHTML=`<table><thead><tr><th>Event</th><th>Merchant</th><th>Type</th><th>Amount</th></tr></thead><tbody>${events.map(e=>`<tr><td>${e.id}</td><td>${e.merchant}</td><td>${e.kind}</td><td>${dollar(e.cents/100,e.currency)}</td></tr>`).join('')}</tbody></table>`;
  if(a.status==='quarantine') return `<div class="result"><p class="status warning">Quarantined · Batch B-071</p><h2>Two amounts for payout P-01</h2><p>Harbor’s payout appears as $960 and $820 under the same ID. No version was selected. Request the original processor record before closing.</p></div>`;
  const summary=Object.entries(a.groups).map(([k,g])=>`<div class="summary">${[['Net due',g.expected],['Paid',g.paid],['Shortfall',g.short],['Excess',g.excess]].map(([key,v])=>`<div><span class="small">${key}</span><strong>${dollar(v/100,k.slice(-3))}</strong></div>`).join('')}</div>`).join('');
  return summary+`<div class="result"><div class="row"><h2>Merchant reconciliation</h2><span class="status ${a.status==='review'?'warning':''}">${a.status==='review'?'Review required':'Matched'}</span></div>
  <table><thead><tr><th>Merchant</th><th>Net due</th><th>Paid</th><th>Difference</th></tr></thead><tbody>${a.rows.map(row=>`<tr><td>${row.merchant} · ${row.currency}</td><td>${dollar(row.expected/100,row.currency)}</td><td>${dollar(row.paid/100,row.currency)}</td><td class="${row.short?'warning':''}">${row.excess?'+':''}${dollar((row.paid-row.expected)/100,row.currency)}</td></tr>`).join('')}</tbody></table>
  <p class="note">${labels[scenario]}</p></div>`;
}
function check(scenario) {
  el('ledger').open=false; el('events').replaceChildren();
  for(const b of document.querySelectorAll('[data-case]')) b.setAttribute('aria-pressed',String(scenario===b.dataset.case));
  run('audit','/api/settlement?case='+scenario,audit);
}
for (const b of document.querySelectorAll('[data-case]')) b.onclick=()=>check(b.dataset.case);
if(pay) check('offset'); else search('first');
