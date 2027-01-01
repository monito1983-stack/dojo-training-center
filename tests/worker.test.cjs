const {test}=require('node:test');
const assert=require('node:assert/strict');
const {gzipSync}=require('node:zlib');
const fs=require('node:fs');
const {normalize}=require('../performance-analytics/beta/benchmark.js');

const encode=x=>gzipSync(JSON.stringify(x)).toString('base64');
const index={matches:{1:[2028,'2028-05-04','Test',['verify']]},
 division_aliases:{'PRODUCTION OPTICS':'PO'},stage_catalog:{1:{
 date:'2028-05-03',source:'stage',divisions:{PO:{1:[4,60]},O:{1:[10,60]}}}}};
const entry=(n,div,hf)=>[1,0,n,div,'complete',[['01',1,hf]]];
const records={'primo test':[entry(1,'Production Optics',4)],'secondo test':[entry(2,'O',4)],
 'terzo test':[entry(3,'S',4)],'omonimo test':[entry(4,'S',4),entry(5,'O',4)]};
const source=fs.readFileSync(require.resolve('../performance-analytics/beta/worker.js'),'utf8')
 .replace('__DOJO_HTML__','""').replace('__DOJO_INDEX__',encode(index))
 .replace('__DOJO_SHARDS__',JSON.stringify(Array(64).fill(encode(records))));
const load=import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
async function search(name){
 const worker=(await load).default;
 const res=await worker.fetch(new Request('https://example.org/api/search',{
  method:'POST',body:JSON.stringify({name})}));
 assert.equal(res.status,200);
 return res.json();
}
test('Worker joins per stage, event and normalized division, preserving nulls',async()=>{
 const [a]=normalize(await search('Test Primo'));
 const [b]=normalize(await search('secondo test'));
 const [c]=normalize(await search('Terzo Test'));
 assert.equal(a.score,100);
 assert.equal(a.matchDate,'2028-05-03');
 assert.equal(a.division,'PO');
 assert.equal(b.score,40);
 assert.equal(c.score,null);
 assert.equal(c.unweighted,null);
});
test('Unknown and ambiguous identities do not inherit another result',async()=>{
 const report=await search('Omonimo Test');
 assert.equal(report.ambiguous_matches.length,1);
 assert.deepEqual(normalize(report),[]);
 assert.deepEqual(normalize(await search('Nessuna Corrispondenza')),[]);
});
