"""Read only local FITDS Stage PDFs and their matching ranking pages. No network."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin

from fitds_sync import BASE, Links
from fitds_verify_metrics import division_code, stage_code

HEADER = re.compile(r'^\s*(.+?)\s+--\s+Overall Stage Results\s*$', re.M | re.I)
STAGE = re.compile(r'^\s*Stage\s+(\d+[A-Z]?)(?:[ \t]+--[ \t]+[^\n]+)?\s*$', re.M | re.I)
FIRST = re.compile(
    r'^\s*1\s+\d+\s+\d+[.,]\d+\s+(\d+[.,]\d+)\s+(\d+[.,]\d+)'
    r'\s+100[.,]0+\s+\d+\s+', re.M)


def references(text):
    """The first ranked competitor at 100% supplies both denominators."""
    divisions = {}
    for page in text.split('\f'):
        header, stage, winner = HEADER.search(page), STAGE.search(page), FIRST.search(page)
        if not (header and stage and winner):
            continue
        code = division_code(header[1])
        hf, points = (float(x.replace(',', '.')) for x in winner.groups())
        if code == 'ND' or hf <= 0 or points <= 0 or points % 5 != 0:
            continue
        rows = divisions.setdefault(code, {})
        key = stage_code(stage[1])
        if rows.setdefault(key, [hf, int(points)]) != [hf, int(points)]:
            raise ValueError(f'Conflicting winners for {code} stage {key}')
    return divisions


def read_match(path):
    match_id = int(path.stem)
    html = path.with_suffix('.html').read_text()
    parser = Links()
    parser.feed(html)
    links = [urljoin(BASE, url) for url, label in parser.links
             if label.strip().upper() in ('STAGE', 'STAGES')]
    source = path.with_suffix('.url').read_text().strip()
    if links != [source] or not source.startswith(f'{BASE}/uploads/gare/{match_id}/'):
        raise ValueError(f'Stage link mismatch for {match_id}')
    date_range = re.search(r'<small>\s*(\d{2}/\d{2}/\d{4})\s*-\s*(\d{2}/\d{2}/\d{4})\s*</small>', html)
    end_date = datetime.strptime(date_range[2], '%d/%m/%Y').date().isoformat() if date_range else None
    text = subprocess.check_output(['pdftotext', '-layout', str(path), '-'], text=True)
    divisions = references(text)
    # 1199 uses PCC on Stage and PI on Verify (184 matching competitor/stage rows).
    # This is local to that event. Do not equate PI and PC for other competitions.
    if match_id == 1199 and "PC" in divisions and "PI" not in divisions:
        divisions["PI"] = divisions.pop("PC")
    return dict(date=end_date, source=source, divisions=divisions)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('folder', type=Path)
    args.add_argument('output', type=Path)
    options = args.parse_args()
    catalog = json.loads(options.output.read_text()) if options.output.exists() else {}
    for url in sorted(options.folder.glob('*.url')):
        item = read_match(url.with_suffix('.pdf'))
        if not item['divisions']:
            print('Unsupported Stage report', url.stem)
            continue
        catalog[url.stem] = item
    # Keep one division per line so future additions have reviewable diffs.
    lines = []
    for key, item in sorted(catalog.items()):
        entries = [f'      "{code}": {json.dumps(rows)}'
                   for code, rows in sorted(item["divisions"].items())]
        lines.append(f'  "{key}": {{\n    "date": {json.dumps(item["date"])},\n'
                     f'    "source": {json.dumps(item["source"])},\n    "divisions": {{\n'
                     + ',\n'.join(entries) + '\n    }\n  }')
    options.output.write_text('{\n' + ',\n'.join(lines) + '\n}\n')
