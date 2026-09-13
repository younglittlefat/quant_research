"""Independent NAS, target, native account and power review for frozen A213."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import subprocess
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from aer_household_mix_development import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CAP, SECONDS, ref, git

AUDIT = ROOT/'artifacts/aer-household-mix-review-v1'
POST = ROOT/'artifacts/aer-household-mix-post-v1'
REPORT = 'reports/aer-household-mix-review.json'
KEY = 'adaptive_etf_rotation/household-bank-history-v58'
PROJECT = ['tools/aer_household_mix_history.py', 'tools/aer_household_mix_history_application.py', 'tools/aer_household_mix_provider.py',
    'tools/aer_household_mix_development.py', 'tools/aer_household_mix_review.py', 'tests/test_aer_household_mix.py',
    'docs/adaptive-etf-household-mix-development.md', 'reports/aer-household-mix-development.json',
    'reports/aer-household-mix-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('A213 borrower-sector bankallocation completed6nativeaccounts/42tables, passed activity andactualrequired participation but failedall4original80%power/1ppMDE gates. '
    'Normalannual information0.339% isbelowBase0.624%; fixedbank-0.195%; lower forecast/realizedvolatility orcost improvement doesnotqualify replacement. FullreturnsN/A. '
    'Do not tune householdsign,denominator,carrier,control,allocation,capital,lag,frequency,season orsample, or relabel this as A201repair. '
    'Preserve source150sixfield conditional readiness,38YTDrevision boundaries, householdmaturity gaps andhistory57/58 I27/H01/I95/I124/A201/A203/A206/A212 failures. '
    'Next freshcentral storage searches andexact original recall for a materially different economic mechanism; first verifyitsactual requiredfields/clocks andfullBase dependencies before formula andsame-ledger bounded registration. '
    'Do not reopen completed source restoration without specificnew evidence orreduce risk/fees/activity/power rules. Allhistoricalexposure andmax2futureconfirmations >=252unoccurred tradingdays remain. No qualified replacement.')


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); report = read_json(ROOT/'reports/aer-household-mix-development.json'); result = report['result']
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT
    if AUDIT.exists():
        assert {p.name for p in AUDIT.iterdir()} == {'review-before-prefix-reference-fix.py', 'prefix-reference-inspection-failure.json'}
        failure = read_json(AUDIT/'prefix-reference-inspection-failure.json')
        assert file_hash(AUDIT/'review-before-prefix-reference-fix.py') == failure['code_sha256']
        assert before['sha256'] == failure['ledger_unchanged_sha256']
    else: AUDIT.mkdir()
    refs = []; objects = {}; manifests = {}
    def raw(item):
        path = s.resolve(item['sha256']); assert file_hash(path) == item['sha256']
        if 'byte_size' in item: assert path.stat().st_size == item['byte_size']
        refs.append(item); objects[item['sha256']] = path.stat().st_size; return path.read_bytes()
    for folder, bundle in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (HISTORY, report['history_ref']),
            (ROOT/'artifacts/aer-history-v58-preparation', ref(ROOT/'artifacts/aer-history-v58-preparation/artifact_bundle.json'))]:
        m = json.loads(raw(bundle))['files']; manifests[folder.name] = m
        for name, item in m.items(): assert (folder/Path(name)).read_bytes() == raw(item)
    sm = manifests[SOURCE.name]; pf = read_json(PREP/'preflight.json'); inputs = read_json(PREP/'input-proofs.json')
    parent = json.loads(raw(inputs['source_ref']))['files']
    assert len(inputs['selection']) == 569 and len([n for n in inputs['selection'] if n.startswith('inputs/market148/')]) == 565
    for row in inputs['references']:
        assert parent[row['member']] == row['ref'] and sm[row['destination']]['sha256'] == row['ref']['sha256']
    for name, item in pf['code_refs'].items(): assert file_hash(ROOT/name) == item['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    assert pf['carrier_selection']['bank']['ts_code'] == '512700.SH' and pf['source_qualification']['actual_provider_prepare_completed']
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    base = frame('targets-deployed.parquet').set_index('trade_date'); assert base.shape == (609, 44)
    targets = {role: frame('targets-'+role+'.parquet').set_index('trade_date') for role in ['information', 'fixed_bank']}
    receipts = {role: frame('receipt-'+role+'.parquet').set_index('formation_date') for role in targets}
    original = pd.read_parquet(s.resolve('ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')).set_index('formation_date')
    pd.testing.assert_frame_equal(base, original.reindex(index=base.index, columns=base.columns), check_names=False, check_exact=True)
    risk = frame('source150/inputs/market148/return-library44.parquet').set_index('trade_date')[base.columns]
    seen = frame('source150/inputs/market148/observed-components44.parquet').set_index('trade_date')[base.columns]
    monthly = frame('source150/release_based_monthly_changes.parquet')
    daily_input = frame('source150/daily-common-loan-input.parquet').set_index('formation_date')
    published = monthly[['month', 'available_at', 'household_total', 'corporate_total', 'original_sha256', 'basis']].copy()
    published.available_at = published.available_at.dt.tz_localize('Asia/Shanghai').dt.tz_convert('UTC')
    left = pd.DataFrame({'date': base.index, 'cutoff': (base.index.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)).tz_convert('UTC')})
    selected = pd.merge_asof(left, published.sort_values('available_at'), left_on='cutoff', right_on='available_at', direction='backward')
    assert not selected.isna().any().any()
    daily_checks = []; max_error = 0.
    for row in selected.itertuples(index=False):
        date = row.date; b = base.loc[date].to_numpy(float); source = daily_input.loc[date.strftime('%Y-%m-%d')]
        assert row.month == source.month and row.household_total == source.household_total and row.corporate_total == source.corporate_total
        h, c = row.household_total, row.corporate_total; denominator = abs(h)+abs(c)
        fraction = ((h-c)/denominator+1)/2 if denominator else .5
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        ready = bool(len(history) == 63 and np.isfinite(history.to_numpy()).all() and history.index.equals(observed.index)
            and not observed.isna().any().any() and observed[['512700.SH', '511260.SH']].all().all())
        if ready: covariance = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_var = float(b@covariance@b)
        for role, p in [('information', fraction), ('fixed_bank', .5)]:
            receipt = receipts[role].loc[date]
            assert receipt.source_period == row.month and receipt.source_sha256 == row.original_sha256
            assert pd.Timestamp(receipt.source_available_at) == row.available_at <= row.cutoff
            assert receipt.household_total == h and receipt.corporate_total == c and abs(receipt[role+'_fraction']-p) < 1e-15
            assert receipt.source_basis == row.basis and bool(receipt.risk_ready) == ready and bool(receipt.base_fallback) == (not ready)
            expected = b.copy()
            if ready:
                expected *= .8; expected[base.columns.get_loc('512700.SH')] += .2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1-p)
                variance = float(expected@covariance@expected)
                expected *= min(1., np.sqrt(max(0., base_var)/variance)) if variance > 1e-28 else 0.
                assert expected.min() >= -1e-12 and expected.sum() <= b.sum()+1e-10 and expected@covariance@expected <= base_var+1e-12
            error = float(np.abs(expected-targets[role].loc[date].to_numpy(float)).max()); max_error = max(max_error, error); assert error < 1e-12
        daily_checks.append({'formation_date': str(date.date()), 'source_period': row.month, 'risk_ready': ready, 'bank_fraction': fraction})
    activity = {}; flags = {}
    for role, comparison in [('deployed', base), ('fixed_bank', targets['fixed_bank'])]:
        gap = targets['information']-comparison; sampled = gap.iloc[::20].to_numpy()
        flags[role] = (np.abs(sampled-np.vstack([np.zeros((1, 44)), sampled[:-1]])).sum(axis=1) > .01) & (np.abs(sampled).sum(axis=1) > .01)
        interventions = int(flags[role].sum()); days = int((gap.abs().sum(axis=1) > .01).sum())
        assert interventions == result['target_activity'][role]['interventions'] and days == result['target_activity'][role]['target_active_days']
        activity[role] = {'interventions': interventions, 'target_active_days': days}
    assert activity == {'deployed': {'interventions': 20, 'target_active_days': 426}, 'fixed_bank': {'interventions': 27, 'target_active_days': 546}}
    assert result['development_accounts'] == 6 and result['status'] == 'insufficient_effective_sample' and result['stop_stage'] == 'native_development'
    assert result['candidate_full_return'] is None and not result['full_candidate_replay_allowed']
    assert result['execution_scenarios']['planned'] == {'normal': {'cost_multiple': 1., 'delay_sessions': 1}, 'cost': {'cost_multiple': 4., 'delay_sessions': 1}}
    accounts = read_json(SOURCE/'accounts.json'); audits = read_json(SOURCE/'native-audits.json'); tables = {}; validations = []; participation = {}
    for key, account in accounts.items():
        account_id = account['account_id']; prefix = 'run/accounts/'+account_id+'/'
        obj = sm[prefix+'manifest.json']; assert obj['sha256'] == account['manifest_sha256']
        am = json.loads(raw(obj)); assert am['identity'] == account['identity'] and canonical_hash(am['identity']) == account_id
        assert len(am['tables']) == 7 and audits[key]['status'] == 'passed'
        table = {}
        for name, spec in am['tables'].items():
            assert sm[prefix+spec['file']]['sha256'] == spec['sha256']
            data = pd.read_parquet(s.resolve(spec['sha256'])); assert len(data) == spec['rows'] and data.columns.tolist() == spec['columns']; table[name] = data
        tables[key] = table; daily = table['daily_equity'].set_index('trade_date')
        held = table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index, fill_value=0.)
        closure = float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max()); assert closure < 1e-7
        wealth_error = abs(50000.*float((1+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1])); assert wealth_error < 1e-7
        observed_metrics = metrics(daily.daily_return.to_numpy())
        metric_error = max(abs(float(v)-float(report['development_metrics'][key][k])) for k, v in observed_metrics.items()); assert metric_error < 1e-12
        validations.append({'role': key, 'account_id': account_id, 'tables': 7, 'identity_verified': True,
            'NAV_closure_error_cny': closure, 'compound_NAV_error_cny': wealth_error, 'metric_error': metric_error,
            'mean_cash_weight': float(daily.cash_weight.mean()), 'opening_tradability_certified': audits[key]['capacity']['opening_tradability_certified']})
        if key.startswith('deployed:'): continue
        role, variant = key.split(':'); delay = result['execution_scenarios']['completed_accounts'][key]['delay_sessions']; assert delay == 1
        active = (~receipts[role].base_fallback).shift(delay, fill_value=False).reindex(daily.index, fill_value=False)
        active_dates = active.index[active]; rows = []
        for code in ['512700.SH', '511260.SH']:
            holding = table['holding_ledger']; order = table['order_ledger']
            holdings = holding.loc[holding.trade_date.isin(active_dates) & holding.ts_code.eq(code) & holding.shares.gt(0) & holding.market_value_cny.gt(0)]
            buys = order.loc[order.trade_date.isin(active_dates) & order.ts_code.eq(code) & order.filled_shares.gt(0)]
            assert len(holdings) and len(buys), 'Required carrier only participated during fallback'
            rows.append({'instrument': code, 'nonfallback_holding_days': int(holdings.trade_date.nunique()), 'nonfallback_buy_fills': len(buys)})
        participation[key] = {'actual_delay_sessions': delay, 'nonfallback_execution_dates': int(active.sum()), 'required_instruments': rows}
    # The market archive contains the Base targets, not its native tables; use the registered original Base account bundle.
    base_ref = ref(ROOT/'artifacts/aer-ready-base-v3/artifact_bundle.json')
    assert base_ref['sha256'] == '44e90ae1a5ef4196a22397a7de8f7832e157fbffd74b528895a22c41d8cff48e'
    base_manifest = json.loads(raw(base_ref))['files']; old_accounts = json.loads(raw(base_manifest['accounts.json'])); parity = []
    for variant in ['normal', 'cost']:
        prior_id = old_accounts['2021-07-01_2023-12-29:'+variant]['account_id']
        obj = base_manifest['run/accounts/'+prior_id+'/daily_equity.parquet']; data = raw(obj)
        path = AUDIT/('prior-base-'+variant+'.parquet'); path.write_bytes(data)
        prior_daily = pd.read_parquet(path); current_daily = tables['deployed:'+variant]['daily_equity']
        assert prior_daily.item_id.unique().tolist() == [prior_id]
        assert current_daily.item_id.unique().tolist() == [accounts['deployed:'+variant]['account_id']]
        pd.testing.assert_frame_equal(prior_daily.drop(columns='item_id'), current_daily.drop(columns='item_id'), check_exact=True)
        parity.append({'variant': variant, 'source_bundle': base_ref, 'daily_ref': obj, 'old_account_id': prior_id,
            'new_account_id': accounts['deployed:'+variant]['account_id'], 'all_daily_columns_except_item_id_exact': True})
    power = []
    for key, gate in result['gates'].items():
        other, variant = key.split(':'); a = tables['information:'+variant]; b = tables[other+':'+variant]
        excess = a['daily_equity'].set_index('trade_date').daily_return-b['daily_equity'].set_index('trade_date').daily_return
        blocks = [float(excess.iloc[i:i+20].mean()*252) for i in range(0, len(excess)-19, 20)]
        se = float(np.std(blocks, ddof=1)/np.sqrt(len(blocks)))
        mde = float((norm.ppf(1-.05/4)+norm.ppf(.8))*se); probability = float(norm.cdf(.01/se-norm.ppf(1-.05/4)))
        frozen = gate['evidence']['power_planning']; assert len(blocks) == frozen['block_count'] == 30
        assert abs(se-frozen['annualized_standard_error']) < 1e-12 and abs(mde-frozen['mde_at_80pct_power']) < 1e-12 and abs(probability-frozen['power_for_1pp']) < 1e-12
        # Independently aggregate per-date fills and count differing executions inside the frozen blocks.
        fill_maps = []
        for t in (a, b):
            values = t['order_ledger'].groupby(['trade_date', 'ts_code']).filled_shares.sum()
            fill_maps.append(values.to_dict())
        keys = set(fill_maps[0]) | set(fill_maps[1]); changed_dates = {day for day, code in keys if fill_maps[0].get((day, code), 0) != fill_maps[1].get((day, code), 0)}
        checkpoints = base.index[::20]; effective = 0
        for i, day in enumerate(checkpoints):
            end = checkpoints[i+1] if i+1 < len(checkpoints) else base.index[-1]+pd.Timedelta(days=1)
            effective += int(flags[other][i] and any(day < d < end for d in changed_dates))
        assert effective == gate['evidence']['effective_interventions']
        assert not gate['passed'] and probability < .8 and mde > .01
        power.append({'comparison': key, 'power_for_1pp': probability, 'MDE_at_80pct': mde, 'blocks': 30, 'effective_interventions': effective})
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == result
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1 and state['versions'][:-1] == old['versions']
    assert state['rounds'] == {**old['rounds'], TRIAL: 213} and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1
    expected['budget']['storage_bytes'] += 256*1024**2; expected['plan_allocation']['research'] += 1
    expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']; assert l.mandate(state) == expected
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 0 and 0 < delta['seconds'] <= SECONDS
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    app = read_json(HISTORY/'history-application.json'); assert len(app['queries']) == 8 and app['exact_document_references'] == 11 and app['continuous_trials'] == 4
    proof = {'NAS_references_verified': len(refs), 'unique_NAS_objects': len(objects), 'copied_market_members': 565,
        'base_target_cells_equal': 26796, 'independent_target_cells_checked': 53592, 'maximum_target_error': max_error,
        'development_dates': 609, 'source_report_periods': len(set(r['source_period'] for r in daily_checks)),
        'risk_ready_days': sum(r['risk_ready'] for r in daily_checks), 'target_activity': activity, 'native_accounts': validations,
        'native_tables_read': 42, 'Base_normal_cost_parity': parity,
        'nonfallback_required_participation': participation, 'power_readback': power, 'development_metrics': report['development_metrics'],
        'budget_delta': delta, 'preparation_seconds': inputs['preparation_seconds'], 'old_trials_preserved': len(old['trials']),
        'history_queries': 8, 'exact_document_references': 11, 'registered_old_original_documents': 0, 'continuous_trials_recalled': 4,
        'synthetic_tests': '3 passed in1.37s; frozen provider/test hashes bound', 'no_temporary_test_directory_created': True,
        'prior_Base_reference_inspection_failure_preserved': (AUDIT/'prefix-reference-inspection-failure.json').exists(),
        'candidate_full_return': None, 'next_action': NEXT}
    write_json(AUDIT/'readback.json', proof); write_json(AUDIT/'daily-state-review.json', {'rows': daily_checks})
    write_json(AUDIT/'NAS-objects.json', {'references': refs, 'objects': objects}); write_json(AUDIT/'lane-before-audit.json', before)
    assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k not in ['development_metrics', 'next_action', 'native_accounts', 'nonfallback_required_participation']}, ensure_ascii=False), flush=True)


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
    source_report = read_json(ROOT/'reports/aer-household-mix-development.json')
    body = {'category': 'administrative_history_review', 'history_application': read_json(HISTORY/'history-application.json'),
        'history_ref': source_report['history_ref'], 'A213_source_ref': source_report['evidence_ref'], 'review_ref': bundle,
        'outcome': source_report['result'], 'next_action': NEXT}
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    explanation = 'A2136nativeaccounts andrequirednonfallbackparticipation pass, butall4power/MDEgates fail (power6.95%-31.18%). Normalannual0.339% belowBase0.624%,despitelowerrisk; fixedbank-0.195%. FullreturnsN/A, no retuning.'
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, observed=explanation, explanation=explanation, next_action=NEXT,
        learning_refs=[bundle, source_report['history_ref']], independent_account_readback=ref(AUDIT/'readback.json'),
        financial_interpretation='Normal meanbankweight3.720% versusfixed7.719%,governmentbond60.404% versus51.600%; realizedallocation/cash/duration differ. Improvedfixedbank comparison doesnot isolate a causal borrower shock oroffset Base underperformance. Normalworse20day active sums -1.816%vsBase and-1.142%vsfixed. No fullnegativeperformanceclaim.')
    l.reflect(reflection); reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', []) and b['trials'][TRIAL]['reflections'][-1] == reflection
    assert b['next_action'] == NEXT and b['next_reason'] == explanation
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None); x.pop('next_reason', None)
    assert a == b
    l.decide({'mode': 'broad_search', 'reason': explanation, 'next_action': NEXT,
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
        'git_clean': True, 'project_hashes_match': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD'), 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
