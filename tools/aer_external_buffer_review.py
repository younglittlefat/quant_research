"""Independent NAS, publication-clock, target and ledger review for A214."""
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
from aer_external_buffer_development import ROOT, OUT as SOURCE, PREP, HISTORY, FRESH, TEST, TRIAL, PARENT, CAP, SECONDS, ref, git

AUDIT = ROOT/'artifacts/aer-external-buffer-review-v1'
POST = ROOT/'artifacts/aer-external-buffer-post-v1'
REPORT = 'reports/aer-external-buffer-review.json'
KEY = 'adaptive_etf_rotation/external-bank-buffer-development-159'
PROJECT = ['tools/aer_external_buffer_provider.py', 'tools/aer_external_buffer_development.py', 'tools/aer_external_buffer_review.py',
    'tests/test_aer_external_buffer.py', 'docs/adaptive-etf-external-buffer-development.md',
    'reports/aer-external-buffer-development.json', 'reports/aer-external-buffer-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('A214 external deposit asset/funding liability stock buffer has24targetinterventions versusactualBase butonly10versusfixedbank, belowtheoriginal12minimum. '
    'The unchanged evaluator stoppedbeforecapital screening, nativeaccounts,returns orpower. Zeroaccounts; fullcandidateN/A. This isinsufficienttargetactivity, nota measurednegative returnorfailedpowerresult.')
