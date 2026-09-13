"""Fresh external-balance and conversion-flow recall before new data/design."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v61'
PREP = ROOT/'artifacts/aer-history-v61-preparation'
BEFORE = '7d01182965485f28fa2d73bb7d1e1a30e1591f6f123f0a88f7eed88e58765706'
PARENT = '78fc42c3d0d45002654bc7af14287c00137c9057'
QUERIES = ['国际收支', '经常账户', '国际投资头寸', '证券投资净流入', 'balance of payments',
           'current account', 'primary income', 'foreign investment income', '外汇占款', '结售汇', '外币存贷款']


def ref(path): return {'path': str(path), 'sha256': file_hash(path)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    prior = read_json(ROOT/'reports/aer-price-transmission-review.json'); assert prior['ledger_sha256'] == BEFORE
    OUT.mkdir(); PREP.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'prior_history60_ref': prior['central_body']['history_ref'],
        'purpose': 'Reopen exact international balance, current-account, investment-income and bank FX conversion-flow history before choosing any source-only qualification or A214 formula.',
        'limits': 'Existing foreign-currency loans/deposits, reserves, HKMA or domestic credit are not actual bank FX conversions, international-investment returns, first-visible external-account vintages or equity-funded flows. Retain A203 and all old flow failures; no proxy renaming or sign/window retuning.',
        'previous_goal_turn': 'Progress: history60 changed authoritative next action after I181/I158/R05/H03 exact evidence and63 original PMI pages;297reference/252object readbacks,Git78fc42c and fresh-process post accepted. No live process.',
        'new_provider_requests': 0, 'candidate_designed': False, 'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__)})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']: shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP)); write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    rows = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode}); assert p.returncode == 0
        body = json.loads(p.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        rows.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    write_json(OUT/'search-summary.json', {'queries': rows, 'central_unchanged': True, 'candidate_designed': False}); assert l.status() == before


def exact():
    helper.OUT = OUT; helper.PREP = PREP; helper.BEFORE = BEFORE; helper.PARENT = PARENT; helper.QUERIES = QUERIES
    helper.exact()
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


if __name__ == '__main__': {'collect': collect, 'exact': exact}[sys.argv[1]]()
