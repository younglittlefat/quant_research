"""Source99: explicit NAS reuse and conditional current-stock qualification."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-current-input-v1'
PREP = ROOT/'artifacts/aer-petroleum-current-preparation-v1'
TRIAL = 'AER-PETROLEUM-CURRENT-INPUT-99'
DIRECTION = 'us-eia-retained-current-stock-input'
CAP = 335544320


def start():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == '0f77182ed1f86c6632301fed10cd5b81a8640d224fa39e5ed5180a269197749e'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 98
    assert state['used']['attempts'] == old['budget']['attempts'] == 97
    assert state['used']['data_calls'] == old['budget']['data_calls'] == 3565
    assert old['plan_allocation'] == {'engineering': 80, 'research': 18}
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    source_refs = {name: read_json(ROOT/f'reports/aer-petroleum-{report}.json')['evidence_ref']
        for name, report in [('source96', 'input'), ('source97', 'errata'), ('source98', 'full-report')]}
    manifests = {name: read_json(store.resolve(item['sha256'])) for name, item in source_refs.items()}
    full = read_json(store.resolve(manifests['source98']['files']['review.json']['sha256']))
    assert full['full_pdf_date_corroborates_archive'] and full['remaining_numeric_differences'] == 11
    assert not full['source_ready_for_development']
    selections = {
        'source96': {k: v for k, v in manifests['source96']['files'].items() if k.startswith('raw/') or k in
            ['capture-receipt.json', 'selected-releases.json', 'original-vintages.json', 'field-review.json', 'failed-source-inspection/diagnosis.json']},
        'source97': {k: v for k, v in manifests['source97']['files'].items() if k in
            ['errata-0.xlsx', 'workbook-inspection.json', 'reconciliation.json', 'review.json']},
        'source98': {k: v for k, v in manifests['source98']['files'].items() if k in
            ['full-report-0.pdf', 'full-report-1.pdf', 'full-report-2.pdf', 'recovered-inspection.json', 'visual-and-source-findings.json', 'review.json']}}
    assert len(selections['source96']) == 583 and len(selections['source97']) == 4 and len(selections['source98']) == 6
    market_ref = ref(ROOT/'artifacts/aer-claims-input-v1/artifact_bundle.json')
    market_manifest = read_json(store.resolve(market_ref['sha256']))
    market = {k: v for k, v in market_manifest['files'].items() if k.startswith('market/') or k == 'market-input-check.json'}
    assert len(market) == 617 and sum(v['byte_size'] for v in market.values()) == 197549784
    source_size = sum(v['byte_size'] for rows in selections.values() for v in rows.values())
    assert source_size+197549784+50000000 < CAP
    contract = ref(ROOT/'docs/adaptive-etf-petroleum-current-input.md')
    code = [Path(__file__), ROOT/'tools/aer_petroleum_current_fields.py', ROOT/'tools/aer_petroleum_current_daily.py',
        ROOT/'tools/aer_petroleum_fields.py', ROOT/'tools/aer_petroleum_inspect.py', Path(contract['path'])]
    assert all(p.is_file() for p in code)
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'real-provider-preflight.json', ledger.preflight())
    search = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane',
        'adaptive_etf_rotation', '--query', 'EIA', '--limit', '50'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    assert search.returncode == 0
    history = json.loads(search.stdout); assert history['continuous']['ledger_sha256'] == before['sha256']
    write_json(PREP/'central-history-search.json', history)
    assert ledger.status() == before
    for path in code: shutil.copyfile(path, PREP/path.name)
    selection = {'source_refs': source_refs, 'selections': selections, 'market_ref': market_ref, 'market_selection': market}
    write_json(PREP/'selection.json', selection)
    write_json(PREP/'resource-evidence.json', {'source_bytes': source_size, 'market_bytes': 197549784,
        'other_evidence_allowance': 50000000, 'plan_cap': CAP, 'old_remaining_storage': old['budget']['storage_bytes']-state['used']['storage_bytes'],
        'storage_ceiling_increment': 134217728, 'new_network_requests': 0})
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['storage_bytes'] += 134217728; mandate['plan_allocation'] = {'engineering': 81, 'research': 18}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old and mandate['budget']['data_calls'] == old['budget']['data_calls']
    assert mandate['budget']['seconds'] == old['budget']['seconds']
    assert mandate['budget']['storage_bytes']-state['used']['storage_bytes'] >= CAP
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source98 full-report dates and revision policy support a separate retained-current-field contract;1 engineering plan,1 attempt,128MiB measured full-source/market capacity,0 new requests; preserve all original source failures and science.'})
    after = ledger.status()
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'lane-after-revision.json', after)
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'],
        'budget_delta': {'trials': 1, 'attempts': 1, 'storage_bytes': 134217728},
        'old_trials_use_rounds_science_exposures_confirmations_preserved': True})
    prep = store.freeze_tree(PREP); refs = [*source_refs.values(), market_ref, prep, contract,
        ref(ROOT/'artifacts/aer-history-v36/artifact_bundle.json')]
    memory = read_json(ROOT/'artifacts/aer-history-v36/history-application.json')['memory_application']
    ledger.direction({'direction_id': DIRECTION, 'mechanism': 'EIA当期刊载库存的逐字段条件输入验证',
        'difference': 'Source-only reported-current estimates, retaining all original133cells, known errata and failed comparisons; no new economic mechanism.',
        'scope': {'assets': ['159981.SZ', '511260.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any unmatched raw current field, date without explicit source identity, invalid own-period stock identity, daily gap or altered Base market semantics.',
        'priority_reason': 'All289 originals and3 full-report identities are archived;19current fields can be qualified independently while13old arithmetic failures remain.',
        'memory_query': 'EIA', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Field-level semantic contract grounded in source98 revision policy and date text; no erasure of old failures.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Validate exact retained current-stock estimates before economics.',
        'next_action': 'Reuse frozen sources, validate all289publications and19current fields, then1222daily sessions and complete market input.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Exact retained current stocks may support conditional daily research with all old corrections and unqualified comparisons explicitly retained.',
        'falsifier': 'Current field/date/stock identity failure, unknown daily source absence or changed actual market inputs.',
        'resources': {'seconds': 3600., 'data_calls': 0, 'storage_bytes': CAP},
        'diagnostic_question': 'Are all19reported current stock fields,1222daily inputs and complete8000point market inputs valid under the separate retained-version contract?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'source_refs': source_refs, 'source_members': 593, 'market_members': 617, 'new_network_requests': 0,
            'features': '19reported_current_stock_estimates_only', 'raw_audit_columns': 133,
            'old_arithmetic_failures_preserved': 13, 'known_later_propane_errata_weeks_preserved': 6,
            'date_override': 'Only2026-06-19statistics: explicit fullPDFJune24date and archive identity, retain HTMLJune14conflict',
            'fields_parser_ref': ref(ROOT/'tools/aer_petroleum_current_fields.py'),
            'daily_validator_ref': ref(ROOT/'tools/aer_petroleum_current_daily.py'), 'first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-petroleum-current', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for path in code: shutil.copyfile(path, OUT/path.name)
    copied = []
    for group, entries in selections.items():
        for name, obj in entries.items():
            actual = store.resolve(obj['sha256']); dest = OUT/group/name
            assert dest.resolve().is_relative_to(OUT.resolve())
            dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(actual, dest)
            assert file_hash(dest) == obj['sha256']
            copied.append({'source_group': group, 'source_file': name, 'destination': dest.relative_to(OUT).as_posix(), **obj, 'actual_nas_read': True})
            if len(copied) % 100 == 0: print(json.dumps({'source_members_reused': len(copied)}), flush=True)
    write_json(OUT/'source-reuse.json', {'refs': source_refs, 'members': copied, 'count': len(copied),
        'bytes': source_size, 'new_network_requests': 0, 'complete': len(copied) == 593})
    print(json.dumps({'source_members_reused': len(copied), 'new_network_requests': 0}), flush=True)


def market():
    assert read_json(OUT/'field-review.json')['all_current_fields_valid']
    store = CentralStore(); selection = read_json(PREP/'selection.json'); copied = []
    assert not (OUT/'market').exists()
    for name, obj in selection['market_selection'].items():
        actual = store.resolve(obj['sha256']); dest = OUT/('prior-market-input-check.json' if name == 'market-input-check.json' else name)
        assert dest.resolve().is_relative_to(OUT.resolve())
        dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(actual, dest); assert file_hash(dest) == obj['sha256']
        copied.append({'source_file': name, 'destination': dest.relative_to(OUT).as_posix(), **obj, 'actual_nas_read': True})
        if len(copied) % 200 == 0: print(json.dumps({'market_members_reused': len(copied)}), flush=True)
    write_json(OUT/'market-reuse.json', {'source_ref': selection['market_ref'], 'members': copied, 'count': len(copied), 'bytes': 197549784})
    print(json.dumps({'market_members_reused': len(copied), 'new_network_requests': 0}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read_json(OUT/'review.json'); reuse = read_json(OUT/'source-reuse.json'); execution = read_json(OUT/'execution.json')
    assert reuse['complete'] and review['status'] in ['inconclusive', 'blocked_qualification', 'infrastructure_failure']
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    if review['source_ready_for_development']:
        assert read_json(OUT/'field-review.json')['all_current_fields_valid']
        assert read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT)
    size = sum(p.stat().st_size for directory in [OUT, PREP] for p in directory.rglob('*') if p.is_file()); assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': 0, 'storage_bytes': size},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-petroleum-current-input.json'; write_json(path, report)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ready_for_development': review['source_ready_for_development'], 'evidence_ref': bundle, 'handoff': report['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['start', 'market', 'finish'])
    args = parser.parse_args(); {'start': start, 'market': market, 'finish': finish}[args.action]()
