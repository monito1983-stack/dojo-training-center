import json,re,time,shutil
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from urllib.parse import urlparse
root=Path(__file__).parent
import sys
root=Path(sys.argv[1])
(root/"pdfs").mkdir(parents=True,exist_ok=True)
manifest=json.loads((root/"manifest.json").read_text())
last=0.0
for m in manifest:
 tasks = [(url, root/'pdfs'/f'{m["id"]}-{i}.pdf') for i,url in enumerate(m['urls'])]
 stage = root/'stage'/f'{m["id"]}.pdf'
 if '--stage' in sys.argv and m.get('stage_url') and stage.with_suffix('.html').exists():
  tasks.append((m['stage_url'], stage))
 for url,out in tasks:
  if out.exists(): continue
  if urlparse(url).scheme!='https' or urlparse(url).hostname!='mare2.fitds.it': continue
  time.sleep(max(0,2-(time.monotonic()-last)))
  last=time.monotonic()
  try:
   with urlopen(Request(url,headers={'User-Agent':'DOJO-FITDS-Research/0.1 (public Verify, bounded serial indexing)'}),timeout=14) as r:
    if urlparse(r.url).hostname!='mare2.fitds.it': raise ValueError('redirect')
    data=r.read(15_000_001)
    if len(data)>15_000_000 or not data.startswith(b'%PDF'): raise ValueError('unexpected PDF response')
   out.write_bytes(data)
   if out == stage:stage.with_suffix('.url').write_text(url)
  except HTTPError as e:
   print(m['id'],e.code,flush=True)
   if e.code in (401,403,429,503):
    (root/'stopped.json').write_text(json.dumps({'http':e.code,'match_id':m['id']}))
    raise SystemExit(2)
  except Exception as e:
   print(m['id'],str(e),flush=True)
  if len(list((root/'pdfs').glob('*.pdf')))%10==0:print('PDF',len(list((root/'pdfs').glob('*.pdf'))),flush=True)
