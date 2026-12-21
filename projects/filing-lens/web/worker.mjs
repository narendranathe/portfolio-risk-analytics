export default {
  async fetch(request) {
    const {pathname,searchParams:p}=new URL(request.url);
    const respond=(data,status=200,type='application/json')=>new Response(request.method==='HEAD'?null:
      type==='application/json'?JSON.stringify(data):data,{status,headers:{
      'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store','Referrer-Policy':'no-referrer',
      'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'self'"
    }});
    if(!['GET','HEAD'].includes(request.method))return respond({error:'read only'},405);
    if(request.url.length>550)return respond({error:'too long'},414);
    if(Object.hasOwn(assets,pathname))return respond(assets[pathname][0],200,assets[pathname][1]);
    if(pathname==='/api/health')return respond({version:'1.0',facts:facts.facts.length,through:facts.asOf,cases:Object.keys(cases).length});
    if(pathname==='/api/ontology')return respond(ontology);
    if(pathname==='/api/filings') {
      const input=Object.fromEntries(p);
      if([...p.keys()].some(k=>!['ticker','year','asOf','query'].includes(k)||p.getAll(k).length!==1))return respond({error:'invalid parameters'},400);
      return respond(research(input,facts,model,ontology));
    }
    if(pathname==='/api/settlement') {
      const scenario=p.get('case');
      if(p.size!==1 || !Object.hasOwn(cases,scenario))return respond({error:'unknown scenario'},400);
      const events=cases[scenario].events;
      return respond({scenario,events,result:reconcile(events)});
    }
    return respond({error:'unknown route'},404);
  }
};
