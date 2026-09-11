"""Source67: six preregistered historical pages for concrete source66 residuals."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import decode_html, ref
from aer_hkma_source_check import allowed

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-hkma-reconciliation-v1'
PREP = ROOT / 'artifacts/aer-hkma-reconciliation-preparation-v1'
OLD = ROOT / 'artifacts/aer-hkma-history-v1'
TRIAL = 'AER-HKMA-RECONCILIATION-SOURCE-67'
DIRECTION = 'hkma-six-date-source-reconciliation'
DATES = ['2022-06-14', '2022-06-21', '2022-07-13', '2022-07-29', '2022-08-01', '2025-07-31']


def capture():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT / 'reports/aer-hkma-history-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 66 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == 68 and old['plan_allocation'] == {'engineering': 52, 'research': 16}
    exceptions = read_json(OLD / 'identity-exceptions.json')['exceptions']
    assert sorted({r['date'] for rows in exceptions.values() for r in rows}) == DATES
    source = ref(OLD / 'artifact_bundle.json'); store.resolve(source['sha256'])
    contract = ref(ROOT / 'docs/adaptive-etf-hkma-reconciliation-source.md')
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    shutil.copyfile(__file__, PREP / Path(__file__).name)
    shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    write_json(PREP / 'reopening-evidence.json', {'source66': source, 'exceptions': exceptions, 'dates': DATES})
    mandate = deepcopy(old); mandate['plan_allocation'] = {'engineering': 53, 'research': 15}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate); restored['plan_allocation'] = old['plan_allocation']; restored['requirements_ref'] = old['requirements_ref']
    assert restored == old
    ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Transfer one unused research slot to source engineering for the six concrete source66 discrepancies. Total68plans,all resource ceilings,prioruseandexposuresandscientificcriteriaunchanged.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP / 'preservation.json', {'old_use_trials_exposures_confirmations_rounds_preserved': True,
        'resource_ceilings_and_scientific_criteria_unchanged': True, 'plan_allocation': mandate['plan_allocation']})
    preparation = store.freeze_tree(PREP)
    application = 'Source66 preserves six non-rounding residual dates after complete pagination;65 first100rows cannot establish old history identities. Original I194H17 OIS/clock/vintage requirements remain;noA205candidate.'
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '香港货币统计六个实际账式差额的原页核对',
        'difference': 'Fixed complete residual-date set from frozen66;newly requested exact historical pages can separate API mapping error from an official retained-page discrepancy.',
        'scope': {'assets': ['159920.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Page unavailable,mismatch remains,or no explicit source/version explanation.',
        'priority_reason': 'Six concrete failures have directly observed official URL routes;read them before any economic design.',
        'memory_query': 'HKMA', 'memory_application': application, 'history_refs': [source, preparation],
        'reopening': {'reason': 'Six frozen source66 identity failures justify a bounded source-only readback.', 'evidence_refs': [source]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Reconcile the six exact66residual dates under a bounded engineering-slot transfer.',
        'next_action': 'Read six original pages;keep all API values and clocks unchanged;no economic design.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Historical pages may locate a source mapping or asynchronous vintage problem but may reproduce the unexplained discrepancy.',
        'falsifier': 'No page or no explicit resolution;do not algebraically correct original values.',
        'resources': {'seconds': 900., 'data_calls': 6, 'storage_bytes': 16777216},
        'diagnostic_question': 'Do the six exact official pages reproduce the API residuals,and what do their clocks and notes actually establish?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [source, preparation, contract, ref(ROOT / 'tools/aer_hkma_source_check.py'), ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'dates': DATES, 'max_requests': 6, 'per_request_byte_cap': 2*1024*1024,
            'total_received_byte_cap': 12*1024*1024, 'timeout_seconds': 20, 'retries': 0,
            'route': 'Observed official English daily-monetary-statistics/YYYY/MM/ms-YYYYMMDD/ route.',
            'candidate_designed': False, 'original_h17_qualified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-hkma-reconciliation', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_hkma_source_check.py', 'aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    records = []; received = 0
    for day in DATES:
        url = f'https://www.hkma.gov.hk/eng/data-publications-and-research/data-and-statistics/daily-monetary-statistics/{day[:4]}/{day[5:7]}/ms-{day.replace("-", "")}/'
        assert allowed(url)
        row = {'date': day, 'url': url, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as response:
                assert allowed(response.url)
                raw = response.read(2*1024*1024+1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''))
            received += len(raw); assert len(raw) <= 2*1024*1024 and received <= 12*1024*1024
            path = OUT / 'raw' / (day + '.html'); path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw), status='received')
            html, encoding = decode_html(raw, row['content_type']); row['encoding'] = encoding
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        records.append(row); write_json(OUT / 'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received})
        print(json.dumps({k: row.get(k) for k in ['date', 'status', 'bytes', 'error_type']}), flush=True)
        time.sleep(.25)


def finish():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    execution = read_json(OUT / 'execution.json'); review = read_json(OUT / 'review.json'); receipt = read_json(OUT / 'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-hkma-reconciliation-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'handoff': result['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
