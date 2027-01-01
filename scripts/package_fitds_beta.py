"""Bundle the immutable Python-generated snapshot with the lookup Worker."""
import argparse
from fitds_verify_metrics import DIVISIONS, division_code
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
page = (a.ui/"index.html").read_text()
for script in ("benchmark.js", "comparison.js"):
    page = page.replace(f'<script src="{script}"></script>', '<script>' + (a.ui/script).read_text() + '</script>')
html=json.dumps(page,ensure_ascii=False)
a.output.parent.mkdir(parents=True,exist_ok=True)
def pack(obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
    return b64encode(gzip.compress(raw,mtime=0)).decode()
index=json.loads(gzip.decompress(a.index.read_bytes()))
# Keep references outside the athlete shards. No duplication of Stage data per person.
index["division_aliases"] = DIVISIONS
catalog = index.setdefault("stage_catalog", {})
for key, item in json.loads((a.ui/"stage-references.json").read_text()).items():
    if key in index["matches"]:
        if not item["source"].startswith(f"https://mare2.fitds.it/uploads/gare/{key}/"):
            raise ValueError(f"Incorrect source for match {key}")
        catalog[key] = item
# Counts describe the size of the Verify sample, not the official ranking.
entrants = {}
for records in index["people"].values():
    for mid, _, number, raw, status, rows in records:
        if str(mid) in catalog and status == "complete" and rows:
            entrants.setdefault(str(mid), {}).setdefault(division_code(raw), set()).add(number)
index["division_counts"] = {
    mid: {code: len(numbers) for code, numbers in groups.items()}
    for mid, groups in entrants.items()
}
shards=[{} for _ in range(64)]
for key,rows in index.pop("people").items():
    slot=0
    for byte in key.encode():slot=(slot*31+byte)%64
    shards[slot][key]=rows
a.output.write_text(template.replace("__DOJO_HTML__",html)
    .replace("__DOJO_INDEX__",pack(index))
    .replace("__DOJO_SHARDS__",json.dumps([pack(shard) for shard in shards],separators=(",",":"))))
