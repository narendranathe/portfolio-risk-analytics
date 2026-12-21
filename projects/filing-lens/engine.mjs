// Inputs select only an issuer, year, day and intent. No generated SQL or web access.
export function route(query, model) {
  if (typeof query !== 'string' || query.length > 100 || !/^[a-z ?-]+$/i.test(query)) return null;
  const tokens = query.toLowerCase().match(/[a-z]+/g) || [];
  const allowed = new Set([...model.terms, ...'what was the is how much did show me annual reported please give for from their of were company made report get find year tell generated generate in on amount its available earned last fiscal total figure'.split(' ')]);
  if (tokens.some(t => !allowed.has(t)) || tokens.some(t => ['and','or','vs','last'].includes(t)) && !/property (plant )?and equipment/i.test(query)) return null;
  const terms = tokens.concat(tokens.slice(1).map((t,i) => tokens[i]+' '+t));
  const x = model.terms.map((term,i) => terms.filter(t => t===term).length*model.idf[i]);
  const norm = Math.hypot(...x);
  if (!norm) return null;
  const scores = model.weights.map((row,i)=>({
    metric:model.labels[i], score:row.reduce((s,w,j)=>s+w*x[j]/norm,model.bias[i])
  })).sort((a,b)=>b.score-a.score);
  const gap = scores[0].score-scores[1].score;
  return (gap >= .55 && scores[0].score >= .12) ?
    {metric:scores[0].metric, margin:Math.round(gap*1000)/1000} : null;
}

function citation(row, data) {
  const cik = data.issuers[row.ticker], doc = row.accn.replaceAll('-','');
  return {...row, tag:data.tags[row.metric],
    url:'https://www.sec.gov/Archives/edgar/data/'+cik+'/'+doc+'/'+row.accn+'-index.html'};
}
export function research({ticker,year,asOf,query}, data, model, ontology) {
  const trace=[];
  const hold=reason=>({status:'hold', reason, trace, evidence:[]});
  if (!Object.hasOwn(data.issuers,ticker) || !/^202[3-6]$/.test(String(year)) ||
      !/^\d{4}-\d{2}-\d{2}$/.test(asOf) || !Number.isFinite(Date.parse(asOf)) ||
      new Date(asOf).toISOString().slice(0,10)!==asOf || asOf>data.asOf)
    return hold('Choose an issuer, a fiscal end year from 2023 to 2026 and a valid date through '+data.asOf+'.');
  const intent=route(query,model);
  if (!intent) return hold('Ask for one supported metric. Try diluted EPS, free cash flow or net income.');
  const metric=intent.metric, spec=ontology.metrics[metric], needed=spec.requires||[metric];
  trace.push({tool:'resolve_metric', metric, label:spec.label, margin:intent.margin});
  const eligible = data.facts.filter(r=>r.ticker===ticker && r.end.slice(0,4)===String(year)
    && r.filed<=asOf && needed.includes(r.metric));
  trace.push({tool:'filter_by_filing_date', ticker, year, asOf, matches:eligible.length});
  if(!eligible.length) return hold('No matching annual fact by this date. Check the cutoff or choose another metric.');
  const latest=eligible.reduce((d,r)=>d>r.filed?d:r.filed,'');
  const source=eligible.filter(r=>r.filed===latest);
  if(new Set(source.map(r=>r.accn)).size!==1) return hold('Multiple filings on one date need review.');
  const rows=[];
  for (const key of needed) {
    const possible=source.filter(r=>r.metric===key);
    if (possible.length!==1) return hold('Missing or conflicting input in the latest filing. No older value was substituted.');
    const r=possible[0];
    if(r.unit!==spec.unit || data.tags[key]!==ontology.metrics[key].tag || !Number.isFinite(r.val)
       || (r.unit==='USD' && !Number.isSafeInteger(r.val))) return hold('Unit, tag or precision mismatch.');
    rows.push(r);
  }
  if(spec.requires && (spec.operator!=='subtract' || spec.join.some(k=>rows[0][k]!==rows[1][k])))
    return hold('Both inputs must share a filing, period, issuer and unit.');
  const value=spec.requires ? rows[0].val-rows[1].val : rows[0].val;
  if (spec.unit==='USD' && !Number.isSafeInteger(value)) return hold('Calculation exceeds integer precision.');
  trace.push({tool:spec.requires?'subtract_same_filing':'read_xbrl', inputs:needed, value});
  const evidence=rows.map(r=>citation(r,data));
  trace.push({tool:'cite', accession:rows[0].accn});
  return {status:'answer',ticker,year,asOf,metric,label:spec.label,value,unit:spec.unit,
    formula:spec.requires?'Operating cash flow − purchases of property and equipment':null,
    periodEnd:rows[0].end, filed:latest, evidence, trace};
}
