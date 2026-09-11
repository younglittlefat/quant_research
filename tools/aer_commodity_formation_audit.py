"""Trace the original monthly R07 source dependency without creating a signal."""
from pathlib import Path
import argparse
import json
import shutil
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-commodity-formation-v1'
SOURCE = ROOT/'artifacts/aer-commodity-public-state-v1'
HISTORY = ROOT/'artifacts/aer-history-v8'
OLD = ROOT/'artifacts/aer-history-v7'
TRIAL = 'AER-COMMODITY-FORMATION-39'
DIRECTION = 'commodity-monthly-input-dependency'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    history_bundle = CentralStore().freeze_tree(HISTORY)
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': 'Original R07 formation-date input dependency audit; source engineering only',
        'difference': 'Original exact contract is monthly. Separate a conflicting transition leg from the required endpoint and audit source overlap with the older handoff.',
        'scope': {'assets': ['159985.SZ', '159980.SZ', '159981.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'data_status_scope': 'Frozen documents for an input audit, not complete strategy data.',
        'first_falsifier': 'Any required formation still lacks a certified actual index state or quote.',
        'priority_reason': 'Do not add unnecessary daily replication requirements to the original monthly contract.',
        'memory_query': 'I193-R07',
        'memory_application': 'Read exact research_item_contracts and realassets handoff, retaining all original source stops.',
        'reopening': {'reason': 'Exact legacy contract and full owner handoff distinguish consumed monthly states and reveal duplicate source bytes.',
                      'evidence_refs': [history_bundle, ref(SOURCE/'artifact_bundle.json')]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Trace precisely which source states the existing formula requires.',
        'next_action': 'Audit all 60 original monthly formations using frozen sources only.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The known December glass transition precedes month-end, but this alone cannot adjudicate whether its new-contract entry is correct.',
        'falsifier': 'Any necessary formation state, method applicability, eligible far, settlement or expiry remains uncertified.',
        'resources': {'seconds': 180., 'data_calls': 0, 'storage_bytes': 8388608},
        'diagnostic_question': 'Which exact source gaps affect the original monthly formula, and which source bytes were already available?',
        'memory_application': 'No alternative strategy definition, target, candidate return, correction by fit or extra source request.',
        'diagnostic_code_ref': ref(__file__), 'data_refs': [history_bundle, ref(SOURCE/'artifact_bundle.json')],
        'source_contract': {'scope': 'Original 60 formation dates; only literal documented new-contract projections and parameter dates.',
            'projection_not_admission': True, 'transitions': 'Report completed exchange-session count, do not infer actual completion in the presence of an unresolved source conflict.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-formation-audit', lease_seconds=300)['token']
    started = time.perf_counter(); OUT.mkdir(); finished = False
    try:
        store = CentralStore()
        original = read_json(HISTORY/'research_item_contracts.json')['body']
        contract = next(i for i in original['items'] if i['item_id'] == 'I193-R07')
        assert contract['formula']['formation_clock'] == 'last common China ETF/futures session of month after both closes'
        prefix = '20260906_adaptive_etf_rotation_iter193_three_studies_20260907_v1-'
        mapping_path = OLD/(prefix+'evidence_resumed_r07_mapping_review.json')
        mapping = read_json(mapping_path)['body']
        formations = [r['formation'] for r in mapping['meal_rows']]
        assert len(formations) == len(set(formations)) == 60
        calendar_path = ROOT/'artifacts/aer-ready-base-v3/legacy-return-library.parquet'
        sessions = pd.DatetimeIndex(pd.read_parquet(calendar_path)['trade_date'])
        assert all(pd.Timestamp(f) in sessions for f in formations)
        rolls = read_json(SOURCE/'canonical-roll-events.json')
        ccw = read_json(SOURCE/'ccw-records.json')
        basics = read_json(SOURCE/'reused/futures_basic.json')['rows']
        near_rows = []
        for formation in formations:
            # The December 2021 removal is directly documented by notice 48.
            roots = ['FG', 'MA', 'TA']+(['ZC'] if formation < '2021-12-15' else [])
            for root in roots:
                eligible = [r for r in rolls if r['root'] == root and r['start_date'] <= formation
                            and r['listed_publication_date'] <= formation]
                event = max(eligible, key=lambda r: (r['start_date'], r['listed_publication_date']))
                after_start = int(((sessions >= pd.Timestamp(event['start_date'])) & (sessions <= pd.Timestamp(formation))).sum())
                weight = max([r for r in ccw if r['root'] == root and r['parameter_date'] <= formation
                              and r['listed_publication_date'] <= formation], key=lambda r: r['parameter_date'])
                code = event['canonical_new']
                basic = [r for r in basics if r['ts_code'] == code]
                assert len(basic) == 1
                b = basic[0]
                assert b['list_date'] <= formation.replace('-', '') <= b['delist_date']
                near_rows.append({'formation': formation, 'root': root, 'literal_announced_new': code,
                    'event_start': event['start_date'], 'event_source': event['source'],
                    'listed_publication_date': event['listed_publication_date'],
                    'observed_etf_sessions_since_start_inclusive': after_start,
                    'calendar_window_completed_under_literal_rule': after_start > 5,
                    'raw_same_old_new': event['canonical_old'] == code,
                    'ccw_parameter_date': weight['parameter_date'], 'ccw': weight['ccw'],
                    'ccw_source': weight['source'], 'list_date': b['list_date'], 'expiry': b['delist_date'],
                    'admission_certified': False})
        conflicts = [r for r in near_rows if r['raw_same_old_new']]
        assert all(r['calendar_window_completed_under_literal_rule'] for r in conflicts)
        handoff = read_json(HISTORY/'evidence_handoff_realassets.json')['body']
        bindings = next(i for i in handoff['items'] if i['item_id'] == 'R07')['artifact_bindings']
        duplicate_source = next(i for i in bindings if i['label'] == 'shfe_2024_2025_methodology_original_bytes')
        current_source = ROOT/'artifacts/aer-commodity-method-source-v1/shfe_2024_method.pdf'
        assert file_hash(current_source) == duplicate_source['sha256']
        old_source = Path(duplicate_source['path'])
        assert old_source.is_file() and file_hash(old_source) == duplicate_source['sha256']
        write_json(OUT/'original-contract.json', contract)
        write_json(OUT/'monthly-literal-state-projection.json', near_rows)
        write_json(OUT/'consumption-boundary.json', {'monthly_formations': formations,
            'raw_glass_conflict_formations': conflicts,
            'reason': 'Old-leg interpolation has zero weight after the five-day transition under the literal rule. However the conflicting original row is not independently corrected, so do not certify its new leg from timing alone.',
            'other_unresolved_inputs': ['Effective DCE/SHFE method applicability for all formations',
                'Actual ECIA far-contract eligibility and consumed settlement coverage',
                'Actual daily cash weight from CCW and prices, not the quarterly RPRW',
                'Historical first-vintage certification and next-open capacity remain separate promotion gates']})
        write_json(OUT/'source-overlap.json', {'source': duplicate_source, 'current': ref(current_source),
            'same_sha256': True, 'old_local_bytes_verified': True,
            'correction': '37 recaptured an already preserved 2024 methodology. Its request cost remains used; the document is verification, not newly recovered evidence.'})
        shutil.copy2(__file__, OUT/Path(__file__).name)
        result = {'status': 'diagnostic', 'source_ready_for_strategy': False, 'candidate_returns': None,
            'candidate_targets_computed': False, 'formations': len(formations), 'literal_near_rows': len(near_rows),
            'known_conflict_formation_count': len(conflicts),
            'known_conflict_all_past_nominal_roll': all(r['calendar_window_completed_under_literal_rule'] for r in conflicts),
            'already_preserved_primary_document_recaptured': 'SHFE 2024-2025 methodology',
            'new_data_calls': 0, 'original_formula_changed': False, 'deployment_qualified': False,
            'observed': 'Original R07 consumes 60 month-ends. Literal new contracts and CCW observations can be traced, but literal projections remain uncertified source data.',
            'explanation': 'The glass old-leg ambiguity need not affect the monthly formula under the stated transition, but timing cannot decide whether the source new-leg entry is correct. Remaining original method/far/price gaps independently block admission.',
            'memory_application': 'Retain raw FG conflict and original R07 stop. Correct the claimed novelty of the recaptured 2024 SHFE file; no historical evidence or spent request is removed.',
            'next_action': 'Pause this exact source branch until a primary missing version or independent state record is available. Continue candidate search only on the already admitted data library.'}
        write_json(OUT/'result.json', result)
        bundle = store.freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'next_action']})
        finished = True
        ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive',
            'reason': result['explanation'], 'failure_boundary': 'Source dependency audit only; no target or return.',
            'reopen_condition': 'New primary applicable method/state evidence resolves an exact missing consumed input.',
            'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-commodity-formation-v1.json', {'result': result, 'evidence_ref': bundle,
                                                                'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        if not finished:
            ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


def finalize():
    """Record explicit source qualification; do not overwrite completed trial 39."""
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    trial = 'AER-COMMODITY-CLASSIFICATION-40'
    dest = ROOT/'artifacts/aer-commodity-formation-classification-v1'
    assert state['lease'] is None and state['trials'][TRIAL]['status'] == 'completed'
    assert state['directions'][DIRECTION]['status'] == 'active' and not dest.exists()
    source_ref = ref(OUT/'artifact_bundle.json')
    incident = ('39 completed and archived its data audit, but its finding status was diagnostic. '
        'Inconclusive convergence requires an explicit insufficiency status and correctly rejected it. '
        'The broad exception handler then attempted fail on the already released lease and was rejected. '
        'Both rejected calls made no ledger mutation; the completed original remains intact.')
    ledger.reflect({'trial_id': TRIAL, 'observed': incident,
        'explanation': 'Post-completion classification failure, not a failed source computation.',
        'memory_application': 'Preserve original result, completion, cost and references.',
        'failure_boundary': 'No source, account, formula or return changed.',
        'next_action': 'Append an explicit qualification audit with no source recomputation.',
        'learning_refs': [source_ref]})
    ledger.plan({'trial_id': trial, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'All 39 result objects match their archived hashes; the explicit source decision remains blocked.',
        'falsifier': 'Changed source evidence or any accidental conversion to strategy qualification.',
        'resources': {'seconds': 60., 'data_calls': 0, 'storage_bytes': 1048576},
        'diagnostic_question': 'Can the completed source dependency audit be explicitly classified without rewriting it?',
        'memory_application': incident, 'diagnostic_code_ref': ref(__file__), 'data_refs': [source_ref]})
    token = ledger.claim(trial, owner='primary-agent-source-classification', lease_seconds=120)['token']
    started = time.perf_counter(); dest.mkdir(); store = CentralStore()
    manifest = read_json(OUT/'artifact_bundle.json')
    for relative, row in manifest['files'].items():
        path = OUT/relative
        assert file_hash(path) == row['sha256']
        assert file_hash(store.resolve(row['sha256'])) == row['sha256']
    result = read_json(OUT/'result.json')
    assert result['source_ready_for_strategy'] is False and result['candidate_returns'] is None
    result = {**result, 'status': 'blocked_qualification', 'classified_trial': TRIAL,
        'original_evidence_ref': source_ref, 'post_completion_incident': incident,
        'verified_source_objects': len(manifest['files'])}
    write_json(dest/'result.json', result); shutil.copy2(__file__, dest/Path(__file__).name)
    bundle = store.freeze_tree(dest)
    ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
        usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
               'storage_bytes': sum(p.stat().st_size for p in dest.rglob('*') if p.is_file())},
        reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive',
        'reason': result['explanation'], 'failure_boundary': 'Source dependency and classification only.',
        'reopen_condition': 'New primary applicable method/state evidence resolves an exact missing consumed input.',
        'next_action': result['next_action']})
    write_json(ROOT/'reports/aer-commodity-formation-v1.json', {'result': result, 'evidence_ref': bundle,
                                                             'original_evidence_ref': source_ref,
                                                             'handoff': ledger.handoff(compact=True)})
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args(); finalize() if args.finalize else main()
