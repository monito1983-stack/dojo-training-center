const HTML = __DOJO_HTML__;
const SNAPSHOT = "__DOJO_INDEX__";
let indexPromise;
const rate = new Map();

function respond(body, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store", "x-content-type-options": "nosniff" } });
}

function getIndex() {
  if (!indexPromise) {
    const bytes = Uint8Array.from(atob(SNAPSHOT), x => x.charCodeAt(0));
    indexPromise = new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).json()
      .catch(error => { indexPromise = undefined; throw error; });
  }
  return indexPromise;
}

function requestAllowed(ip) {
  const minute = Math.floor(Date.now() / 60000);
  if (rate.size >= 4096) {
    for (const [k,v] of rate) if (v.minute !== minute) rate.delete(k);
    if (rate.size >= 4096 && !rate.has(ip)) return false;
  }
  const bucket = rate.get(ip);
  if (!bucket || bucket.minute !== minute) {
    rate.set(ip,{minute,used:1});
    return true;
  }
  return ++bucket.used <= 12;
}

function report(index,key,name) {
  const grouped = new Map();
  for (const r of Object.hasOwn(index.people, key) ? index.people[key] : []) {
    const all = grouped.get(r[0]) || [];
    all.push(r);
    grouped.set(r[0],all);
  }
  const confirmed_verify = [], ambiguous_matches = [];
  for (const [id,entries] of grouped) {
    const [year,date,title,urls] = index.matches[id];
    if (new Set(entries.map(r=>r[2] + ":" + r[3])).size !== 1) {
      ambiguous_matches.push(id);
      continue;
    }
    const [entry]=entries.sort((a,b)=>b[5].length-a[5].length);
    const [,doc,number,division,status,rows]=entry;
    confirmed_verify.push({
      year,date,title,match_id:id,verify_url:urls[doc],
      ranking_url:"https://mare2.fitds.it/front/match/ranking/"+id,
      stage_results:[{competitor_number:number,division,status,stages:rows.map(r=>({
        stage:r[0],pdf_page:r[1],metrics:{hit_factor:r[2],time_seconds:r[3],points:r[4],
          alpha:r[5],charlie:r[6],delta:r[7],penalties:{miss:r[8],no_shoot:r[9],procedural:r[10],deduction:r[11],overtime:r[12]}},
        verify_benchmark:{percent:r[13]},
        ...(r[14]?{official:{bestHf:r[14][0],maxPoints:r[14][1],officialPoints:r[14][2],source:r[14][3]}}:{})
      }))}]
    });
  }
  return {athlete_query:name,confirmed_verify,coverage:index.coverage,ambiguous_matches};
}

export default {async fetch(request) {
  const url = new URL(request.url);
  if (url.pathname === "/" && request.method === "GET") return new Response(HTML,{
    headers:{"content-type":"text/html; charset=utf-8","cache-control":"no-cache","x-content-type-options":"nosniff"}
  });
  if (url.pathname === "/api/coverage" && request.method === "GET") return respond({coverage:(await getIndex()).coverage});
  if (url.pathname !== "/api/search") return respond({error:"Percorso non disponibile."},404);
  if (request.method !== "POST") return respond({error:"Metodo non disponibile."},405);
  const origin=request.headers.get("origin");
  if (origin && origin !== url.origin) return respond({error:"Origine non autorizzata."},403);
  if (!requestAllowed(request.headers.get("cf-connecting-ip") || "unknown")) {
    return respond({error:"Troppe richieste. Riprova tra un minuto."},429);
  }
  try {
    const reader=request.body?.getReader();
    if (!reader) return respond({error:"Richiesta mancante."},400);
    const chunks=[];let size=0;
    for(;;) {
      const {done,value}=await reader.read();
      if(done)break;
      size+=value.byteLength;
      if(size>256){await reader.cancel();return respond({error:"Richiesta troppo lunga."},413);}
      chunks.push(value);
    }
    const {name}=await new Response(new Blob(chunks)).json();
    if(typeof name!=="string"||name.length>100||!/^[\p{L}\p{M} .’'-]+$/u.test(name.trim())){
      return respond({error:"Inserisci un nome e cognome validi."},400);
    }
    const tokens=name.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
    if(tokens.length<2)return respond({error:"Inserisci nome e cognome."},400);
    const index=await getIndex();
    return respond(report(index,tokens.sort().join(" "),name.trim().replace(/\s+/g," ")));
  } catch(e) {
    return respond({error:"Ricerca temporaneamente non disponibile. Riprova."},e instanceof SyntaxError?400:503);
  }
}};
