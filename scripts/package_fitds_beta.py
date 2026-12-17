"""Bundle the immutable Python-generated snapshot with the lookup Worker."""
import argparse
from base64 import b64encode
import json
import gzip
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--index",type=Path,required=True)
p.add_argument("--ui",type=Path,required=True)
p.add_argument("--output",type=Path,required=True)
a=p.parse_args()
template=(a.ui/"worker.js").read_text()
html=json.dumps((a.ui/"index.html").read_text(),ensure_ascii=False)
a.output.parent.mkdir(parents=True,exist_ok=True)
def pack(obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
    return b64encode(gzip.compress(raw,mtime=0)).decode()
index=json.loads(gzip.decompress(a.index.read_bytes()))
shards=[{} for _ in range(64)]
for key,rows in index.pop("people").items():
    slot=0
    for byte in key.encode():slot=(slot*31+byte)%64
    shards[slot][key]=rows
a.output.write_text(template.replace("__DOJO_HTML__",html)
    .replace("__DOJO_INDEX__",pack(index))
    .replace("__DOJO_SHARDS__",json.dumps([pack(shard) for shard in shards],separators=(",",":"))))
