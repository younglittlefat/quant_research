"""Read back Source155 NAS inputs, daily clocks, ledger invariants and Git identity."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import json
import subprocess

import numpy as np
import pandas as pd
from aer_safe_input_source import ROOT, OUT as SOURCE, PREP, TRIAL, DIRECTION, OLD_DIRECTION, PARENT, CODE, FIELDS, MONTHS, CAP, SECONDS, ledger, git, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

AUDIT = ROOT/'artifacts/aer-safe-input-review-v1'
POST = ROOT/'artifacts/aer-safe-input-post-v1'
REPORT = 'reports/aer-safe-input-review.json'
PROJECT = ['tools/aer_safe_input_source.py', 'tools/aer_safe_input_prepare.py', 'tools/aer_safe_input_review.py',
           'docs/adaptive-etf-safe-input-source.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
           'reports/aer-safe-input-source.json', 'reports/aer-safe-input-review.md']


def audit():
    s = CentralStore(); l = ledger(); before = l.status(); state = before['state']; old = read_json(PREP/'lane-before.json')['state']
    report = read_json(ROOT/'reports/aer-safe-input-source.json'); pf = read_json(PREP/'preflight.json'); h = l.handoff(compact=True)
    assert before['sha256'] == report['handoff']['ledger_sha256'] and git('rev-parse', 'HEAD') == PARENT and not AUDIT.exists()
    assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    trial = state['trials'][TRIAL]; assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['attempts'][0]['status'] == 'completed'
    assert trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'][0] == report['evidence_ref']
    assert len(state['trials']) == len(old['trials'])+1
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    directions = deepcopy(old['directions']); directions[OLD_DIRECTION]['status'] = 'prior_mandate'
    assert {k: v for k, v in state['directions'].items() if k != DIRECTION} == directions
    assert state['directions'][DIRECTION]['status'] == 'converged_inconclusive'
    assert state['directions'][DIRECTION]['mechanism'] == old['directions'][OLD_DIRECTION]['mechanism']
    assert state['directions'][DIRECTION]['reopening']['evidence_refs']
    for key in ['rounds', 'last_round', 'confirmations', 'external_trials', 'legacy_decisions', 'history_complete', 'history_note']: assert state[key] == old[key]
    assert state['versions'][:-1] == old['versions'] and state['exposures'][:-1] == old['exposures'] and state['exposures'][-1]['trial_id'] == TRIAL
    m0 = l.mandate(old); m1 = l.mandate(state); restored = deepcopy(m1)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = m0[key]
    assert restored == m0 and m1['plan_allocation'] == {'engineering': 132, 'research': 23}
    for key, delta in {'trials': 1, 'attempts': 1, 'seconds': 0, 'data_calls': 0, 'storage_bytes': 256*1024**2}.items(): assert m1['budget'][key]-m0['budget'][key] == delta
    assert state['used']['trials']-old['used']['trials'] == state['used']['attempts']-old['used']['attempts'] == 1
    assert report['usage'] == trial['attempts'][0]['settled_usage'] and report['usage']['data_calls'] == 0
    assert report['usage']['seconds'] <= SECONDS and report['usage']['storage_bytes'] <= CAP
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert abs(state['used'][key]-old['used'][key]-report['usage'][key]) < 1e-6
    AUDIT.mkdir(); write_json(AUDIT/'lane-before.json', before); verified = {}; references = []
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
    for p in proofs:
        key = '150' if p['source'] == 'market150' else '154'
        assert oldmanifests[key][p['member']] == p['ref']; check(SOURCE/p['destination'], p['ref'])
    assert sum(p['source'] == 'market150' for p in proofs) == 565
    assert sum(p['ref']['byte_size'] for p in proofs if p['source'] == 'market150') == 193932447
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    assert file_hash(ROOT/'tools/aer_safe_input_prepare.py') == file_hash(SOURCE/'aer_safe_input_prepare.py')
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
    targets = pd.read_parquet(SOURCE/'prepared-base-targets.parquet').set_index('formation_date')
    original = next(p for p in proofs if p['ref']['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    expected = pd.read_parquet(SOURCE/original['destination']).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), expected.sort_index(axis=1), check_exact=True, check_names=False)
    for receipt in config['permission_receipts']:
        assert receipt['status'] == 'verified' and receipt['points'] <= 8000; check(Path(receipt['evidence_ref']['path']), receipt['evidence_ref'])
    monthly = pd.read_parquet(SOURCE/'common-monthly-input.parquet'); common = read_json(SOURCE/'inputs/source154/common-field-inventory.json')['records']
    assert monthly.month.tolist() == MONTHS and len(common) == 67
    for i, row in enumerate(common):
        assert monthly.iloc[i].original_sha256 == row['original_ref']['sha256']
        for field in FIELDS: assert monthly.iloc[i][field] == float(row['fields'][field]['printed_value'])
        own = pd.Timestamp(row['reported_publication_time']).tz_localize('Asia/Shanghai')
        assert monthly.iloc[i].available_at == max(own, own.normalize()+pd.Timedelta(hours=20)).tz_convert('UTC')
        stamps = [monthly.iloc[i][k] for k in ['available_at', 'captured_at', 'http_last_modified'] if not pd.isna(monthly.iloc[i][k])]
        assert monthly.iloc[i].version_available_at == max(stamps)
    daily = pd.read_parquet(SOURCE/'daily-page-publication-input.parquet')
    conservative = pd.read_parquet(SOURCE/'daily-captured-version-input.parquet')
    assert pd.DatetimeIndex(daily.formation_date).equals(targets.index) and daily.formation_date.equals(conservative.formation_date)
    assert daily.usable.all() and daily[FIELDS].notna().all().all() and not conservative.usable.any()
    assert conservative[FIELDS].isna().all().all() and conservative.month.isna().all() and conservative.unavailable_reason.eq('no_visible_report').all()
    for _, day in daily.iterrows():
        cutoff = pd.Timestamp(day.formation_date+'T23:59:00', tz='Asia/Shanghai').tz_convert('UTC'); assert cutoff == day.cutoff
        eligible = monthly.loc[monthly.available_at.le(cutoff)]; latest = eligible.iloc[-1]
        assert day.month == latest.month and day.original_sha256 == latest.original_sha256 and day.selected_available_at == latest.available_at
        age = (cutoff.tz_convert('Asia/Shanghai').date()-latest.release_at.tz_convert('Asia/Shanghai').date()).days
        assert day.publication_age_days == age and 0 <= age <= 62
        np.testing.assert_array_equal(day[FIELDS].to_numpy(dtype=float), latest[FIELDS].to_numpy(dtype=float))
        assert not monthly.version_available_at.le(cutoff).any()
    assert daily.iloc[-1].month == '2026-05' and not daily.month.isin(['2026-06', '2026-07']).any()
    q = read_json(SOURCE/'input-qualification.json')
    assert q['source_ready_for_development'] and q['qualification_kind'] == 'conditional_retained_page_version_only'
    assert not q['strict_historical_PIT_qualified'] and not q['first_vintage_certified'] and not q['deployment_allowed'] and not q['candidate_designed']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        dest = AUDIT/'project'/name; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'],
        'member_refs_verified': len(references), 'unique_objects': len(verified), 'verified_bytes': sum(verified.values()),
        'market_members': 565, 'market_bytes': 193932447, 'base_target_cells_equal': 53768, 'mask_cells_equal_at_actual_prepare': 53768,
        'original_values_equal': 536, 'daily_values_equal': 9776, 'page_clock_usable_days': 1222, 'captured_version_usable_days': 0,
        'all_previous_trials_preserved': True, 'single_budget_revision_and_attempt': True, 'provider_requests': 0,
        'science_exposure_confirmations_preserved': True, 'new_accounts': 0, 'first_vintage_certified': False,
        'temporary_cleanup': 'No temporary/test directory created; source/preparation originals are formal NAS evidence.'}
    write_json(AUDIT/'readback.json', proof); bundle = s.freeze_tree(AUDIT)
    for name, obj in read_json(s.resolve(bundle['sha256']))['files'].items(): check(AUDIT/name, obj)
    assert l.status() == before
    l.reflect({'trial_id': TRIAL, 'observed': 'Source155 NAS readback and independent full daily input audit passed; conditional page clocks cover1222days while actual captured-version clocks coverzero historicaldays.',
        'explanation': report['result']['explanation'], 'memory_application': report['result']['memory_application'],
        'failure_boundary': report['result']['failure_boundary'], 'next_action': report['result']['next_action'], 'learning_refs': [bundle]})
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
    proof = {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT, 'changed_files': changed, 'ledger_sha256': r['ledger_sha256'],
        'report_ref': obj, 'git_clean': True, 'project_hashes_match': True, 'handoff': h}
    write_json(POST/'post-commit.json', proof); bundle = s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256'])) == proof
    print(json.dumps({'git_head': proof['git_head'], 'post_ref': bundle, 'ledger_sha256': r['ledger_sha256']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['audit', 'post'])
    {'audit': audit, 'post': post}[parser.parse_args().action]()
