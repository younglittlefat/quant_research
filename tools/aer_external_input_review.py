"""Source158 NAS readback, independent original/daily checks and Git acceptance."""
from copy import deepcopy
from decimal import Decimal
from email import message_from_string
from email.utils import parsedate_to_datetime
from pathlib import Path
import argparse, ast, json, re, subprocess
import numpy as np
import pandas as pd
from aer_external_input_source import ROOT, OUT as SOURCE, PREP, TRIAL, DIRECTION, OLD_DIRECTION, PARENT, BEFORE, CODE, FIELDS, QUARTERS, QUALIFIED, AMBIGUOUS, CAP, SECONDS, ledger, git
from aer_fed_balance_inspect import Tables
from aer_external_quarter_inspect import norm, number
from aer_treasury_calendar_source import decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.contracts import verify_ref

AUDIT = ROOT/'artifacts/aer-external-input-review-v2'
POST = ROOT/'artifacts/aer-external-input-post-v1'
REPORT = 'reports/aer-external-input-review.json'
RECOVERY = '6e7139d466129f02aad9662a36bdd2815b438d1a0e79ce127a579c2c165233a3'
RECOVERY_REF = {'path': str(ROOT/'artifacts/aer-external-input-review-recovery-v1/artifact_bundle.json'), 'sha256': RECOVERY}
RECOVERY2_REF = {'path': str(ROOT/'artifacts/aer-external-input-review-recovery-v2/artifact_bundle.json'), 'sha256': 'c6f027c8dfbece57105f9ca608fabcb41a29f0b0f5f67a708071418d9c3925e5'}
PRIOR_AUDIT_REF = {'path': str(ROOT/'artifacts/aer-external-input-review-v1/artifact_bundle.json'), 'sha256': '1b1d29f26ba259781060f1d6225ced6d23a649299fda289066e0de533fa359fe'}
PROJECT = ['tools/aer_external_input_source.py', 'tools/aer_external_input_prepare.py', 'tools/aer_external_input_review.py',
    'docs/adaptive-etf-external-input-source.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'reports/aer-external-input-source.json', 'reports/aer-external-input-review.md']


def audit():
    s = CentralStore(); l = ledger(); before = l.status(); state = before['state']; old = read_json(PREP/'lane-before.json')['state']
    report = read_json(ROOT/'reports/aer-external-input-source.json'); pf = read_json(PREP/'preflight.json'); h = l.handoff(compact=True)
    for obj in [RECOVERY_REF, RECOVERY2_REF, PRIOR_AUDIT_REF]: verify_ref(obj, ROOT)
    assert before['sha256'] == report['handoff']['ledger_sha256'] and git('rev-parse', 'HEAD') == PARENT and not AUDIT.exists()
    assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    trial = state['trials'][TRIAL]; assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['attempts'][0]['status'] == 'completed'
    assert trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'][0] == report['evidence_ref']
    assert len(state['trials']) == len(old['trials'])+1
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    directions = deepcopy(old['directions']); directions[OLD_DIRECTION]['status'] = 'prior_mandate'
    assert {k: v for k, v in state['directions'].items() if k != DIRECTION} == directions
    assert state['directions'][DIRECTION]['status'] == 'converged_inconclusive'
    assert state['directions'][DIRECTION]['mechanism'] == old['directions'][OLD_DIRECTION]['mechanism'] and state['directions'][DIRECTION]['reopening']['evidence_refs']
    for key in ['rounds', 'last_round', 'confirmations', 'external_trials', 'legacy_decisions', 'history_complete', 'history_note']: assert state[key] == old[key]
    assert state['versions'][:-1] == old['versions'] and state['exposures'][:-1] == old['exposures'] and state['exposures'][-1]['trial_id'] == TRIAL
    m0 = l.mandate(old); m1 = l.mandate(state); restored = deepcopy(m1)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = m0[key]
    assert restored == m0 and m1['plan_allocation'] == {'engineering': 135, 'research': 23}
    for key, delta in {'trials': 1, 'attempts': 1, 'seconds': 0, 'data_calls': 0, 'storage_bytes': 128*1024**2}.items(): assert m1['budget'][key]-m0['budget'][key] == delta
    assert state['used']['trials']-old['used']['trials'] == state['used']['attempts']-old['used']['attempts'] == 1
    assert report['usage'] == trial['attempts'][0]['settled_usage'] and report['usage']['data_calls'] == 0
    assert report['usage']['seconds'] <= SECONDS and report['usage']['storage_bytes'] <= CAP
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert abs(state['used'][key]-old['used'][key]-report['usage'][key]) < 1e-6
    verified = {}; references = []
    def check(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes() == path.read_bytes(); verified[obj['sha256']] = path.stat().st_size
        references.append(obj['sha256'])
    for folder in [SOURCE, PREP]:
        manifest = read_json(s.resolve(file_hash(folder/'artifact_bundle.json')))['files']
        for name, obj in manifest.items(): check(folder/name, obj)
    proofs = read_json(SOURCE/'input-proofs.json')['references']
    oldmanifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in pf['sources'].items()}
    assert len(proofs) == 700 and sum(p['source'] == 'source157' for p in proofs) == 135
    for p in proofs:
        key = '150' if p['source'] == 'market150' else '157'
        assert oldmanifests[key][p['member']] == p['ref']; check(SOURCE/p['destination'], p['ref'])
    assert sum(p['source'] == 'market150' for p in proofs) == 565
    assert sum(p['ref']['byte_size'] for p in proofs if p['source'] == 'market150') == 193932447
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    assert file_hash(ROOT/'tools/aer_external_input_prepare.py') == file_hash(SOURCE/'aer_external_input_prepare.py')
    for i in range(2):
        search = read_json(PREP/f'search-{i}.json'); assert search['continuous']['ledger_sha256'] == BEFORE and not search['legacy']['results_truncated']
        assert len(search['legacy']['external_scan']['skipped_documents']) == 10
        for hit in search['continuous']['matches']: assert old['trials'][hit['trial_id']]['plan_hash'] == hit['plan_hash']
    market = read_json(SOURCE/'market-validation.json'); config = market['actual_relocated_config']
    def reverse(v):
        if isinstance(v, dict): return {k: reverse(x) for k, x in v.items()}
        if isinstance(v, list): return [reverse(x) for x in v]
        if isinstance(v, str):
            matches = [r['old'] for r in market['replacements'] if v == r['new']]
            return matches[0] if matches else v
        return v
    assert reverse(config) == pf['market']['actual_relocated_config']
    assert market['source_preflight']['execution_inputs_ready'] and market['snapshot_identity'] == pf['market']['snapshot_identity']
    assert market['carriers'] == 44 and market['formation_dates'] == 1222 and market['base_target_cells_equal'] == market['component_mask_cells_equal'] == 53768
    invocation = read_json(SOURCE/'market-invocation.json')
    assert invocation['actual_prepare_not_cached'] and invocation['function'] == 'market' and invocation['helper_ref'] == pf['code_refs']['tools/aer_safe_input_prepare.py']
    assert invocation['overrides'] == {'OUT': str(SOURCE), 'PREP': str(PREP)}
    targets = pd.read_parquet(SOURCE/'prepared-base-targets.parquet').set_index('formation_date')
    original = next(p for p in proofs if p['ref']['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    expected = pd.read_parquet(SOURCE/original['destination']).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), expected.sort_index(axis=1), check_exact=True, check_names=False)
    assert len(config['permission_receipts']) == 9
    for receipt in config['permission_receipts']:
        assert receipt['status'] == 'verified' and receipt['points'] <= 8000; check(Path(receipt['evidence_ref']['path']), receipt['evidence_ref'])
    quarter = pd.read_parquet(SOURCE/'original-quarter-input.parquet'); folder = SOURCE/'inputs/source157'
    articles = read_json(folder/'original-articles.json'); tables = read_json(folder/'original-tables.json'); calls = read_json(folder/'network-calls.json')['calls']
    registry = {f['field']: f for f in pf['field_registry']}; labels = {f: {} for f in FIELDS}; numeric = 0
    assert quarter.quarter.tolist() == QUARTERS and np.isfinite(quarter[FIELDS].to_numpy()).all()
    for a in articles:
        kind = a['kind']; q = a['quarter']; row = quarter.loc[quarter.quarter.eq(q)].iloc[0]; c = calls[a['index']]
        rawfile = folder/f"raw/{a['index']:03}/response.body"; headerfile = folder/f"raw/{a['index']:03}/headers.txt"
        text, _ = decode_html(rawfile.read_bytes(), c['content_type']); assert text == (rawfile.parent/'decoded.html').read_text(encoding='utf-8')
        assert file_hash(rawfile) == a['source_ref']['sha256'] == c['body_ref']['sha256'] == row[kind+'_original_sha256'] and row[kind+'_url'] == a['url'] == c['url']
        assert file_hash(headerfile) == c['headers_ref']['sha256'] and not a['first_vintage_certified'] and a['historical_available_at'] is None
        release = re.search(r'var\s+RELEASETIME\s*=\s*"([^"]+)"', text)[1]
        assert release == a['release_time'] and release[:10] == a['PubDate'] == a['url_date'] == re.search(r'<meta name="PubDate" content="([^"]+)"', text)[1]
        own = pd.Timestamp(release).tz_localize('Asia/Shanghai'); available = max(own, own.normalize()+pd.Timedelta(hours=20)).tz_convert('UTC')
        captured = pd.Timestamp(c['finished_at']).tz_convert('UTC'); assert c['finished_at'] == a['captured_at'] and pd.Timestamp(c['started_at']) <= captured
        modified_text = message_from_string(headerfile.read_text(encoding='utf-8')).get('Last-Modified'); assert modified_text == c['http_last_modified'] == a['http_last_modified']
        modified = pd.Timestamp(parsedate_to_datetime(modified_text)).tz_convert('UTC') if modified_text else pd.NaT
        version = max([available, captured]+([] if pd.isna(modified) else [modified]))
        for k, v in {'release_at': own.tz_convert('UTC'), 'available_at': available, 'captured_at': captured, 'http_last_modified': modified, 'version_available_at': version}.items():
            assert (pd.isna(v) and pd.isna(row[kind+'_'+k])) or row[kind+'_'+k] == v
        parser = Tables(); parser.feed(text)
        selected = [t for t in tables if t['article_index'] == a['index'] and not t['cumulative']]; assert len(selected) == 1
        table = selected[0]; rawrows = parser.tables[table['source_table_index']]['rows']; column = 3 if kind == 'bop' else 2
        assert '亿美元' in norm(rawrows[0][column]['text']) and len(rawrows) == len(table['rows'])+1
        for projected, raw in zip(table['rows'], rawrows[1:]):
            rn = int(norm(raw[1]['text'])); field = f'{kind}_r{rn:02}'; value = number(raw[column]['text'])
            assert rn == projected['row_number'] and value == Decimal(projected['values']['USD']['value']) and float(value) == row[field]
            assert norm(raw[0]['text']) == norm(projected['label']) == norm(registry[field]['labels_by_quarter'][q])
            labels[field][q] = projected['label']; numeric += 1
    assert numeric == quarter[FIELDS].size == 1890
    for field, observed in labels.items():
        entry = registry[field]; variants = sorted({re.sub(r'\s+', '', v) for v in observed.values()})
        assert entry['labels_by_quarter'] == observed and entry['normalized_labels'] == variants and sorted(observed) == QUARTERS
        assert entry['cross_period_semantics_qualified'] == (len(variants) == 1) == (field in QUALIFIED)
        assert (len(variants) > 1) == (field in AMBIGUOUS) and entry['unit'] == 'USD100million'
        assert entry['period_kind'] == ('single_quarter_flow' if field.startswith('bop') else 'quarter_end_position')
    assert len(QUALIFIED) == 84 and len(AMBIGUOUS) == 6
    for _, row in quarter.iterrows():
        for clock in ['available_at', 'version_available_at']: assert row[clock] == max(row['bop_'+clock], row['iip_'+clock])
    daily_counts = {}; boundary_counts = {}; max_age = 0
    for view, clock in [('page-publication', 'available_at'), ('captured-version', 'version_available_at')]:
        daily = pd.read_parquet(SOURCE/f'daily-{view}-input.parquet'); assert pd.DatetimeIndex(daily.formation_date).equals(targets.index)
        count = 0
        for _, day in daily.iterrows():
            cutoff = pd.Timestamp(day.formation_date+'T23:59:00', tz='Asia/Shanghai').tz_convert('UTC'); assert cutoff == day.cutoff and day['view'] == view
            visible = quarter.loc[quarter['bop_'+clock].le(cutoff) & quarter['iip_'+clock].le(cutoff)]
            if visible.empty:
                assert not day.usable and day.unavailable_reason == 'no_common_visible_quarter' and pd.isna(day.quarter)
                assert all(pd.isna(day[k]) for k in ['selected_available_at', 'bop_original_sha256', 'iip_original_sha256', 'bop_publication_age_days', 'iip_publication_age_days'])
                assert day[FIELDS].isna().all(); continue
            latest = visible.sort_values('quarter').iloc[-1]; assert day.quarter == latest.quarter and day.selected_available_at == latest[clock]
            ages = []
            for kind in ['bop', 'iip']:
                age = (cutoff.tz_convert('Asia/Shanghai').date()-latest[kind+'_release_at'].tz_convert('Asia/Shanghai').date()).days; ages.append(age)
                assert day[kind+'_publication_age_days'] == age and day[kind+'_original_sha256'] == latest[kind+'_original_sha256']
            assert day.usable == all(0 <= age <= 120 for age in ages)
            if day.usable:
                assert pd.isna(day.unavailable_reason); np.testing.assert_array_equal(day[FIELDS].to_numpy(dtype=float), latest[FIELDS].to_numpy(dtype=float)); count += len(FIELDS)
            else: assert day.unavailable_reason == 'stale_publication' and day[FIELDS].isna().all()
            max_age = max(max_age, *ages)
        daily_counts[view] = count
        probes = read_json(SOURCE/f'{view}-boundary-checks.json'); expected_probes = []
        events = pd.read_parquet(SOURCE/f'{view}-source-events.parquet')
        expected_events = quarter[[clock]].rename(columns={clock: 'event_clock'}).copy(); expected_events['quarter_index'] = np.arange(len(quarter))
        expected_events = expected_events.sort_values(['event_clock', 'quarter_index']); expected_events['selected_index'] = expected_events.quarter_index.cummax()
        pd.testing.assert_frame_equal(events, expected_events.reset_index(drop=True), check_exact=True)
        for _, row in quarter.iterrows():
            for kind in ['bop', 'iip']:
                for offset in [-1, 0]:
                    point = row[kind+'_'+clock]+pd.Timedelta(offset, unit='ns')
                    permitted = quarter.loc[quarter['bop_'+clock].le(point) & quarter['iip_'+clock].le(point)]
                    latest = None if permitted.empty else permitted.quarter.max()
                    past = events.loc[events.event_clock.le(point)]; actual = None if past.empty else quarter.iloc[int(past.iloc[-1].selected_index)].quarter
                    assert actual == latest
                    expected_probes.append({'source_kind': kind, 'source_quarter': row.quarter, 'offset_ns': offset, 'clock': point.isoformat(), 'selected_quarter': latest})
        assert probes == expected_probes and len(probes) == 84; boundary_counts[view] = len(probes)
    assert daily_counts == {'page-publication': 109980, 'captured-version': 0} and max_age == 96
    qualification = read_json(SOURCE/'input-qualification.json')
    assert qualification['source_ready_for_development'] and qualification['qualification_kind'] == 'conditional_retained_page_version_only_with_semantic_field_scope'
    assert qualification['raw_fields'] == FIELDS and qualification['qualified_semantic_fields'] == QUALIFIED and qualification['renamed_raw_only_fields'] == AMBIGUOUS
    assert qualification['qualified_daily_values'] == 1222*84 == 102648 and qualification['page_clock_usable_days'] == 1222 and qualification['captured_version_usable_days'] == 0
    for k in ['strict_historical_PIT_qualified', 'first_vintage_certified', 'deployment_allowed', 'candidate_designed', 'new_accounts']: assert not qualification[k]
    ytd = read_json(folder/'original-quarter-ytd-comparison.json'); current = read_json(folder/'current-version-comparison.json')
    assert len(ytd) == 1800 and sum(not c['passed'] for c in ytd) == 436
    assert len(current) == 861 and sum(not c['within_rounding'] for c in current) == 681
    recovery = oldmanifests['157']['inspection-recovery/json-roundtrip-failure.json']; failure = read_json(s.resolve(recovery['sha256']))
    assert oldmanifests['157']['inspection-recovery/inspect-before-json-normalization.py']['sha256'] == failure['driver_sha256']
    assert oldmanifests['157']['inspection-recovery/inspection-plan-v1.json']['sha256'] == failure['plan_sha256']
    recovery_manifest = read_json(s.resolve(RECOVERY))['files']; recovery_folder = ROOT/'artifacts/aer-external-input-review-recovery-v1'
    for name, obj in recovery_manifest.items(): check(recovery_folder/name, obj)
    audit_failure = read_json(s.resolve(recovery_manifest['failure.json']['sha256']))
    assert recovery_manifest['review-before-column-index.py']['sha256'] == audit_failure['driver_sha256'] and audit_failure['exit_code'] == 1
    for obj in [RECOVERY2_REF, PRIOR_AUDIT_REF]:
        for name, member in read_json(s.resolve(obj['sha256']))['files'].items(): check(Path(obj['path']).parent/name, member)
    closeout_failure = read_json(Path(RECOVERY2_REF['path']).parent/'failure.json')
    prior_manifest = read_json(s.resolve(PRIOR_AUDIT_REF['sha256']))['files']
    assert closeout_failure['driver_sha256'] == prior_manifest['project/tools/aer_external_input_review.py']['sha256']
    assert closeout_failure['ledger_sha256'] == before['sha256'] and closeout_failure['central_unchanged_verified']
    assert closeout_failure['prior_audit_ref'] == PRIOR_AUDIT_REF
    for name in PROJECT:
        text = (ROOT/name).read_bytes().decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    AUDIT.mkdir(); write_json(AUDIT/'lane-before.json', before)
    for name in PROJECT:
        dest = AUDIT/'project'/name; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes((ROOT/name).read_bytes())
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'],
        'member_refs_verified': len(references), 'unique_objects': len(verified), 'verified_bytes': sum(verified.values()),
        'restored_members': 700, 'market_members': 565, 'market_bytes': 193932447, 'base_target_cells_equal': 53768, 'mask_cells_equal_at_actual_prepare': 53768,
        'original_USD_values_equal': numeric, 'raw_fields': 90, 'stable_label_fields': 84, 'renamed_raw_only_fields': AMBIGUOUS,
        'raw_daily_values_equal': daily_counts, 'qualified_daily_values_equal': 102648, 'renamed_daily_raw_values': 7332,
        'boundary_checks': boundary_counts, 'page_clock_usable_days': 1222, 'captured_version_usable_days': 0, 'max_publication_age_days': max_age,
        'ytd_differences_preserved': 436, 'current_version_differences_preserved': 681, 'source157_JSON_failure_ref': recovery,
        'audit_column_collision_failure_ref': RECOVERY, 'audit_failure_preserved_and_repaired': True,
        'audit_reference_schema_failure_ref': RECOVERY2_REF, 'prior_numerical_audit_ref': PRIOR_AUDIT_REF,
        'all_previous_trials_preserved': True, 'single_budget_revision_and_attempt': True, 'provider_requests': 0,
        'science_exposure_confirmations_preserved': True, 'new_accounts': 0, 'first_vintage_certified': False,
        'temporary_cleanup': 'No temporary/test directory created; source/preparation originals are formal NAS evidence.'}
    write_json(AUDIT/'readback.json', proof); bundle = s.freeze_tree(AUDIT)
    for name, obj in read_json(s.resolve(bundle['sha256']))['files'].items(): check(AUDIT/name, obj)
    assert l.status() == before
    l.reflect({'trial_id': TRIAL, 'observed': 'Source158 NAS and independent raw/daily audit passed: 1890 original values, 109980 daily raw values and 102648 values in the 84 stable-label field scope; captured-version history has zero usable days.',
        'explanation': report['result']['explanation'], 'memory_application': report['result']['memory_application'],
        'failure_boundary': report['result']['failure_boundary']+' Independent audit initially used day.view and collided with a pandas Series method. After numerical checks passed, a sha256-only recovery reference failed the required path schema before central mutation. Both original drivers/errors and the first passed audit remain NAS archived; explicit column indexing and full references repair only verification/closeout.',
        'next_action': report['result']['next_action'], 'learning_refs': [bundle, RECOVERY_REF, RECOVERY2_REF, PRIOR_AUDIT_REF]})
    after = l.status(); a, b = deepcopy(before['state']), deepcopy(after['state'])
    for body in [a, b]: body['trials'][TRIAL].pop('reflection', None); body['trials'][TRIAL].pop('reflections', None)
    assert a == b
    final = {'review_ref': bundle, 'source_ref': report['evidence_ref'], 'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256'], 'readback': proof}), flush=True)


def post():
    s = CentralStore(); l = ledger(); r = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == r['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines(); assert set(changed) == set(PROJECT+[REPORT])
    manifest = read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == r
    h = l.handoff(compact=True); assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert not read_json(SOURCE/'input-qualification.json')['deployment_allowed']
    proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed, 'ledger_sha256': r['ledger_sha256'],
        'report_ref': obj, 'git_clean': True, 'project_hashes_match': True, 'handoff': h}
    write_json(POST/'post-commit.json', proof); bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'git_head': proof['git_head'], 'post_ref': bundle, 'ledger_sha256': r['ledger_sha256']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['audit', 'post'])
    {'audit': audit, 'post': post}[parser.parse_args().action]()
