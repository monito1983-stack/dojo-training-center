import gzip,json,sys
def read(p): return json.loads(gzip.decompress(open(p,'rb').read()))
base, extra=map(read,sys.argv[1:3])
old={y['year']:y for y in base['coverage']}
for y in extra['coverage']:
 if not y['archive_gare']:continue
 if y['year'] not in old or not old[y['year']]['archive_gare']:old[y['year']]=y
 else:
  z=old[y['year']]
  z['unresolved_requests']=sorted(set(z['unresolved_requests'])&set(y['unresolved_requests']))
  z['checked']=z['archive_gare']-len(z['unresolved_requests'])-len(z['without_verify_link'])
for key,rows in extra['people'].items():
 target=base['people'].setdefault(key,[])
 seen={tuple(a[:4]) for a in target}
 target.extend(a for a in rows if tuple(a[:4]) not in seen)
for k,v in extra['matches'].items():
 if k not in base['matches'] or (not base['matches'][k][1] and v[1]):base['matches'][k]=v
base['coverage']=[old.get(y,dict(year=y,archive_gare=0,checked=0,without_verify_link=[],unresolved_requests=[])) for y in (2023,2024,2025,2026)]
with open(sys.argv[3],'wb') as f:f.write(gzip.compress(json.dumps(base,separators=(',',':'),ensure_ascii=False).encode(),mtime=0))
