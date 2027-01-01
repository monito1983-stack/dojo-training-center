"""Cross-check local Stage references against the authorized snapshot, offline."""
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from fitds_verify_metrics import division_code, stage_code

with gzip.open(sys.argv[1], 'rt') as stream:
    index = json.load(stream)
catalog = json.loads((ROOT/'performance-analytics/beta/stage-references.json').read_text())
observed = {}
for records in index['people'].values():
    for mid, doc, number, division, status, rows in records:
        if str(mid) not in catalog:
            continue
        for row in rows:
            key = (str(mid), division_code(division), stage_code(row[0]))
            if row[2] is not None and (key not in observed or row[2] > observed[key]):
                observed[key] = row[2]

checked = set()
for mid, match in catalog.items():
    if not match['date'] or int(match['date'][:4]) != index['matches'][mid][0]:
        raise ValueError(f'Check season for {mid}')
    for division, stages in match['divisions'].items():
        for stage, (hf, points) in stages.items():
            key = mid, division, stage
            if hf != observed.get(key) or hf <= 0 or points <= 0 or points % 5:
                raise ValueError(f'Check Stage and Verify for {key}')
            checked.add(key)
print(len(catalog), 'matches,', len(checked), 'confirmed references')
print('Without reference:', sorted(observed.keys() - checked))