NEXT = (EXPLANATION+' PreserveA214exactA/(A+L),20%allocation,independent63sessionBase-riskcaps,all44carriers and609exposeddevelopmentdays. '
    'Do notretune sign,denominator,ratio,carrier,control,capital,frequency,agecap,riskwindow orsample toforceactivity. '
    'Source15884stablefields remainconditionallyready withsix renameddebt exclusions; capturedversionhistory0, firstvintageandproductionequivalenceunproven. '
    'KeepH64northbound21same-riskvariantfailures,H04twofailedpowercontrasts,A203/A206/A213twelvefailedpowercontrasts,R08/H17/H18limitations,33metadataoriginalgaps and10externalscopegaps. '
    'Next freshcentral storage search andexactolddefinitions for a materiallydifferent economicmechanism; verifyallactualrequiredfields,clocks andfullBase dependencies beforeformula orsame-ledgerboundedregistration. '
    'No completed-source restoration rerun withoutspecificnew evidence; no activity,power,risk,fees orconfirmationthreshold changes. '
    'Historicalexposure,max2futureconfirmations each>=252unoccurredtradingdays andalloldbudgetcharges remain. Noqualifiedreplacement.')


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); report = read_json(ROOT/'reports/aer-external-buffer-development.json'); result = report['result']
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not AUDIT.exists(); AUDIT.mkdir()
    refs = []; objects = {}; manifests = {}
    def raw(item):
        path = s.resolve(item['sha256']); assert file_hash(path) == item['sha256']
        if 'byte_size' in item: assert path.stat().st_size == item['byte_size']
        refs.append(item); objects[item['sha256']] = path.stat().st_size; return path.read_bytes()
    for folder, bundle in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']),
            (HISTORY, report['history_ref']), (FRESH, report['fresh_history_ref'])]:
        m = json.loads(raw(bundle))['files']; manifests[folder.name] = m
        for name, item in m.items(): assert (folder/Path(name)).read_bytes() == raw(item)
    sm = manifests[SOURCE.name]; pf = read_json(PREP/'preflight.json'); inputs = read_json(PREP/'input-proofs.json')
    parent = json.loads(raw(inputs['source_ref']))['files']
    assert len(inputs['selection']) == 569 and len([n for n in inputs['selection'] if n.startswith('inputs/market150/')]) == 565
    for row in inputs['references']:
        assert parent[row['member']] == row['ref'] and sm[row['destination']]['sha256'] == row['ref']['sha256']
    for name, item in pf['code_refs'].items(): assert file_hash(ROOT/name) == item['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    test = read_json(TEST/'test-receipt.json'); assert test['returncode'] == 0 and test['synthetic_only'] and not test['temporary_directory_created']
    for name, sha in test['code_hashes'].items(): assert sha == pf['code_refs'][name]['sha256']
    assert '3 passed' in (TEST/'stdout.txt').read_text(encoding='utf-8-sig')
    source_record = read_json(ROOT/'reports/aer-external-input-review.json'); history_record = read_json(ROOT/'reports/aer-external-portfolio-review.json')
    assert s.get('history_review', 'adaptive_etf_rotation/external-portfolio-and-funding-history-v64') == (history_record['central_body'], history_record['history_review_revision'])
    for item in [pf['source158_review_ref'], pf['source158_post_ref'], pf['history64_review_ref']]:
        manifest = json.loads(raw(item))['files']
        # Verify every archived review member, including all preserved failure receipts.
        for member in manifest.values(): raw(member)
    assert pf['source158_ref'] == source_record['source_ref'] == inputs['source_ref']
    assert pf['source158_review_ref'] == source_record['review_ref']
    assert pf['source_qualification']['captured_version_usable_days'] == 0
    assert {'iip_r18', 'iip_r45'} <= set(pf['source_qualification']['qualified_semantic_fields'])
    for i in range(2):
        hit = read_json(FRESH/f'{i}-search.json'); assert hit['continuous']['ledger_sha256'] == read_json(PREP/'lane-before.json')['sha256']
        assert not hit['legacy']['results_truncated'] and len(hit['legacy']['external_scan']['skipped_documents']) == 10
    carriers = pf['carrier_selection']; assert carriers == json.loads(raw(pf['prior_carrier_ref']))['carrier_selection']
    assert carriers['bank'] == min(carriers['all_prequalified_banks'], key=lambda r: (r['list_date'], r['ts_code']))
    assert carriers['bank']['ts_code'] == '512700.SH' and carriers['bond']['ts_code'] == '511260.SH'
    mapping = pf['config_relocation']
    def unrelocate(v):
        if isinstance(v, dict): return {k: unrelocate(x) for k, x in v.items()}
        if isinstance(v, list): return [unrelocate(x) for x in v]
        if isinstance(v, str) and v.startswith(mapping['destination_root']): return mapping['source_root']+v[len(mapping['destination_root']):]
        return v
    assert unrelocate(pf['providers']['deployed']['config']) == pf['actual_market_validation']['actual_relocated_config']
    for role in ['information', 'fixed_bank']:
        config = deepcopy(pf['providers'][role]['config']); assert config.pop('role') == role
        for key in ['risk_returns_ref', 'observed_ref', 'external_quarter_ref']: config.pop(key)
        assert config == pf['providers']['deployed']['config']
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    base = frame('targets-deployed.parquet').set_index('trade_date'); assert base.shape == (609, 44)
    targets = {role: frame('targets-'+role+'.parquet').set_index('trade_date') for role in ['information', 'fixed_bank']}
    receipts = {role: frame('receipt-'+role+'.parquet').set_index('formation_date') for role in targets}
    original_ref = {'sha256': 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225'}; raw(original_ref)
    original = pd.read_parquet(s.resolve(original_ref['sha256'])).set_index('formation_date')
    pd.testing.assert_frame_equal(base, original.reindex(index=base.index, columns=base.columns), check_names=False, check_exact=True)
    risk = frame('source158/inputs/market150/return-library44.parquet').set_index('trade_date')[base.columns]
    seen = frame('source158/inputs/market150/observed-components44.parquet').set_index('trade_date')[base.columns]
    quarters = frame('source158/original-quarter-input.parquet')
    daily_input = frame('source158/daily-page-publication-input.parquet').set_index('formation_date')
    captured = frame('source158/daily-captured-version-input.parquet'); assert not captured.usable.any()
    assert len(quarters) == 21 and quarters.quarter.nunique() == 21
    assert (quarters.available_at == quarters[['bop_available_at', 'iip_available_at']].max(axis=1)).all()
    daily_checks = []; max_error = 0.
    for date in base.index:
        cutoff = (date.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)).tz_convert('UTC')
        visible = quarters.loc[quarters.bop_available_at.le(cutoff) & quarters.iip_available_at.le(cutoff)].sort_values('quarter')
        assert len(visible); q = visible.iloc[-1]; source = daily_input.loc[date.strftime('%Y-%m-%d')]
        assert source.usable and q.quarter == source.quarter and cutoff == source.cutoff
        ages = {k: (cutoff.tz_convert('Asia/Shanghai').date()-q[k+'_release_at'].tz_convert('Asia/Shanghai').date()).days for k in ['bop', 'iip']}
        assert all(0 <= age <= 120 for age in ages.values())
        a, debt = float(q.iip_r18), float(q.iip_r45)
        assert a == source.iip_r18 and debt == source.iip_r45 and a > 0 and debt > 0
        fraction = a/(a+debt); b = base.loc[date].to_numpy(float)
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        ready = bool(len(history) == 63 and np.isfinite(history.to_numpy()).all() and history.index.equals(observed.index)
            and not observed.isna().any().any() and observed[['512700.SH', '511260.SH']].all().all())
        if ready: covariance = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_var = float(b@covariance@b)
        for role, p in [('information', fraction), ('fixed_bank', .5)]:
            receipt = receipts[role].loc[date]
            assert receipt.source_period == q.quarter and receipt.source_available
            assert pd.Timestamp(receipt.source_available_at) == q.available_at == source.selected_available_at <= cutoff
            assert receipt.deposit_assets == a and receipt.deposit_liabilities == debt and abs(receipt[role+'_fraction']-p) < 1e-15
            for k in ['bop', 'iip']:
                assert receipt[k+'_original_sha256'] == q[k+'_original_sha256'] == source[k+'_original_sha256']
                assert receipt[k+'_publication_age_days'] == ages[k] == source[k+'_publication_age_days']
            assert bool(receipt.risk_ready) == ready and bool(receipt.base_fallback) == (not ready)
            expected = b.copy()
            if ready:
                expected *= .8; expected[base.columns.get_loc('512700.SH')] += .2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1-p)
                variance = float(expected@covariance@expected)
                expected *= min(1., np.sqrt(max(0., base_var)/variance)) if variance > 1e-28 else 0.
                assert expected.min() >= -1e-12 and expected.sum() <= b.sum()+1e-10 and expected@covariance@expected <= base_var+1e-12
            error = float(np.abs(expected-targets[role].loc[date].to_numpy(float)).max()); max_error = max(max_error, error); assert error < 1e-12
        daily_checks.append({'formation_date': str(date.date()), 'source_period': q.quarter, 'risk_ready': ready, 'bank_fraction': fraction, 'publication_ages': ages})
    criteria = read_json(PREP/'mandate.json')['criteria']; assert criteria['minimum_weight_gap'] == .01 and criteria['minimum_interventions'] == 12
    activity = {}; checkpoints = []
    for role, comparison in [('deployed', base), ('fixed_bank', targets['fixed_bank'])]:
        gap = targets['information']-comparison; sampled = gap.iloc[::20].to_numpy()
        delta_l1 = np.abs(sampled-np.vstack([np.zeros((1, 44)), sampled[:-1]])).sum(axis=1); gap_l1 = np.abs(sampled).sum(axis=1)
        flags = (delta_l1 > .01) & (gap_l1 > .01)
        item = {'interventions': int(flags.sum()), 'target_active_days': int((gap.abs().sum(axis=1) > .01).sum()),
            'maximum_l1_weight_gap': float(gap.abs().sum(axis=1).max()), 'target_interventions_passed': bool(flags.sum() >= 12)}
        assert all(value == result['target_activity'][role][key] for key, value in item.items()); activity[role] = item
        checkpoints += [{'comparison': role, 'date': str(date.date()), 'changed_l1': float(change), 'gap_l1': float(level), 'counted': bool(flag)}
            for date, change, level, flag in zip(gap.index[::20], delta_l1, gap_l1, flags)]
    assert activity['deployed']['interventions'] == 24 and activity['fixed_bank']['interventions'] == 10
    assert result['development_accounts'] == 0 and result['status'] == 'insufficient_effective_sample' and result['stop_stage'] == 'target_activity'
    assert result['candidate_full_return'] is None and not result['full_candidate_replay_allowed'] and not result['deployment_qualified']
    assert not result['gates'] and not result['required_sleeve_feasibility'] and not result['required_sleeve_participation']
    assert not report['development_metrics'] and report['development_review']['account_attribution'].startswith('Not computed: necessary target activity')
    for name in ['accounts.json', 'native-audits.json', 'required-sleeve-feasibility.json', 'required-sleeve-participation.json', 'development-metrics.json']:
        assert read_json(SOURCE/name) == {}
    assert not (SOURCE/'run').exists() and not any(name.startswith('run/accounts/') for name in sm)
    assert not result['execution_scenarios']['completed_accounts']
    assert result['execution_scenarios']['planned'] == {'normal': {'cost_multiple': 1., 'delay_sessions': 1}, 'cost': {'cost_multiple': 4., 'delay_sessions': 1}}
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == result
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1 and state['versions'][:-1] == old['versions']
    assert state['rounds'] == {**old['rounds'], TRIAL: 214} and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1
    expected['budget']['storage_bytes'] += 256*1024**2; expected['plan_allocation']['research'] += 1
    expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']; assert l.mandate(state) == expected
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 0 and 0 < delta['seconds'] <= SECONDS
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    assert l.mandate(state)['plan_allocation'] == {'engineering': 135, 'research': 24}
    app = read_json(HISTORY/'history-application.json')
    assert len(app['queries']) == 20 and app['exact_metadata_reads'] == 37 and app['continuous_trials'] == 27
    assert app['H04_power_failures'] == 2 and app['A203_A206_A213_power_failures'] == 12 and app['northbound_variant_comparisons'] == 21
    assert app['missing_original_metadata_identities'] == 33 and app['additional_H04_originals_recovered'] == 2
    proof = {'NAS_references_verified': len(refs), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()), 'copied_market_members': 565,
        'base_target_cells_equal': 26796, 'independent_target_cells_checked': 53592, 'maximum_target_error': max_error,
        'development_dates': 609, 'source_report_periods': len(set(r['source_period'] for r in daily_checks)),
        'risk_ready_days': sum(r['risk_ready'] for r in daily_checks), 'bank_fraction_range': [min(r['bank_fraction'] for r in daily_checks), max(r['bank_fraction'] for r in daily_checks)],
        'maximum_source_age_days': max(max(r['publication_ages'].values()) for r in daily_checks), 'target_activity': activity,
        'native_accounts': 0, 'native_tables': 0, 'power_contrasts_computed': 0, 'development_returns_computed': False,
        'budget_delta': delta, 'preparation_seconds': inputs['preparation_seconds'], 'old_trials_preserved': len(old['trials']),
        'history_queries': 20, 'fresh_queries': 2, 'exact_metadata_reads': 37, 'registered_H04_originals': 2, 'continuous_trials_recalled': 27,
        'old_power_failures_preserved': 14, 'old_northbound_variant_failures_preserved': 21, 'metadata_original_gaps_preserved': 33, 'external_search_gaps_preserved': 10,
        'synthetic_tests': '3 passed in1.26s; frozen provider/test hashes bound', 'no_temporary_test_directory_created': True,
        'strict_historical_PIT_qualified': False, 'captured_version_usable_days': 0,
        'candidate_full_return': None, 'next_action': NEXT}
    write_json(AUDIT/'readback.json', proof); write_json(AUDIT/'daily-state-review.json', {'rows': daily_checks})
    write_json(AUDIT/'target-checkpoints.json', {'rows': checkpoints}); write_json(AUDIT/'NAS-objects.json', {'references': refs, 'objects': objects})
    write_json(AUDIT/'lane-before-audit.json', before); assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k != 'next_action'}, ensure_ascii=False), flush=True)


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(AUDIT/'lane-before-audit.json'); assert l.status() == before; proof = read_json(AUDIT/'readback.json')
    for name in PROJECT:
        data = (ROOT/name).read_bytes(); content = data.decode('utf-8-sig'); assert '\ufffd' not in content and '\x00' not in content
        if name.endswith('.py'): ast.parse(content)
        path = AUDIT/'project'/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    bundle = s.freeze_tree(AUDIT)
    for name, item in read_json(s.resolve(bundle['sha256']))['files'].items():
        assert file_hash(AUDIT/Path(name)) == item['sha256'] and s.resolve(item['sha256']).stat().st_size == item['byte_size']
    source_report = read_json(ROOT/'reports/aer-external-buffer-development.json')
    body = {'category': 'administrative_development_review', 'history_application': read_json(HISTORY/'history-application.json'),
        'history_ref': source_report['history_ref'], 'fresh_history_ref': source_report['fresh_history_ref'], 'source_ref': source_report['evidence_ref'],
        'review_ref': bundle, 'outcome': source_report['result'], 'next_action': NEXT}
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, observed=EXPLANATION, explanation=EXPLANATION, next_action=NEXT,
        learning_refs=[bundle, source_report['history_ref'], source_report['fresh_history_ref']], independent_target_readback=ref(AUDIT/'readback.json'),
        financial_interpretation='Onlytargetdifferenceswereevaluated:24interventionsvsBase,10vsfixedbank. Noorders,NAV,fees,returnsorpowerexistforA214. The externalbalance-sheet hypothesis remainsinconclusive,notprovenunprofitable. Repeatedquarterstocksdonotcreateindependentdailyobservations.')
    l.reflect(reflection); reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', []) and b['trials'][TRIAL]['reflections'][-1] == reflection
    assert b['next_action'] == NEXT and b['next_reason'] == EXPLANATION
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None); x.pop('next_reason', None)
    assert a == b
    l.decide({'mode': 'broad_search', 'reason': EXPLANATION, 'next_action': NEXT,
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle, source_report['history_ref']]})
    after = l.status(); a = deepcopy(reflected['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ('mode', 'next_reason', 'next_action', 'resume_condition', 'notifications'): x.pop(k, None)
    assert a == b
    report = {'source_ref': source_report['evidence_ref'], 'review_ref': bundle, 'history_ref': source_report['history_ref'],
        'history_review_key': KEY, 'history_review_revision': revision, 'central_body': body,
        'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    path = ROOT/REPORT; write_json(path, report); obj = s.stage_object(path); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    assert s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    manifest = read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'],
        'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'lease': None, 'pending_trials': []})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD'), 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
