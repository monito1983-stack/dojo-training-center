import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from discover_fitds_history import Page
from fitds_stage_references import references
from fitds_verify_metrics import division_code, parse_competitors, competitor_reports


class VerifyTests(unittest.TestCase):
    def test_divisions(self):
        for label in ('PC Optics', 'PCC Optics', 'pcc-optics', 'PCO'):
            self.assertEqual(division_code(label), 'PCO')
        self.assertEqual(division_code('DIV:DIV:DIV:'), 'ND')
        self.assertEqual(len({division_code(s) for s in (
            'Production Optics', 'Standard Optics', 'Open', 'Optics', 'PCC', 'PCC Iron')}), 6)

    def test_parser(self):
        text = """1 Rossi, Uno DIV: Production Optics CLASS: A
STG Factor Pts A C D Ded MI NS PE OT Time
Stage 01 4,25 85 17 0 0 0 0 0 0 20
2 Rossi, Due DIV: PO CLASS: A
STG Factor Pts A C D Ded MI NS PE Time
Stage 1 5.00 100 20 0 0 0 0 0 0 20
3 Rossi, Tre DIV: Optics CLASS: A
STG Factor Pts A C D Ded MI NS PE Time
Stage 1 10.00 100 20 0 0 0 0 0 0 10"""
        rows = competitor_reports(parse_competitors([text]))
        stage = rows[0]['stages'][0]
        self.assertEqual(stage['verify_benchmark']['percent'], 85)
        self.assertIsNone(stage['metrics']['penalties']['overtime'])
        self.assertIsNone(rows[2]['stages'][0]['verify_benchmark']['percent'])

    def test_stage(self):
        page = """PRODUCTION OPTICS -- Overall Stage Results
Stage 01 -- Stage 1
  1 56 18,21 3,0752 60,0000 100,00 260 ESEMPIO
  2 43 16,05 2,6791 52,2717 87,12 144 SECONDO"""
        self.assertEqual(references(page), {'PO': {'1': [3.0752, 60]}})
        for bad in [page.replace('100,00','98,00'), page.replace('60,0000','52,1000'),
                    page.replace('3,0752','0,0000')]:
            self.assertEqual(references(bad), {})
        with self.assertRaises(ValueError):
            references(page+'\f'+page.replace('3,0752','4,0752'))

    def test_discovery(self):
        page = Page()
        page.feed('<a href="v.pdf">Verify</a><a href="s.pdf"><span></span> STAGE </a>')
        self.assertEqual(page.links, ['v.pdf'])
        self.assertEqual(page.stage_links, ['s.pdf'])

    def test_future_season(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            future = folder / '2028'
            future.mkdir()
            (future/'manifest.json').write_text(json.dumps([
                dict(id=2000, year=2028, urls=[], status='public_ranking_checked')]))
            (future/'inventory.json').write_text(json.dumps(dict(
                year=2028, ids=[2000], archive_complete=True, pages=1)))
            (folder/'official.json').write_text('{"confirmed_verify":[]}')
            subprocess.run([sys.executable, SCRIPTS/'build_fitds_beta.py',
                '--manifest',future/'manifest.json','--pdfs',future/'pdfs',
                '--official',folder/'official.json','--output',future/'index.json.gz'],check=True)
            base = dict(coverage=[], matches={}, people={}, stage_catalog={'1': {}})
            (folder/'base.gz').write_bytes(gzip.compress(json.dumps(base).encode()))
            subprocess.run([sys.executable, SCRIPTS/'reconcile_fitds_archive.py',
                folder/'base.gz', folder, folder/'candidate.gz'],check=True)
            snapshot = json.loads(gzip.decompress((folder/'candidate.gz').read_bytes()))
            self.assertEqual(snapshot['coverage'][0]['without_verify_link'], [2000])
            self.assertEqual(snapshot['stage_catalog'], base['stage_catalog'])
