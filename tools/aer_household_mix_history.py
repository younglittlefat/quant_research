"""Fresh lender/household-credit allocation recall after actual Source150 readiness."""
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
OUT = ROOT/'artifacts/aer-history-v58'
PREP = ROOT/'artifacts/aer-history-v58-preparation'
BEFORE = '3d10a5abef18c04d47fca75916c06310fcfa3b1d8d398a9847eda69da97ae562'
PARENT = 'd4cb7365a177275bbd716fece6fe57cddffbc9b6'
QUERIES = ['零售信贷', '零售贷款', 'retail credit', 'retail lending', '贷款结构', '信贷结构', '住户占比', '银行']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 213
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    report = read_json(ROOT/'reports/aer-credit-tail-review.json'); assert report['ledger_sha256'] == BEFORE
    source = before['state']['trials']['AER-CREDIT-TAIL-SOURCE-150']['outcome']
    assert source['finding']['source_ready_for_development'] and not source['finding']['candidate_designed']
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'source150_ref': source['evidence_refs'][0], 'source150_qualification': source['finding'],
        'history57_ref': report['history_ref'], 'source150_review_ref': report['review_ref'],
        'purpose': 'Recall exact lender/credit-allocation mechanisms before deciding whether actual latest household/corporate totals support an independent household balance-sheet economic hypothesis. No formula or candidate targets/returns.',
        'limits': 'Household aggregates include multiple purposes, not retail pricing, mortgage purpose or measured consumption. Source150 only latest sixcommon fields/actual44carriers/full565market, not arbitrary lookbacks. Preserve exact A201/A212 and I27/H01/I95/I124 boundaries.',
        'previous_goal_turn': 'Progress: Source150 actualJuneoriginal and565market input qualification, history57,856NASreadbacks, Gitd4cb736 andfreshprocesspost accepted. No live execution.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__)})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']: shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP)); write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    rows = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode})
        assert p.returncode == 0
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
