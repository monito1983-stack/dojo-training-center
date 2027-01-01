'use strict';
const isNum = Number.isFinite;
const stageId = id => String(id ?? '').trim().toUpperCase().replace(/^0+(?=\d)/,'');
const validDate = (date,year) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || Number(date.slice(0,4)) !== Number(year)) return null;
  const time = Date.parse(date);
  return isNum(time) && new Date(time).toISOString().slice(0,10) === date ? date : null;
};
const mean = xs => xs.length ? xs.reduce((sum,n)=>sum+n,0)/xs.length : null;
const coverage = (n,total) => total ? 100*n/total : null;

function readStage(row,division) {
  const metrics = row.metrics ?? {};
  const hf = metrics.hit_factor, best = row.official?.bestHf, weight = row.official?.maxPoints;
  const observed = row.verify_benchmark?.percent;
  let issue = null;
  if (!/^[1-9]\d*[A-Z]?$/.test(stageId(row.stage))) issue = 'identificativo stage assente o errato';
  else if (division === 'ND') issue = isNum(hf) ? 'divisione non indicata' : 'divisione e HF individuale assenti';
  else if (!isNum(hf) || hf < 0) issue = 'HF individuale assente o non valido';
  else if (!row.official) issue = 'riferimento Stage assente per la divisione';
  else if (!isNum(best) || best <= 0) issue = 'miglior HF assente o non valido';
  else if (hf > best) issue = 'HF individuale superiore al riferimento';
  else if (!isNum(weight) || weight <= 0) issue = 'punti massimi assenti o non validi';
  const fallback = isNum(observed) && observed >= 0 && observed <= 100 ? observed : null;
  const category = Number.isInteger(weight) && weight > 0 && weight <= 160 && !(weight%5)
    ? (weight<=60 ? 'Short' : weight<=120 ? 'Medium' : 'Long') : null;
  return {...row,metrics,stage:stageId(row.stage),issue,category,observed:fallback,
    ratio:issue ? fallback : 100*(hf/best), source:issue ? 'observed' : 'official'};
}

function normalize(report) {
  if (!Array.isArray(report?.confirmed_verify)) throw new TypeError('Report FITDS non valido');
  return report.confirmed_verify.flatMap(match=>{
    if (match.stage_results?.length !== 1) return [];
    const entry = match.stage_results[0], division = entry.division || 'ND';
    const stages = (entry.stages ?? []).map(row=>readStage(row,division));
    const ids = new Set(stages.map(s=>s.stage));
    const expected = new Set([...ids,...(match.reference_stages ?? []).map(stageId)]);
    const reasons = new Set(stages.map(s=>s.issue).filter(Boolean));
    if (!stages.length) reasons.add('nessuno stage leggibile nel Verify');
    else if (entry.status !== 'complete' || ids.size < expected.size) reasons.add('estrazione degli stage incompleta');
    if (ids.size !== stages.length) reasons.add('stage duplicati');
    const valid = stages.filter(s=>!s.issue);
    const total = valid.reduce((sum,s)=>sum+s.official.maxPoints,0);
    const score = !reasons.size && total>0
      ? valid.reduce((sum,s)=>sum+s.ratio*s.official.maxPoints,0)/total : null;
    const matchDate = validDate(match.match_date,match.year);
    return [{...match,entry,division,stages,score,matchDate,
      date:matchDate ?? validDate(match.date,match.year),
      stageCount:expected.size, validCount:new Set(valid.map(s=>s.stage)).size,
      reasons:[...reasons],unweighted:mean(stages.map(s=>s.observed).filter(isNum))}];
  }).sort((a,b)=>(a.date || a.year+'-99').localeCompare(b.date || b.year+'-99') || a.match_id-b.match_id);
}

function stats(matches) {
  const valid = matches.filter(m=>isNum(m.score));
  const scores = valid.map(m=>m.score), average = mean(scores);
  const dated = valid.filter(m=>m.matchDate).sort((a,b)=>a.matchDate.localeCompare(b.matchDate));
  const first = dated[0]?.matchDate, last = dated.at(-1)?.matchDate;
  const onDate = date=>mean(dated.filter(m=>m.matchDate===date).map(m=>m.score));
  return {average,first,last,dated,count:valid.length,total:matches.length,
    coverage:coverage(valid.length,matches.length),
    small:valid.filter(m=>isNum(m.division_count) && m.division_count<3).length,
    change:first && last!==first ? onDate(last)-onDate(first) : null,
    spread:scores.length>1 ? Math.sqrt(mean(scores.map(x=>(x-average)**2))) : null,
    divisions:[...new Set(matches.map(m=>m.division))].sort(),
    reasons:[...new Set(matches.flatMap(m=>m.reasons))]};
}

function inPeriod(m,{year,division,from,to}) {
  return (!year || String(m.year)===year) && (!division || m.division===division)
    && (!from || (m.matchDate && m.matchDate>=from)) && (!to || (m.matchDate && m.matchDate<=to));
}

function sharedMatches(a,b) {
  const key = m=>[m.year,m.match_id,m.division].join('/');
  const other = new Map(b.filter(m=>m.division!=='ND').map(m=>[key(m),m]));
  return a.filter(m=>other.has(key(m))).map(m=>[m,other.get(key(m))]);
}

if (typeof module !== 'undefined') module.exports={normalize,stats,inPeriod,sharedMatches};
