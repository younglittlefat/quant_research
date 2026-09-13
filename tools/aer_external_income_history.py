"""Recall external investment income and positions before source156 acquisition."""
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
OUT = ROOT/'artifacts/aer-history-v63'
PREP = ROOT/'artifacts/aer-history-v63-preparation'
BEFORE = '89ecb40748691b2edea4565e62d328fbc2535e789bfd853dfb0b2c5117803b82'
PARENT = 'bf9635dce57f75ce61deb4a26275367d5da587bd'
QUERIES = ['投资收益', '初次收入', '证券投资收益', '国际投资头寸', '对外资产负债',
           'investment income', 'primary income', 'portfolio investment']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    prior = read_json(ROOT/'reports/aer-conversion-history-review.json'); assert prior['ledger_sha256'] == BEFORE
    assert not OUT.exists() and not PREP.exists(); PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'history62_ref': prior['central_body']['history_ref'], 'history62_review_ref': prior['central_body']['review_bundle'],
        'purpose': 'Recall exact external investment income and international asset/liability mechanisms before original SAFE component/vintage feasibility inspection. No economic formula or targets.',
        'limits': 'Firm financial investment income is not national external income; income flows, financial transactions, position stocks and valuation changes are distinct. Preserve H61/H62, A203, R08, client/own/currency scope and first-vintage limits.',
        'previous_goal_turn': 'Progress: history62 exactR08/A203 and67original/402definition checks changed central next action, retained CSV-format failure, passed283NASreadbacks, Gitbf9635d and fresh-process post. All processes terminal.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__), 'new_provider_requests': 0, 'candidate_designed': False})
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
