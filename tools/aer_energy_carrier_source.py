"""One bounded159930raw-source check; preserve history and current43-carrier scope."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess
from pymysql.cursors import DictCursor
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.source_requests import collect_sources
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_petroleum_flow_source import digest

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT/'artifacts/aer-history-v41'
PREP = ROOT/'artifacts/aer-energy-carrier-preparation-v1'
OUT = ROOT/'artifacts/aer-energy-carrier-source-v1'
TRIAL = 'AER-ENERGY-CARRIER-SOURCE-107'
DIRECTION = 'energy-equity159930-raw-input-check'
KEY = 'adaptive_etf_rotation/energy-carrier-v41'
CAP = 36000000
CODE = [Path(__file__), ROOT/'tools/aer_energy_carrier_validate.py', ROOT/'tools/aer_data_source_probe.py',
        ROOT/'src/quant_research/adapters/source_requests.py', ROOT/'docs/adaptive-etf-energy-carrier-source.md']


def archive_history():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); protection = read_json(HISTORY/'lane-before-protection.json')
    assert before['sha256'] == protection['ledger_sha256'] and before['state']['lease'] is None
    assert {k: digest(v) for k, v in before['state'].items()} == protection['protected_fields_sha256']
    assert not (HISTORY/'artifact_bundle.json').exists()
    summary = read_json(HISTORY/'summary.json'); exact = read_json(HISTORY/'exact-and-gap.json')
    assert len(summary['queries']) == 6 and len(exact['exact_documents']) == 7 and exact['legacy_raw_gaps'] == 6
    for i, row in enumerate(summary['queries']):
        saved = read_json(HISTORY/f'{i:02}-search.json')['result']
        assert saved['source'] == 'shared_mysql' and saved['continuous']['ledger_sha256'] == before['sha256']
    for entry in summary['reused_members']:
        path = HISTORY/'reused'/entry['group']/entry['file']
        assert file_hash(path) == entry['sha256'] and store.resolve(entry['sha256']).read_bytes() == path.read_bytes()
    application = read_json(HISTORY/'history-application.json')
    bundle = store.freeze_tree(HISTORY); manifest = read_json(store.resolve(bundle['sha256']))['files']
    for name, obj in manifest.items():
        assert store.resolve(obj['sha256']).read_bytes() == (HISTORY/name).read_bytes()
    record = {'category': 'administrative_history_review', 'prior_ledger_sha256': before['sha256'],
        'history_bundle': bundle, 'verified_members': len(manifest), 'application': application,
        'new_trials': 0, 'new_attempts': 0, 'new_provider_calls': 0, 'candidate_designed': False}
    revision = store.put('history_review', KEY, record)
    ledger.decide({'mode': 'broad_search', 'reason': application['actual_gap'], 'next_action': application['next_action'],
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle]})
    after = ledger.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for key in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']:
        a.pop(key, None); b.pop(key, None)
    assert a == b and store.get('history_review', KEY) == (record, revision)
    write_json(ROOT/'reports/aer-energy-carrier-history.json', {**record, 'history_review_revision': revision,
        'ledger_sha256': after['sha256'], 'all_research_state_and_budgets_preserved': True})
    print(json.dumps({'history_verified_members': len(manifest), 'ledger_sha256': after['sha256']}), flush=True)


def start():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    history = read_json(ROOT/'reports/aer-energy-carrier-history.json'); before = ledger.status(); state = before['state']
    assert before['sha256'] == history['ledger_sha256'] and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    old = deepcopy(ledger.mandate(state)); assert old['plan_allocation'] == {'engineering': 88, 'research': 18}
    assert state['used']['trials'] == old['budget']['trials'] == 106 and state['used']['attempts'] == old['budget']['attempts'] == 105
    assert state['used']['data_calls'] == old['budget']['data_calls']
    assert old['budget']['storage_bytes']-state['used']['storage_bytes'] >= CAP
    assert old['budget']['seconds']-state['used']['seconds'] >= 1800
    assert len(old['constraints']['assets']) == 43 and '159930.SZ' not in old['constraints']['assets']
    assert not PREP.exists() and not OUT.exists() and DIRECTION not in state['directions']
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'preflight.json', ledger.preflight())
    for path in CODE: shutil.copyfile(path, PREP/path.name)
    spec = []
    for endpoint, points, cap, fields in [
        ('fund_daily', 5000, 5000, ['ts_code','trade_date','open','high','low','close','pre_close','vol','amount']),
        ('fund_adj', 2000, 2000, ['ts_code','trade_date','adj_factor']),
        ('fund_div', 400, 5000, ['ts_code','ann_date','ex_date','pay_date','div_cash','div_proc'])]:
        parameters = {'ts_code': '159930.SZ'}
        if endpoint != 'fund_div': parameters.update(start_date='20210701', end_date='20260716')
        spec.append({'endpoint': endpoint, 'minimum_points': points, 'row_limit': cap, 'required_fields': fields, 'parameters': parameters})
    write_json(PREP/'provider-requests.json', {'requests': spec})
    routes = read_json(HISTORY/'web-discovery.json')['official_routes'][:3]
    docs = [{'id': name, 'url': row['url'], 'expected': 'pdf'} for name, row in zip(['listing2013','prospectus2020','annual2025'], routes)]
    write_json(PREP/'document-requests.json', {'requests': docs, 'calls': 3, 'seconds': 90, 'max_bytes': 20000000})
    contract = ref(CODE[-1]); mandate = deepcopy(old)
    for key, amount in [('trials', 1), ('attempts', 1), ('data_calls', 6)]: mandate['budget'][key] += amount
    mandate['plan_allocation'] = {'engineering': 89, 'research': 18}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': '159930has25missing dates and one null adjustment in existing NAS. One bounded raw-source engineering check,6requests,1800seconds/36MBfrom remaining balance; current43assets and all106old plans/science stay unchanged.'})
    after = ledger.status()
    for key in ['used','trials','directions','exposures','confirmations','rounds']: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'revision-preservation.json', {'revision_sha256': revision['sha256'], 'old_state_preserved': True,
        'old_constraints': old['constraints'], 'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 6, 'seconds': 0, 'storage_bytes': 0}})
    prep_bundle = store.freeze_tree(PREP); refs = [history['history_bundle'], prep_bundle, contract]
    memory = history['application']['memory_application']
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '159930能源股票ETF原始来源工程核对',
        'difference': 'New observed listed ETF raw data only; no economic novelty or direct crude mapping claimed.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Incomplete provider calendar or unexplained values/rights/issuer identity.',
        'priority_reason': 'Exact25dates/onefactor gaps and three observed issuer originals permit a bounded check before design.',
        'memory_query': '159930', 'memory_application': memory, 'history_refs': refs})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Capture bounded raw sources and compare original NAS data.',
        'next_action': 'Freeze old1197daily rows and rights first; request3provider responses and3issuer PDFs, validate complete dates and identity.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'}, 'expected': 'Raw sources resolve existing missing dates and allow dated identity/rights review.',
        'falsifier': 'Missing dates, conflicting old/new inputs or unverified identity/rights prevent raw input readiness.',
        'resources': {'seconds': 1800., 'data_calls': 6, 'storage_bytes': CAP}, 'memory_application': memory,
        'diagnostic_question': 'Can159930complete its raw inputs under8000points without masking old conflicts or changing43carrier scope?',
        'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'provider_requests': spec, 'document_requests': docs, 'candidate_designed': False,
            'current_assets_unchanged': old['constraints']['assets'], 'code_refs': {p.name: ref(p) for p in CODE}}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-energy-carrier', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan)
    write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    for path in CODE: shutil.copyfile(path, OUT/path.name)
    with store.connection() as connection, connection.cursor(DictCursor) as cursor:
        cursor.execute('SELECT ts_code,trade_date,open_price,high_price,low_price,close_price,pre_close,volume,amount,adj_factor FROM instrument_daily WHERE data_type=%s AND ts_code=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date', ('etf','159930.SZ','20210701','20260716'))
        rows = cursor.fetchall(); assert len(rows) == 1197
        cursor.execute('SELECT * FROM fund_dividend WHERE ts_code=%s ORDER BY ex_date', ('159930.SZ',))
        rights = cursor.fetchall()
    write_json(OUT/'prior-database.json', json.loads(json.dumps({'daily': rows, 'rights': rights}, default=str)))
    prior = store.stage_object(OUT/'prior-database.json'); store.register_objects([prior])
    assert read_json(store.resolve(prior['sha256'])) == read_json(OUT/'prior-database.json')
    write_json(OUT/'prior-freeze.json', {'object_ref': prior, 'frozen_before_new_provider_requests': True})
    cal_ref = read_json(HISTORY/'market-date-gaps.json')['calendar_ref']
    shutil.copyfile(store.resolve(cal_ref['sha256']), OUT/'calendar.parquet')
    write_json(OUT/'calendar-ref.json', cal_ref)
    print(json.dumps({'trial': TRIAL, 'old_daily_rows': len(rows), 'old_rights_rows': len(rights), 'prior_sha256': prior['sha256']}), flush=True)


def documents():
    assert (OUT/'prior-freeze.json').exists() and not (OUT/'documents').exists()
    spec = read_json(PREP/'document-requests.json')
    result = collect_sources(spec['requests'], OUT/'documents', max_calls=spec['calls'], max_seconds=spec['seconds'], max_bytes=spec['max_bytes'])
    write_json(OUT/'document-capture.json', result)
    print(json.dumps({'calls': result['calls'], 'statuses': [r['status'] for r in result['requests']]}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read_json(OUT/'review.json'); execution = read_json(OUT/'execution.json'); plan = read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not review['candidate_designed'] and not review['source_ready_for_development']
    for p in CODE: assert file_hash(p) == plan['source_contract']['code_refs'][p.name]['sha256']
    bundle = store.freeze_tree(OUT)
    calls = read_json(OUT/'provider/receipt.json')['calls']+read_json(OUT/'document-capture.json')['calls']
    size = sum(p.stat().st_size for d in [OUT,PREP,HISTORY] for p in d.rglob('*') if p.is_file())
    seconds = (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    assert calls <= 6 and size <= CAP and seconds <= 1800
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': seconds, 'data_calls': calls, 'storage_bytes': size},
        reflection={k: review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'),
        'history_ref': read_json(ROOT/'reports/aer-energy-carrier-history.json')['history_bundle'],
        'usage': {'seconds': seconds, 'data_calls': calls, 'storage_bytes': size}, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-energy-carrier-source.json'; write_json(path, report)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == report
    print(json.dumps({'evidence_ref': bundle, 'usage': report['usage'], 'handoff': report['handoff']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['history','start','documents','finish'])
    {'history': archive_history, 'start': start, 'documents': documents, 'finish': finish}[ap.parse_args().action]()
