const {test}=require('node:test');
const assert=require('node:assert/strict');
const {normalize,stats,inPeriod,sharedMatches}=require('../performance-analytics/beta/benchmark.js');
const stage=(id,hf,bestHf,maxPoints)=>({stage:id,metrics:{hit_factor:hf},
  official:{bestHf,maxPoints},verify_benchmark:{percent:42}});
function result(stages,entry={},match={}){
 return normalize({confirmed_verify:[{year:2027,match_date:'2027-01-03',match_id:1,
  stage_results:[{status:'complete',division:'C',stages,...entry}],...match}]})[0];
}
const full=stage('1',4,4,50);
test('Benchmark uses the stage HF and maximum, independently of demo points',()=>{
 const m=result([{...full,official:{...full.official,officialPoints:1}},stage(2,1,2,150)]);
 assert.equal(m.score,62.5);
 assert.equal(m.unweighted,42);
 assert.equal(result([stage(1,0,3,100)]).score,0);
});
test('Missing and invalid fields never become zero or a Verify score',()=>{
 for(const bad of [stage(2,null,5,50),stage(2,1,null,50),stage(2,1,0,50),stage(2,6,5,50),
  stage(2,2,5,null),stage(2,1,5,0),{...full,stage:2,official:null}]){
  const m=result([full,bad]);
  assert.equal(m.score,null);assert.equal(m.validCount,1);assert.ok(m.reasons.length);
 }
 assert.equal(result([full],{status:'incomplete'}).score,null);
 assert.equal(result([full],{division:'ND'}).score,null);
 assert.equal(result([full,{...full,stage:'01'}]).score,null);
 assert.equal(result([full],{},{reference_stages:['1','2']}).score,null);
 assert.equal(result([]).score,null);
});
test('No change for one date, no spread for one race, no coverage for no races',()=>{
 const a=result([full]);
 assert.equal(stats([a]).spread,null);
 assert.equal(stats([a,a]).change,null);
 assert.equal(stats([]).coverage,null);
 assert.equal(stats([a,result([])]).coverage,50);
});
test('Dates are inclusive and verified. Multiple events on a date are averaged',()=>{
 const a=result([full]),b=result([stage(1,0,5,100)]);
 const later=result([full],{},{match_date:'2027-02-05'});
 assert.equal(stats([later,b,a]).change,50);
 assert.equal(stats([a,b]).spread,50);
 assert.equal(inPeriod(a,{year:'2027',from:a.matchDate,to:a.matchDate}),true);
 assert.equal(inPeriod(a,{year:'2026'}),false);
 assert.equal(inPeriod(a,{division:'PO'}),false);
 for(const date of ['2027-02-29','2022-01-03',null]){
  const m=result([full],{},{match_date:date,date:'2027-02-10'});
  assert.equal(m.matchDate,null);
  assert.equal(stats([a,m]).change,null);
  assert.ok(!inPeriod(m,{from:'2027-01-01'}));
 }
});
test('A common date alone is insufficient. Event, season and division must match',()=>{
 const a=result([full]);
 for(const x of [{division:'O'},{year:2028},{match_id:2}])assert.equal(sharedMatches([a],[{...a,...x}]).length,0);
 assert.equal(sharedMatches([a],[a]).length,1);
 assert.equal(sharedMatches([{...a,division:'ND'}],[{...a,division:'ND'}]).length,0);
});
