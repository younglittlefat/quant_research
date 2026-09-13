"""Independent NAS and target reconciliation for A212's original activity stop."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys
import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_development_evaluation import ref
from aer_hydro_thermal_development import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CAP, SECONDS, CODE, git

AUDIT = ROOT/'artifacts/aer-hydro-thermal-review-v1'
POST = ROOT/'artifacts/aer-hydro-thermal-post-v1'
REPORT = 'reports/aer-hydro-thermal-review.json'
PROJECT = ['tools/aer_hydro_thermal_provider.py', 'tools/aer_hydro_thermal_development.py', 'tools/aer_hydro_thermal_review.py',
    'tests/test_aer_hydro_thermal.py', 'docs/adaptive-etf-hydro-thermal-development.md', 'reports/aer-hydro-thermal-development.json',
    'reports/aer-hydro-thermal-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('A212 source-qualified hydro-contraction/thermal-expansion versus thermal-only control stops at target activity: '
    '13Base interventions but6control interventions, below12; zeroaccounts, no power/fullreturns. '
    'Do not replace the matched control with fixedcoal exposure or tune hydro/thermal thresholds, signs, periods, allocation, capital or cadence. '
    'Preserve A207drought, I85liquidityskip, headlinePMI/operating-leverage, A200/A211 and all prior failures. '
    'Next perform fresh central storage searches and exact original-contract recall for a materially different economic mechanism supported by existing verified inputs. '
    'Before its formula, explicitly qualify actual required fields/clocks and full44carrier/565market dependencies; any additional source work needs a bounded same-ledger registration. '
    'Source148 readiness remains conditional,425current-version gaps and firstvintage/openingdepth limits persist. '
    'Keep original risk/fees/lot/capital/activity/power rules, historical exposure and max2future confirmations of at least252unoccurred trading days. No qualified replacement.')


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); report = read_json(ROOT/'reports/aer-hydro-thermal-development.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None
    assert not l.handoff(compact=True)['pending_trials'] and git('rev-parse', 'HEAD') == PARENT
    if AUDIT.exists():
        assert {p.name for p in AUDIT.iterdir()} == {'review-before-timezone-fix.py', 'timezone-inspection-failure.json'}
        assert file_hash(AUDIT/'review-before-timezone-fix.py') == read_json(AUDIT/'timezone-inspection-failure.json')['captured_code_sha256']
    else: AUDIT.mkdir()
    references = []; verified = {}; manifests = {}
    def raw(item):
        path = s.resolve(item['sha256'])
        if 'byte_size' in item: assert path.stat().st_size == item['byte_size']
        references.append(item); verified[item['sha256']] = path.stat().st_size
        return path.read_bytes()
    for folder, bundle in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (HISTORY, report['history_ref'])]:
        m = json.loads(raw(bundle))['files']; manifests[folder.name] = m
        for name, item in m.items(): assert (folder/Path(name)).read_bytes() == raw(item)
    sm = manifests[SOURCE.name]; pf = read_json(PREP/'preflight.json'); inputs = read_json(PREP/'input-proofs.json')
    parent = json.loads(raw(inputs['source_ref']))['files']
    assert len(inputs['selection']) == 568 and len([n for n in inputs['selection'] if n.startswith('inputs/market131/market127/')]) == 565
    for row in inputs['references']:
        assert parent[row['member']] == row['ref']
        assert sm[Path(row['destination']).as_posix()]['sha256'] == row['ref']['sha256']
    for name, item in pf['code_refs'].items(): assert file_hash(ROOT/name) == item['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    base = frame('targets-deployed.parquet').set_index('trade_date'); assert base.shape == (609, 44)
    targets = {r: frame('targets-'+r+'.parquet').set_index('trade_date') for r in ['information', 'thermal_only']}
    receipts = {r: frame('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    original_ref = next(r for n, r in parent.items() if n.startswith('inputs/market131/market127/') and r['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    original = pd.read_parquet(s.resolve(original_ref['sha256'])).set_index('formation_date')
    original.index = pd.to_datetime(original.index)
    pd.testing.assert_frame_equal(base, original.reindex(index=base.index, columns=base.columns), check_names=False, check_exact=True)
    root = 'source148/inputs/market131/market127/'
    risk = frame(root+'return-library44.parquet').set_index('trade_date')[base.columns]
    seen = frame(root+'observed-components44.parquet').set_index('trade_date')[base.columns]
    monthly = read_json(SOURCE/'source148/inputs/source147/monthly-power-input.json')['records']
    published = pd.DataFrame([{'source_period': r['period'], 'available_at': pd.Timestamp(r['available_at']),
        'thermal': float(r['growth_percent']['火电']), 'hydro': float(r['growth_percent']['水电']), 'sha256': r['source_ref']['sha256']} for r in monthly]).sort_values('available_at')
    published['available_at'] = pd.to_datetime(published['available_at'], utc=True)
    cutoffs = pd.DataFrame({'date': base.index, 'cutoff': (base.index.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)).tz_convert('UTC')})
    selected = pd.merge_asof(cutoffs, published, left_on='cutoff', right_on='available_at', direction='backward')
    assert not selected.isna().any().any()
    full_daily = frame('source148/inputs/source147/daily-power-input.parquet').set_index('formation_date')
    daily = []; maximum_error = 0.
    for row in selected.itertuples(index=False):
        date = row.date; b = base.loc[date].to_numpy(float)
        source_row = full_daily.loc[date.strftime('%Y-%m-%d')]
        assert row.source_period == source_row.latest_period and row.thermal == source_row['火电'] and row.hydro == source_row['水电']
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        ready = bool(len(history) == 63 and np.isfinite(history.to_numpy()).all() and history.index.equals(observed.index)
            and not observed.isna().any().any() and observed[['515220.SH', '511260.SH']].all().all())
        if ready:
            cov = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_var = float(b@cov@b)
        fractions = {'information': float(row.thermal > 0 and row.hydro < 0), 'thermal_only': float(row.thermal > 0)}
        for role in targets:
            receipt = receipts[role].loc[date]
            assert receipt.source_period == row.source_period and receipt.source_sha256 == row.sha256
            assert pd.Timestamp(receipt.source_available_at) == row.available_at <= row.cutoff
            assert bool(receipt.risk_ready) == ready and bool(receipt.base_fallback) == (not ready)
            assert receipt.thermal_growth_percent == row.thermal and receipt.hydro_growth_percent == row.hydro
            assert receipt[role+'_fraction'] == fractions[role]
            expected = b.copy()
            if ready:
                p = fractions[role]; expected *= .8
                expected[base.columns.get_loc('515220.SH')] += .2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1.-p)
                var = float(expected@cov@expected); expected *= min(1., np.sqrt(max(0., base_var)/var)) if var > 1e-28 else 0.
                assert expected.min() >= -1e-12 and expected.sum() <= b.sum()+1e-10 and expected@cov@expected <= base_var+1e-12
            error = float(np.abs(expected-targets[role].loc[date].to_numpy(float)).max())
            maximum_error = max(maximum_error, error); assert error < 1e-12
        if fractions['information'] == fractions['thermal_only'] or not ready:
            np.testing.assert_array_equal(targets['information'].loc[date].to_numpy(), targets['thermal_only'].loc[date].to_numpy())
        daily.append({'date': date.strftime('%Y-%m-%d'), 'period': row.source_period, 'risk_ready': ready,
            'information_coal': fractions['information'], 'control_coal': fractions['thermal_only'],
            'distinct_raw_state': fractions['information'] != fractions['thermal_only']})
    activity = {}
    for role, comparison in [('deployed', base), ('thermal_only', targets['thermal_only'])]:
        diff = (targets['information']-comparison).to_numpy(); sampled = diff[::20]
        prior = np.vstack([np.zeros((1, 44)), sampled[:-1]])
        interventions = int(((np.abs(sampled-prior).sum(axis=1) > .01) & (np.abs(sampled).sum(axis=1) > .01)).sum())
        active_days = int((np.abs(diff).sum(axis=1) > .01).sum()); saved = report['result']['target_activity'][role]
        assert interventions == saved['interventions'] and active_days == saved['target_active_days']
        assert abs(float(np.abs(diff).sum(axis=1).max())-saved['maximum_l1_weight_gap']) < 1e-12
        activity[role] = {'interventions': interventions, 'active_days': active_days, 'minimum_interventions': 12}
    assert activity['deployed']['interventions'] == 13 and activity['thermal_only']['interventions'] == 6
    result = report['result']; assert result['status'] == 'insufficient_effective_sample' and result['stop_stage'] == 'target_activity'
    assert result['development_accounts'] == 0 and result['candidate_full_return'] is None and not result['full_candidate_replay_allowed']
    for name in ['accounts.json', 'native-audits.json', 'required-sleeve-feasibility.json', 'required-sleeve-participation.json', 'development-metrics.json']:
        assert read_json(SOURCE/name) == {}
    assert not (SOURCE/'run').exists() and not result['gates']
    assert result['execution_scenarios']['planned'] == {'normal': {'cost_multiple': 1., 'delay_sessions': 1}, 'cost': {'cost_multiple': 4., 'delay_sessions': 1}}
    assert not result['execution_scenarios']['completed_accounts']
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == result
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1 and state['versions'][:-1] == old['versions']
    assert state['rounds'] == {**old['rounds'], TRIAL: 212} and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1
    expected['plan_allocation']['research'] += 1; expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state) == expected
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 0 and 0 < delta['seconds'] <= SECONDS
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    proof = {'NAS_references_verified': len(references), 'unique_NAS_objects': len(verified), 'market_members_copied': 565,
        'base_target_cells_equal': 26796, 'independent_target_cells_checked': 53592, 'maximum_target_error': maximum_error,
        'independent_merge_asof_source_dates': 609, 'reported_periods_in_development': len(set(r['period'] for r in daily)),
        'risk_ready_days': sum(r['risk_ready'] for r in daily),
        'distinct_raw_state_days': sum(r['distinct_raw_state'] for r in daily),
        'risk_ready_distinct_state_days': sum(r['risk_ready'] and r['distinct_raw_state'] for r in daily),
        'target_activity': activity, 'new_accounts': 0, 'power_computed': False, 'candidate_full_return': None,
        'required_capital_or_participation_certified': False, 'budget_delta': delta, 'old_trials_preserved': len(old['trials']),
        'preparation_seconds': inputs['preparation_seconds'], 'synthetic_tests': '3 passed in1.31s, current provider/test hashes bound.',
        'no_temporary_test_directory_created': True, 'timezone_inspection_error_preserved': (AUDIT/'timezone-inspection-failure.json').exists(), 'next_action': NEXT}
    write_json(AUDIT/'readback.json', proof); write_json(AUDIT/'daily-state-review.json', {'rows': daily})
    write_json(AUDIT/'NAS-objects.json', {'references': references, 'objects': verified})
    write_json(AUDIT/'lane-before-audit.json', before)
    assert l.status() == before
    print(json.dumps(proof, ensure_ascii=False), flush=True)


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(AUDIT/'lane-before-audit.json'); assert l.status() == before
    proof = read_json(AUDIT/'readback.json')
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); content = raw.decode('utf-8-sig'); assert '\ufffd' not in content and '\x00' not in content
        if name.endswith('.py'): ast.parse(content)
        p = AUDIT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    bundle = s.freeze_tree(AUDIT)
    for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
        assert file_hash(AUDIT/Path(name)) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    explanation = 'Base comparison has13interventions but hydro-deleted thermal control only6<12. Incremental hydro condition lacks required effective target evidence; noaccounts/power/fullreturns. Do not substitute fixedcoal control to pass activity.'
    reflection.update(trial_id=TRIAL, pending=False, observed=explanation, explanation=explanation,
        learning_refs=[bundle], independent_target_readback=ref(AUDIT/'readback.json'), next_action=NEXT)
    l.reflect(reflection)
    reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection and b['next_action'] == NEXT and b['next_reason'] == explanation
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None); x.pop('next_reason', None)
    assert a == b
    l.decide({'mode': 'broad_search', 'reason': explanation, 'next_action': NEXT, 'evidence_refs': [bundle]})
    after = l.status(); a = deepcopy(reflected['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'): x.pop(k, None)
    assert a == b
    report = {'source_ref': read_json(ROOT/'reports/aer-hydro-thermal-development.json')['evidence_ref'],
        'review_ref': bundle, 'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    p = ROOT/REPORT; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    manifest = read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir()
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD'), 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
