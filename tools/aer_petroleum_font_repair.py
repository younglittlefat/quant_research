"""Source106 bounded same-ledger CID repair; no new data acquisition."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_petroleum_flow_source import digest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-petroleum-font-repair-input-v1'
PREP = ROOT/'artifacts/aer-petroleum-font-repair-preparation-v1'
DISCOVERY = ROOT/'artifacts/aer-petroleum-font-repair-discovery-v1'
TRIAL = 'AER-PETROLEUM-FONT-REPAIR-106'
DIRECTION = 'us-eia-flow-identity-h-font-repair'
BEFORE = '6c1665e46baade87581c12942f2b84618bddc0ea2fb2b14479909cca8318c60a'
CAP = 335544320
CODE = [Path(__file__), ROOT/'tools/aer_petroleum_flow_repair_fields.py', ROOT/'tools/aer_petroleum_glyphs.py',
    ROOT/'tools/aer_petroleum_font_fields.py', ROOT/'tools/aer_petroleum_font_daily.py', ROOT/'tools/aer_petroleum_flow_daily.py',
    ROOT/'tools/aer_petroleum_flow_fields.py', ROOT/'docs/adaptive-etf-petroleum-font-repair.md']


def copy_group(store, entries):
    rows = []
    for name, obj in entries.items():
        target = OUT/name; assert target.resolve().is_relative_to(OUT.resolve()) and not target.exists()
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(store.resolve(obj['sha256']), target)
        assert file_hash(target) == obj['sha256'] and target.stat().st_size == obj['byte_size']
        rows.append({'destination': name, **obj, 'actual_nas_read': True})
        if len(rows)%200 == 0: print(json.dumps({'reused_members': len(rows)}), flush=True)
    return rows


def start():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == BEFORE and state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert old['plan_allocation'] == {'engineering': 87, 'research': 18}
    for key, count in [('trials', 105), ('attempts', 104), ('data_calls', 3571)]: assert old['budget'][key] == state['used'][key] == count
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert old['budget']['seconds']-state['used']['seconds'] >= 3600
    history = read_json(DISCOVERY/'discovery.json'); search = read_json(DISCOVERY/'history-search.json')['result']
    assert history['ledger_sha256'] == search['continuous']['ledger_sha256'] == BEFORE
    assert any(r['trial_id'] == 'AER-PETROLEUM-FLOW-REPAIR-105' for r in search['continuous']['matches'])
    preview = read_json(DISCOVERY/'preview/field-review.json')
    assert preview['all_current_fields_valid'] and preview['parsed_releases'] == 31 and preview['independent_original_cells_checked'] == 1083
    assert preview['parser_sha256'] == file_hash(CODE[1]) and preview['glyph_reader_sha256'] == file_hash(CODE[2])
    assert read_json(DISCOVERY/'preview/visual-and-regression.json')['all25_previous_type0_failures_included']
    assert read_json(DISCOVERY/'font-metadata.json')['type0_all_used_literals_even_bytes_and_known_widths']
    source_ref = read_json(ROOT/'reports/aer-petroleum-flow-repair.json')['evidence_ref']
    manifest = read_json(store.resolve(source_ref['sha256']))['files']
    sources = {k: v for k, v in manifest.items() if k.startswith(('source99/', 'source104/'))}
    assert len(sources) == 596
    fixed = ['field-review.json', 'original-flow-vintages.json', 'previous104-preservation.json',
        'font-failure-inspection/diagnosis.json', 'aer_petroleum_glyphs.py', 'aer_petroleum_flow_repair_fields.py', 'review.json', 'plan.json']
    sources.update({'source105/'+k: manifest[k] for k in fixed})
    prior = read_json(store.resolve(manifest['field-review.json']['sha256']))
    assert prior['parsed_releases'] == 264 and len(prior['parse_errors']) == 25 and not prior['all_current_fields_valid']
    previous_selection = read_json(ROOT/'artifacts/aer-petroleum-flow-repair-preparation-v1/selection.json')
    market_ref = previous_selection['market_ref']; market_manifest = read_json(store.resolve(market_ref['sha256']))['files']
    market = {k: v for k, v in market_manifest.items() if k.startswith('market/') or k == 'market-input-check.json'}
    assert market == previous_selection['market_selection'] and len(market) == 617
    source_bytes = sum(v['byte_size'] for v in sources.values()); market_bytes = sum(v['byte_size'] for v in market.values())
    discovery_bytes = sum(p.stat().st_size for p in DISCOVERY.rglob('*') if p.is_file())
    assert market_bytes == 197549784 and source_bytes+market_bytes+discovery_bytes+50000000 <= CAP
    remaining = old['budget']['storage_bytes']-state['used']['storage_bytes']; increment = max(0, CAP-remaining)
    contract = ref(CODE[-1]); PREP.mkdir()
    protected = {k: digest(state[k]) for k in ['used', 'trials', 'directions', 'exposures', 'confirmations', 'rounds']}
    write_json(PREP/'lane-before-protection.json', {'ledger_sha256': BEFORE, 'mandate': old, 'used': state['used'],
        'protected_fields_sha256': protected, 'old_versions_sha256': digest(state['versions'])})
    write_json(PREP/'preflight.json', ledger.preflight())
    for path in CODE: shutil.copyfile(path, PREP/path.name)
    write_json(PREP/'selection.json', {'source_ref': source_ref, 'source_selection': sources, 'market_ref': market_ref, 'market_selection': market})
    write_json(PREP/'resource-evidence.json', {'source_bytes': source_bytes, 'source_members': len(sources), 'market_members': len(market),
        'market_bytes': market_bytes, 'discovery_bytes': discovery_bytes, 'preparation_and_output_allowance': 50000000,
        'plan_cap': CAP, 'old_remaining_storage': remaining, 'storage_ceiling_increment': increment, 'new_network_requests': 0, 'plan_seconds': 3600})
    discovery_bundle = store.freeze_tree(DISCOVERY); assert ledger.status() == before
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['storage_bytes'] += increment; mandate['plan_allocation'] = {'engineering': 88, 'research': 18}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old and all(mandate['budget'][k] == old['budget'][k] for k in ['data_calls', 'seconds'])
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Exact25Type0font repair with31archived-page previews; one engineering plan/attempt,0newrequests, measured320MiBcap. Preserve all105old plans, failures, full289/1222day/43carrier gates and scientific rules.'})
    after = ledger.status()
    for key in protected: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'revision-preservation.json', {'revision_sha256': revision['sha256'], 'old_protected_fields_preserved': protected,
        'old_versions_preserved': True, 'budget_delta': {'trials': 1, 'attempts': 1, 'storage_bytes': increment}, 'science_unchanged': True})
    prep_bundle = store.freeze_tree(PREP); refs = [source_ref, market_ref, discovery_bundle, prep_bundle, contract]; memory = history['memory_application']
    ledger.direction({'direction_id': DIRECTION, 'mechanism': 'EIA原水平Identity-H复合字体的工程修复',
        'difference': 'Exact105font reader correction only; preserve every287successful104and264successful105value and check. No economic trial.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any independent original glyph/cell disagreement, changed old result, incomplete actual daily market input.',
        'priority_reason': 'All25actual font failures and six former samples pass the frozen preview; full-scope verification still required.',
        'memory_query': 'AER-PETROLEUM-FLOW-REPAIR-105', 'memory_application': memory, 'history_refs': refs,
        'reopening': {'reason': 'Repair evidenced actual CID font handling while retaining105qualification failure and all old inputs.', 'evidence_refs': refs}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Complete original flow/day/market input gates with evidenced CID support.',
        'next_action': 'Verify289reports and both prior success sets, then1222daily sessions and43market carriers.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'}, 'expected': 'The exact font correction completes retained-version flows without altering old values or scientific rules.',
        'falsifier': 'Raw glyph disagreement, accounting error, changed old values, or incomplete daily and actual market inputs.',
        'resources': {'seconds': 3600., 'data_calls': 0, 'storage_bytes': CAP},
        'diagnostic_question': 'Do all original current-flow fields and actual daily Base inputs pass after the25evidenced font failures are repaired?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': refs,
        'source_contract': {'prior_trial': 'AER-PETROLEUM-FLOW-REPAIR-105', 'new_network_requests': 0, 'source_members': len(sources), 'market_members': 617,
            'code_refs': {p.name: ref(p) for p in CODE}, 'runtime_ref': ref(DISCOVERY/'runtime.json'),
            'full_original_reports': 289, 'old104_successful_reports': 287, 'old105_successful_reports': 264,
            'daily_rows': 1222, 'candidate_designed': False, 'first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-petroleum-font-repair', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()}); write_json(OUT/'plan.json', plan)
    for path in CODE: shutil.copyfile(path, OUT/path.name)
    copied = copy_group(store, sources)
    write_json(OUT/'source-reuse.json', {'source_ref': source_ref, 'members': copied, 'count': len(copied), 'bytes': source_bytes,
        'complete': len(copied) == 604, 'new_network_requests': 0})
    print(json.dumps({'source_members': len(copied), 'source_bytes': source_bytes, 'storage_increment': increment}), flush=True)


def market():
    assert read_json(OUT/'field-review.json')['all_current_fields_valid']
    store = CentralStore(); selected = read_json(PREP/'selection.json'); entries = deepcopy(selected['market_selection'])
    entries['prior-market-input-check.json'] = entries.pop('market-input-check.json'); copied = copy_group(store, entries)
    write_json(OUT/'market-reuse.json', {'source_ref': selected['market_ref'], 'members': copied, 'count': len(copied), 'new_network_requests': 0})
    print(json.dumps({'market_members': len(copied)}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    review = read_json(OUT/'review.json'); execution = read_json(OUT/'execution.json')
    assert read_json(OUT/'source-reuse.json')['complete'] and not review['candidate_designed'] and review['candidate_returns'] is None
    if review['source_ready_for_development']:
        assert read_json(OUT/'field-review.json')['all_current_fields_valid'] and read_json(OUT/'daily-validation.json')['full_daily_and_market_validation_passed']
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    bundle = store.freeze_tree(OUT)
    size = sum(p.stat().st_size for directory in [OUT, PREP, DISCOVERY] for p in directory.rglob('*') if p.is_file()); assert size <= CAP
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(), 'data_calls': 0, 'storage_bytes': size},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    report = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-petroleum-font-repair.json'; write_json(path, report)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == report
    print(json.dumps({'evidence_ref': bundle, 'used_bytes': size, 'handoff': report['handoff']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['start', 'market', 'finish'])
    {'start': start, 'market': market, 'finish': finish}[ap.parse_args().action]()
