"""Fresh exact currency-conversion mechanism recall after complete Source155 inputs."""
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
OUT = ROOT/'artifacts/aer-history-v62'
PREP = ROOT/'artifacts/aer-history-v62-preparation'
BEFORE = 'c16026f0d725f86a284ec08cc35a47d395f5579aba4a77d2981e96a9b8162b94'
PARENT = '8fa872408b5a3559ddbe5f238d9634895265c8b9'
QUERIES = ['结售汇', '涉外收付', '外汇供求', '结汇率', '结汇意愿', '人民币升值', '汇率风险', 'currency conversion', 'exchange settlement', '人民币汇率']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    report = read_json(ROOT/'reports/aer-safe-input-review.json'); assert report['ledger_sha256'] == BEFORE
    source = before['state']['trials']['AER-SAFE-INPUT-SOURCE-155']['outcome']
    assert source['finding']['source_ready_for_development'] and not source['finding']['strict_historical_PIT_qualified']
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'source155_ref': source['evidence_refs'][0], 'source155_qualification': source['finding'], 'source155_review_ref': report['review_ref'],
        'history61_ref': {'sha256': 'c15b7589b528c4a41e9500439090463de35ed5a216a46d0a010f8d5982a7830f'},
        'purpose': 'Recall exact currency conversion, nonresident receipt/payment and FX-risk economic definitions before deciding if a materially independent mechanism exists on complete latest8 original fields. No formula, carrier decision or returns.',
        'limits': 'Direct conversion is not bank FX loan/deposit quantities; aggregate own+client conversion and nonresident receipts have different populations, currencies and scopes. Do not identify conversion propensity, pure capital inflow or causal FX shocks from an unsupported ratio. Preserve A203 and other FX/rate/credit failures and all version limitations.',
        'previous_goal_turn': 'Progress: complete565market/44carrier actual prepare and two source clocks verified, zero requests, NAS1467reference audit, Git8fa8724 and fresh-process post. All execution terminal.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__), 'candidate_designed': False, 'new_provider_requests': 0})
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
