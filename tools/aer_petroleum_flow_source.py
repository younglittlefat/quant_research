"""Source104: bounded same-ledger reuse of already archived petroleum flows."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-flow-input-v1'
PREP = ROOT/'artifacts/aer-petroleum-flow-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v40'
TRIAL = 'AER-PETROLEUM-FLOW-INPUT-104'
DIRECTION = 'us-eia-retained-current-flow-input'
CAP = 335544320
BEFORE = '8bd8470e9c91be4d905fe2d926264b4fbe6b9c781d10c14bfbac92c870a14022'


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def copy_members(store, entries, destination):
    copied = []
    for name, obj in entries.items():
        target = destination/name; assert target.resolve().is_relative_to(OUT.resolve()) and not target.exists()
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(store.resolve(obj['sha256']), target)
        assert file_hash(target) == obj['sha256'] and target.stat().st_size == obj['byte_size']
        copied.append({'source_file': name, 'destination': target.relative_to(OUT).as_posix(), **obj, 'actual_nas_read': True})
        if len(copied)%200 == 0: print(json.dumps({'reused_members': len(copied)}), flush=True)
    return copied


def start():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == BEFORE and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    for key, count in [('trials', 103), ('attempts', 102), ('data_calls', 3571)]:
        assert state['used'][key] == old['budget'][key] == count
    assert old['plan_allocation'] == {'engineering': 85, 'research': 18}
    assert old['budget']['seconds']-state['used']['seconds'] >= 3600
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    history = read_json(HISTORY/'history-application.json')
    for index in range(14):
        query = read_json(HISTORY/f'{index:02}-search.json')['result']
        assert query['source'] == 'shared_mysql' and query['continuous']['ledger_sha256'] == BEFORE
        assert not query['legacy']['results_truncated']
        assert len(query['legacy']['external_scan']['skipped_documents']) == 10
    preview = read_json(HISTORY/'flow-preview/field-review.json')
    assert preview['all_current_fields_valid'] and preview['parsed_releases'] == 3 and preview['independent_original_cells_checked'] == 107
    source_ref = read_json(ROOT/'reports/aer-petroleum-current-input.json')['evidence_ref']
    source_manifest = read_json(store.resolve(source_ref['sha256']))
    fixed = ['original-vintages.json', 'field-review.json', 'review.json', 'daily-validation.json', 'daily-current-stocks.parquet',
        'source96/capture-receipt.json', 'source98/recovered-inspection.json', 'retained-comparison-failures.json']
    sources = {k: v for k, v in source_manifest['files'].items() if k.startswith('source96/raw/') or k in fixed or
        (k.startswith('source98/full-report-') and k.endswith('.pdf'))}
    assert len(sources) == 589
    previous = read_json(store.resolve(sources['field-review.json']['sha256']))
    assert previous['all_current_fields_valid'] and previous['old13_failures_exactly_preserved']
    market_ref = ref(ROOT/'artifacts/aer-claims-input-v1/artifact_bundle.json')
    market_manifest = read_json(store.resolve(market_ref['sha256']))
    market = {k: v for k, v in market_manifest['files'].items() if k.startswith('market/') or k == 'market-input-check.json'}
    assert len(market) == 617 and sum(v['byte_size'] for v in market.values()) == 197549784
    source_bytes = sum(v['byte_size'] for v in sources.values())
    history_bytes = sum(p.stat().st_size for p in HISTORY.rglob('*') if p.is_file())
    assert source_bytes+197549784+history_bytes+50000000 <= CAP
    contract = ref(ROOT/'docs/adaptive-etf-petroleum-flow-input.md')
    code = [Path(__file__), ROOT/'tools/aer_petroleum_flow_fields.py', ROOT/'tools/aer_petroleum_flow_daily.py', Path(contract['path'])]
    assert preview['parser_sha256'] == file_hash(code[1])
    assert all(p.is_file() for p in code)
    PREP.mkdir()
    protected = {k: digest(state[k]) for k in ['used', 'trials', 'exposures', 'confirmations', 'rounds']}
    write_json(PREP/'lane-before-protection.json', {'ledger_sha256': BEFORE, 'mandate': old, 'used': state['used'],
        'protected_fields_sha256': protected, 'old_versions_sha256': digest(state['versions'])})
    write_json(PREP/'preflight.json', ledger.preflight())
    for path in code: shutil.copyfile(path, PREP/path.name)
    selection = {'source_ref': source_ref, 'source_selection': sources, 'market_ref': market_ref, 'market_selection': market}
    write_json(PREP/'selection.json', selection)
    remaining = old['budget']['storage_bytes']-state['used']['storage_bytes']; increment = max(0, CAP-remaining)
    write_json(PREP/'resource-evidence.json', {'source_bytes': source_bytes, 'source_members': len(sources),
        'market_bytes': 197549784, 'market_members': 617, 'history_bytes_before_freeze': history_bytes,
        'preparation_and_derived_allowance_bytes': 50000000, 'plan_cap': CAP, 'old_remaining_storage': remaining,
        'storage_ceiling_increment': increment, 'new_network_requests': 0, 'plan_seconds': 3600})
    history_bundle = store.freeze_tree(HISTORY)
    assert ledger.status() == before
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['storage_bytes'] += increment; mandate['plan_allocation'] = {'engineering': 86, 'research': 18}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    assert all(mandate['budget'][key] == old['budget'][key] for key in ['data_calls', 'seconds'])
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Validate the previously unread lower flow panel of existing289originalPDFs and1222days; one engineering plan and attempt,0newrequests, measured320MiBcap including exact NAS sources/market and outputs. Preserve all old failures and scientific gates.'})
    after = ledger.status()
    for k in protected: assert after['state'][k] == state[k]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'revision-preservation.json', {'revision_sha256': revision['sha256'], 'old_protected_fields_preserved': protected,
        'old_versions_preserved': True, 'budget_delta': {'trials': 1, 'attempts': 1, 'storage_bytes': increment}, 'science_unchanged': True})
    prep_bundle = store.freeze_tree(PREP); refs = [source_ref, market_ref, history_bundle, prep_bundle, contract]
    memory = history['memory_application']
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '已有EIA原周报当期供应流量的字段与日度来源验证',
        'difference': 'Raw flow inputs only, no strategy formula; version tags and absent preintroduction transfer fields preserved.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Raw current cell, source clock, own-period accounting or full Base input validation fails.',
        'priority_reason': 'The already archived pages contain a separate flow panel; all required originals are reusable without any new network request.',
        'memory_query': 'products supplied', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Source-only expansion from19stockfields to distinct33/37flowrows with explicit source version changes; no economic retry.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Qualify actual current flows and unchanged market inputs before any economic design.',
        'next_action': 'Decode and check all289PDFs, then1222day source identities and market semantics; archive any failure.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Current reported flows may form conditional inputs with explicitly versioned scope and missing preintroduction fields.',
        'falsifier': 'Any failed original current-cell, clock, current identity, missing-source explanation or unchanged actual market gate.',
        'resources': {'seconds': 3600., 'data_calls': 0, 'storage_bytes': CAP},
        'diagnostic_question': 'Do all original current flows and complete daily/market inputs satisfy the frozen retained-version source contract?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'source_members': len(sources), 'market_members': 617, 'new_network_requests': 0,
            'common_label_fields': 33, 'version_optional_fields': 4, 'weekly_originals': 289, 'daily_rows': 1222,
            'field_parser_ref': ref(code[1]), 'daily_validator_ref': ref(code[2]),
            'old_133cell_stock_gate_and_13failures_preserved': True, 'candidate_designed': False, 'first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-petroleum-flow', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for path in code: shutil.copyfile(path, OUT/path.name)
    copied = copy_members(store, sources, OUT/'source99')
    write_json(OUT/'source-reuse.json', {'source_ref': source_ref, 'members': copied, 'count': len(copied), 'bytes': source_bytes, 'complete': len(copied) == len(sources), 'new_network_requests': 0})
    print(json.dumps({'source_members': len(copied), 'source_bytes': source_bytes, 'storage_increment': increment, 'trial': TRIAL}), flush=True)


def market():
    assert read_json(OUT/'field-review.json')['all_current_fields_valid']
    store = CentralStore(); selected = read_json(PREP/'selection.json')
    entries = deepcopy(selected['market_selection']); original = entries.pop('market-input-check.json')
    entries['prior-market-input-check.json'] = original
    copied = copy_members(store, entries, OUT)
    write_json(OUT/'market-reuse.json', {'source_ref': selected['market_ref'], 'members': copied, 'count': len(copied), 'new_network_requests': 0})
    print(json.dumps({'market_members': len(copied)}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read_json(OUT/'review.json'); execution = read_json(OUT/'execution.json')
    assert read_json(OUT/'source-reuse.json')['complete']
    assert review['status'] in ['inconclusive', 'blocked_qualification', 'infrastructure_failure']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    if review['source_ready_for_development']:
        assert read_json(OUT/'field-review.json')['all_current_fields_valid']
        assert read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT)
    size = sum(p.stat().st_size for directory in [OUT, PREP, HISTORY] for p in directory.rglob('*') if p.is_file()); assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(), 'data_calls': 0, 'storage_bytes': size},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-petroleum-flow-input.json'; write_json(path, report)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == report
    print(json.dumps({'evidence_ref': bundle, 'used_bytes': size, 'handoff': report['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['start', 'market', 'finish'])
    {'start': start, 'market': market, 'finish': finish}[ap.parse_args().action]()
