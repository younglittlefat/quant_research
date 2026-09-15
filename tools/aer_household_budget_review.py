"""Independent NAS, target, account and statistical review of frozen A215."""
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
from aer_household_budget_development import ROOT, OUT as SOURCE, PREP, HISTORY, TEST, TRIAL, PARENT, CAP, SECONDS, ref, git

AUDIT = ROOT/'artifacts/aer-household-budget-review-v1'
POST = ROOT/'artifacts/aer-household-budget-post-v1'
REPORT = 'reports/aer-household-budget-review.json'
KEY = 'adaptive_etf_rotation/household-budget-development-165'
PROJECT = ['tools/aer_household_budget_provider.py', 'tools/aer_household_budget_development.py', 'tools/aer_household_budget_review.py',
    'tests/test_aer_household_budget.py', 'docs/adaptive-etf-household-budget-development.md', 'reports/aer-household-budget-development.json',
    'reports/aer-household-budget-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('A215 reported household expenditure/income allocation completed six native development accounts and 42 tables. '
    'Target activity, capital and required participation passed, but all four original power/MDE gates failed: power 4.55%-56.38% versus required 80%. '
    'Normal development annual return was -1.563%, below actual Base +0.624% and fixed-consumption control -0.921%. '
    'Full-period candidate returns remain unavailable; the economic hypothesis is inconclusive under the frozen development rule.')
INTERPRETATION = ('Normal mean consumption weight 8.575% versus fixed 6.952%, and government bond 38.646% versus fixed 48.070% and Base 66.893%. '
    'Cash, duration and realized exposures differ despite separate forecast variance caps. Consumption PnL -1503.62 yuan versus fixed -1029.21 yuan; '
    'bond PnL +1434.67 yuan versus fixed +1726.42 yuan. Lower volatility/drawdown does not offset return, Sharpe or power failure. '
    'The cost-only difference versus fixed is about +0.00266 percentage points annually, with fees/fills changed, and does not establish causal budget information. '
    'Twenty-day worst development active-return sums were -1.933% versus Base and -0.468% versus fixed; these are descriptive exposed paths.')
NEXT = (EXPLANATION+' Preserve the exact C/Y ratio, sign, clipping, fixed control, 20% sleeve, 63-session independent risk caps, '
    '159928/511260 carriers, 50000 yuan capital, lots, fees, timing and exposed sample. Do not tune these to rescue activity, power or returns. '
    'Source164 remains conditional on retained page versions; captured-version historical coverage is zero and first vintage/production opening depth are unproven. '
    'Keep H66 full 164-trial recall, 115 matches versus CLI cap 50, four original metadata gaps, ten external gaps, P0 cinema/P1 fund sales/P2 product-business source failures, '
    'R02/R10/R13 and A200/A209/A213/A214 failures, Source163/164 recovery errors and all previous budget charges/exposures. '
    'Next fresh central storage search and exact old definitions for a materially different economic mechanism. Complete all actual dependencies before design and '
    'register any bounded successor on the same ledger; do not rerun completed source restoration without specific new evidence. '
    'No threshold relaxation. At most two future confirmations, each at least 252 unoccurred trading days. No qualified replacement.')


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); report = read_json(ROOT/'reports/aer-household-budget-development.json'); result = report['result']
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not AUDIT.exists(); AUDIT.mkdir()
    refs = []; objects = {}; manifests = {}
    def raw(item):
        p = s.resolve(item['sha256']); assert file_hash(p) == item['sha256']
        if 'byte_size' in item: assert p.stat().st_size == item['byte_size']
        refs.append(item); objects[item['sha256']] = p.stat().st_size; return p.read_bytes()
    for folder, bundle in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (HISTORY, report['history_ref'])]:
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
    hr = read_json(ROOT/'reports/aer-household-consumption-review.json'); sr = read_json(ROOT/'reports/aer-household-input-review.json')
    assert s.get('history_review', hr['history_review_key']) == (hr['central_body'], hr['history_review_revision'])
    assert pf['source164_ref'] == inputs['source_ref'] == sr['source_ref'] and pf['source164_review_ref'] == sr['review_ref']
    assert pf['history66_review_ref'] == hr['review_ref'] and pf['history66_post']['git_head'] == PARENT
    for item in [pf['source164_review_ref'], pf['source164_post_ref'], pf['history66_review_ref'],
                 {'sha256': '342e3ae6ee05af438e24e59a5e7b4b3bb98c4895b7f6204be4abc9057e84c52e'}]:
        m = json.loads(raw(item))['files']
        for member in m.values(): raw(member)
    q = pf['source_qualification']; assert q['actual_provider_prepare_completed'] and q['captured_version_usable_days'] == 0
    assert q['report_periods'] == 22 and q['original_fields'] == 104 and q['base_target_cells_equal'] == 53768
    assert pf['carrier_selection']['consumption']['ts_code'] == '159928.SZ' and pf['carrier_selection']['bond']['ts_code'] == '511260.SH'
    assert len(pf['carrier_selection']['actual_codes']) == 44 and '512600.SH' not in pf['carrier_selection']['actual_codes']
    assert all(r['status'] == 'verified' and r['points'] <= 8000 for r in pf['actual_market_validation']['permission_receipts'])
    mapping = pf['config_relocation']
    def unrelocate(v):
        if isinstance(v, dict): return {k: unrelocate(x) for k, x in v.items()}
        if isinstance(v, list): return [unrelocate(x) for x in v]
        if isinstance(v, str) and v.startswith(mapping['destination_root']): return mapping['source_root']+v[len(mapping['destination_root']):]
        return v
    assert unrelocate(pf['providers']['deployed']['config']) == pf['actual_market_validation']['actual_relocated_config']
    for role in ['information', 'fixed_consumption']:
        config = deepcopy(pf['providers'][role]['config']); assert config.pop('role') == role
        for key in ['risk_returns_ref', 'observed_ref', 'household_report_ref']: config.pop(key)
        assert config == pf['providers']['deployed']['config']
    def frame(name): return pd.read_parquet(s.resolve(sm[name]['sha256']))
    base = frame('targets-deployed.parquet').set_index('trade_date'); assert base.shape == (609, 44)
    targets = {r: frame('targets-'+r+'.parquet').set_index('trade_date') for r in ['information', 'fixed_consumption']}
    receipts = {r: frame('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    original = {'sha256': 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225'}; raw(original)
    prior = pd.read_parquet(s.resolve(original['sha256'])).set_index('formation_date')
    pd.testing.assert_frame_equal(base, prior.reindex(index=base.index, columns=base.columns), check_names=False, check_exact=True)
    risk = frame('source164/inputs/market150/return-library44.parquet').set_index('trade_date')[base.columns]
    seen = frame('source164/inputs/market150/observed-components44.parquet').set_index('trade_date')[base.columns]
    reports = frame('source164/original-report-input.parquet'); daily_input = frame('source164/daily-page-publication-input.parquet').set_index('formation_date')
    captured = frame('source164/daily-captured-version-input.parquet'); assert len(captured) == 1222 and not captured.usable.any()
    assert len(reports) == reports.period.nunique() == 22 and (reports.available_at == reports.release_at).all()
    daily_checks = []; max_error = 0.
    for date in base.index:
        cutoff = (date.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)).tz_convert('UTC')
        visible = reports.loc[reports.available_at.le(cutoff)].sort_values('period'); assert len(visible)
        row = visible.iloc[-1]; source = daily_input.loc[date.strftime('%Y-%m-%d')]
        assert source.usable and row.period == source.period and cutoff == source.cutoff
        age = (cutoff.tz_convert('Asia/Shanghai').date()-row.release_at.tz_convert('Asia/Shanghai').date()).days
        assert 0 <= age <= 120 and age == source.publication_age_days
        income, spending = float(row.row_01_yuan), float(row.row_11_yuan)
        assert income == source.row_01_yuan and spending == source.row_11_yuan and income > 0 and spending >= 0
        fraction = min(1., spending/income); b = base.loc[date].to_numpy(float)
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        ready = bool(len(history) == 63 and np.isfinite(history.to_numpy()).all() and history.index.equals(observed.index)
            and not observed.isna().any().any() and observed[['159928.SZ', '511260.SH']].all().all())
        if ready: covariance = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_var = float(b@covariance@b)
        for role, p in [('information', fraction), ('fixed_consumption', .5)]:
            receipt = receipts[role].loc[date]
            assert receipt.source_available and receipt.source_period == row.period and receipt.period_basis == row.period_basis == source.period_basis
            assert row.period_basis == ('annual_with_self_consumption' if row.period.endswith('Q4') else 'YTD_without_self_consumption')
            assert pd.Timestamp(receipt.source_available_at) == row.available_at == source.selected_available_at <= cutoff
            assert receipt.reported_income_yuan == income and receipt.reported_spending_yuan == spending and abs(receipt[role+'_fraction']-p) < 1e-15
            assert receipt.primary_original_sha256 == row.primary_sha256 == source.primary_sha256
            assert receipt.clock_original_sha256 == row.clock_sha256 == source.clock_sha256 and receipt.publication_age_days == age
            assert bool(receipt.risk_ready) == ready and bool(receipt.base_fallback) == (not ready)
            expected = b.copy()
            if ready:
                expected *= .8; expected[base.columns.get_loc('159928.SZ')] += .2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1-p)
                variance = float(expected@covariance@expected)
                expected *= min(1., np.sqrt(max(0., base_var)/variance)) if variance > 1e-28 else 0.
                assert expected.min() >= -1e-12 and expected.sum() <= b.sum()+1e-10 and expected@covariance@expected <= base_var+1e-12
            error = float(np.abs(expected-targets[role].loc[date].to_numpy(float)).max()); max_error = max(max_error, error); assert error < 1e-12
        daily_checks.append({'date': str(date.date()), 'source_period': row.period, 'risk_ready': ready, 'consumption_fraction': fraction, 'publication_age_days': age})
    criteria = read_json(PREP/'mandate.json')['criteria']; assert criteria['minimum_weight_gap'] == .01 and criteria['minimum_interventions'] == 12
    activity = {}; flags = {}
    for role, comparison in [('deployed', base), ('fixed_consumption', targets['fixed_consumption'])]:
        gap = targets['information']-comparison; sampled = gap.iloc[::20].to_numpy()
        flags[role] = (np.abs(sampled-np.vstack([np.zeros((1, 44)), sampled[:-1]])).sum(axis=1) > .01) & (np.abs(sampled).sum(axis=1) > .01)
        item = {'interventions': int(flags[role].sum()), 'target_active_days': int((gap.abs().sum(axis=1) > .01).sum()),
            'maximum_l1_weight_gap': float(gap.abs().sum(axis=1).max()), 'target_interventions_passed': bool(flags[role].sum() >= 12)}
        assert all(v == result['target_activity'][role][k] for k, v in item.items()); activity[role] = item
    assert activity['deployed']['interventions'] == 26 and activity['fixed_consumption']['interventions'] == 18
    assert result['development_accounts'] == 6 and result['status'] == 'insufficient_effective_sample' and result['stop_stage'] == 'native_development'
    assert result['candidate_full_return'] is None and not result['full_candidate_replay_allowed'] and not result['deployment_qualified']
    assert result['execution_scenarios']['planned'] == {'normal': {'cost_multiple': 1., 'delay_sessions': 1}, 'cost': {'cost_multiple': 4., 'delay_sessions': 1}}
    accounts = read_json(SOURCE/'accounts.json'); audits = read_json(SOURCE/'native-audits.json'); tables = {}; validations = []; participation = {}
    assert len(accounts) == 6 and all(r['passed'] for r in result['required_sleeve_feasibility'].values())
    for key, account in accounts.items():
        account_id = account['account_id']; prefix = 'run/accounts/'+account_id+'/'
        obj = sm[prefix+'manifest.json']; assert obj['sha256'] == account['manifest_sha256']
        am = json.loads(raw(obj)); assert am['identity'] == account['identity'] and canonical_hash(am['identity']) == account_id
        assert len(am['tables']) == 7 and audits[key]['status'] == 'passed'; table = {}
        for name, spec in am['tables'].items():
            assert sm[prefix+spec['file']]['sha256'] == spec['sha256']
            data = pd.read_parquet(s.resolve(spec['sha256'])); assert len(data) == spec['rows'] and data.columns.tolist() == spec['columns']; table[name] = data
        tables[key] = table; daily = table['daily_equity'].set_index('trade_date'); holding = table['holding_ledger']; orders = table['order_ledger']
        role, variant = key.split(':'); cost = 1. if variant == 'normal' else 4.
        scenario = result['execution_scenarios']['completed_accounts'][key]
        assert scenario == {'account_id': account_id, 'cost_multiple': cost, 'delay_sessions': 1}
        pd.testing.assert_frame_equal(table['frozen_targets'].set_index('formation_date'), base if role == 'deployed' else targets[role], check_names=False, check_exact=True)
        if role != 'deployed': pd.testing.assert_frame_equal(table['formation_receipt'].set_index('formation_date'), receipts[role], check_exact=True)
        held = holding.groupby('trade_date').market_value_cny.sum().reindex(daily.index, fill_value=0.)
        closure = float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max()); assert closure < 1e-7
        wealth_error = abs(50000.*float((1+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1])); assert wealth_error < 1e-7
        observed_metrics = metrics(daily.daily_return.to_numpy())
        metric_error = max(abs(float(v)-float(report['development_metrics'][key][k])) for k, v in observed_metrics.items()); assert metric_error < 1e-12
        # Independent instrument cash-flow identity, without calling the research attribution helper.
        codes = sorted(set(holding.ts_code) | set(orders.ts_code)); pnl = pd.DataFrame(0., index=daily.index, columns=codes)
        actions = table['corporate_action_ledger']; ex = actions.loc[actions.phase.eq('ex_receivable')]
        for code in codes:
            mv = holding.loc[holding.ts_code.eq(code)].set_index('trade_date').market_value_cny.reindex(daily.index, fill_value=0.)
            trade = orders.loc[orders.ts_code.eq(code)]
            net = (trade.filled_shares*trade.execution_price+trade.commission_cny).groupby(trade.trade_date).sum().reindex(daily.index, fill_value=0.)
            div = ex.loc[ex.ts_code.eq(code)].groupby('trade_date').entitlement_cny.sum().reindex(daily.index, fill_value=0.)
            pnl[code] = mv-mv.shift(fill_value=0.)-net+div
        increments = daily.nav_cny-daily.nav_cny.shift(fill_value=50000.); pnl_error = float((pnl.sum(axis=1)-increments).abs().max()); assert pnl_error < 1e-7
        financial = report['development_review']['roles'][key]
        assert max(abs(float(pnl[c].sum())-financial['asset_pnl_cny'][c]) for c in codes) < 1e-7
        means = holding.groupby('ts_code').weight.sum()/len(daily)
        assert max(abs(v-financial['mean_asset_weights'][c]) for c, v in means.items()) < 1e-12
        assert abs(daily.commission_cny.sum()-financial['fees_cny']) < 1e-8 and int(orders.filled_shares.ne(0).sum()) == financial['filled_orders']
        for year, group in daily.groupby(daily.index.year): assert abs(float((1+group.daily_return).prod()-1)-financial['annual_regimes'][str(year)]) < 1e-12
        validations.append({'role': key, 'account_id': account_id, 'tables': 7, 'identity_verified': True, 'NAV_closure_error_cny': closure,
            'compound_NAV_error_cny': wealth_error, 'metric_error': metric_error, 'PnL_closure_error_cny': pnl_error,
            'mean_cash_weight': float(daily.cash_weight.mean()), 'opening_tradability_certified': audits[key]['capacity']['opening_tradability_certified']})
        if role == 'deployed': continue
        active = (~receipts[role].base_fallback).shift(1, fill_value=False).reindex(daily.index, fill_value=False); active_dates = active.index[active]; rows = []
        for code in ['159928.SZ', '511260.SH']:
            holdings = holding.loc[holding.trade_date.isin(active_dates) & holding.ts_code.eq(code) & holding.shares.gt(0) & holding.market_value_cny.gt(0)]
            buys = orders.loc[orders.trade_date.isin(active_dates) & orders.ts_code.eq(code) & orders.filled_shares.gt(0)]
            assert len(holdings) and len(buys), 'Required carrier only participated during Base fallback'
            reported = next(r for r in result['required_sleeve_participation'][key]['required_instruments'] if r['instrument'] == code)
            assert reported['target_days'] == int(targets[role][code].gt(0).sum()) and reported['passed']
            assert reported['buy_fills'] == len(orders.loc[orders.ts_code.eq(code) & orders.filled_shares.gt(0)])
            assert reported['holding_days'] == holding.loc[holding.ts_code.eq(code) & holding.shares.gt(0) & holding.market_value_cny.gt(0)].trade_date.nunique()
            rows.append({'instrument': code, 'nonfallback_holding_days': int(holdings.trade_date.nunique()), 'nonfallback_buy_fills': len(buys)})
        participation[key] = {'actual_delay_sessions': 1, 'nonfallback_execution_dates': int(active.sum()), 'required_instruments': rows}
    base_ref = {'sha256': '44e90ae1a5ef4196a22397a7de8f7832e157fbffd74b528895a22c41d8cff48e'}
    bm = json.loads(raw(base_ref))['files']; old_accounts = json.loads(raw(bm['accounts.json'])); parity = []
    for variant in ['normal', 'cost']:
        prior_id = old_accounts['2021-07-01_2023-12-29:'+variant]['account_id']; obj = bm['run/accounts/'+prior_id+'/daily_equity.parquet']
        path = AUDIT/('prior-base-'+variant+'.parquet'); path.write_bytes(raw(obj)); prior_daily = pd.read_parquet(path)
        current_daily = tables['deployed:'+variant]['daily_equity']
        assert prior_daily.item_id.unique().tolist() == [prior_id] and current_daily.item_id.unique().tolist() == [accounts['deployed:'+variant]['account_id']]
        pd.testing.assert_frame_equal(prior_daily.drop(columns='item_id'), current_daily.drop(columns='item_id'), check_exact=True)
        parity.append({'variant': variant, 'source_bundle': base_ref, 'daily_ref': obj, 'all_daily_columns_except_item_id_exact': True})
    power = []
    for key, gate in result['gates'].items():
        other, variant = key.split(':'); a = tables['information:'+variant]; b = tables[other+':'+variant]
        da = a['daily_equity'].set_index('trade_date'); db = b['daily_equity'].set_index('trade_date'); excess = da.daily_return-db.daily_return
        blocks = [float(excess.iloc[i:i+20].mean()*252) for i in range(0, len(excess)-19, 20)]
        se = float(np.std(blocks, ddof=1)/np.sqrt(len(blocks))); mde = float((norm.ppf(1-.05/4)+norm.ppf(.8))*se)
        probability = float(norm.cdf(.01/se-norm.ppf(1-.05/4))); frozen = gate['evidence']['power_planning']
        assert len(blocks) == frozen['block_count'] == 30
        assert abs(se-frozen['annualized_standard_error']) < 1e-12 and abs(mde-frozen['mde_at_80pct_power']) < 1e-12 and abs(probability-frozen['power_for_1pp']) < 1e-12
        fill_maps = [t['order_ledger'].groupby(['trade_date', 'ts_code']).filled_shares.sum().to_dict() for t in (a, b)]
        keys = set(fill_maps[0]) | set(fill_maps[1]); changed_dates = {d for d, c in keys if fill_maps[0].get((d, c), 0) != fill_maps[1].get((d, c), 0)}
        checkpoints = base.index[::20]; effective = 0
        for i, day in enumerate(checkpoints):
            end = checkpoints[i+1] if i+1 < len(checkpoints) else base.index[-1]+pd.Timedelta(days=1)
            effective += int(flags[other][i] and any(day < d < end for d in changed_dates))
        ev = gate['evidence']; assert effective == ev['effective_interventions']
        assert int(excess.abs().gt(criteria['minimum_active_return_gap']).sum()) == ev['active_days']
        assert float((da.nav_cny-db.nav_cny).abs().max()/50000.) == ev['maximum_equity_gap'] and float(excess.abs().max()) == ev['maximum_active_return_gap']
        assert ev['interventions'] == activity[other]['interventions'] and ev['maximum_weight_gap'] == activity[other]['maximum_l1_weight_gap']
        assert not gate['passed'] and probability < .8 and mde > .01
        assert {k for k, v in gate['checks'].items() if not v} == {'development_mde', 'development_power'}
        worst = excess.rolling(20).sum().dropna(); end = worst.idxmin(); start = excess.index[excess.index.get_loc(end)-19]
        recorded = report['development_review']['bad_windows'][key]
        assert recorded['start'] == str(start.date()) and recorded['end'] == str(end.date()) and abs(recorded['sum_daily_active_returns']-worst.loc[end]) < 1e-12
        power.append({'comparison': key, 'power_for_1pp': probability, 'MDE_at_80pct': mde, 'blocks': 30, 'effective_interventions': effective})
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == result
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items():
        expected = deepcopy(value)
        if expected['status'] in ['active', 'proposed', 'converged_positive']: expected['status'] = 'prior_mandate'
        assert state['directions'][key] == expected
    assert len(state['trials']) == len(old['trials'])+1 and state['versions'][:-1] == old['versions']
    assert state['rounds'] == {**old['rounds'], TRIAL: 215} and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1
    expected['budget']['storage_bytes'] += 256*1024**2; expected['plan_allocation']['research'] += 1
    expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']; assert l.mandate(state) == expected
    assert expected['plan_allocation'] == {'engineering': 140, 'research': 25}
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 0 and 0 < delta['seconds'] <= SECONDS
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    app = read_json(HISTORY/'history-application.json')
    assert len(app['queries']) == 10 and app['exact_documents'] == 5 and app['full_current_trials_scanned'] == 164
    assert app['continuous_matches'] == 115 and app['CLI_matches'] == 50 and app['additional_matches'] == 65
    assert app['raw_verified'] == 1 and app['unregistered_originals'] == 4 and app['external_missing_documents_per_query'] == 10
    proof = {'NAS_references_verified': len(refs), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()), 'copied_market_members': 565,
        'base_target_cells_equal': 26796, 'independent_target_cells_checked': 53592, 'maximum_target_error': max_error,
        'development_dates': 609, 'source_report_periods': len(set(r['source_period'] for r in daily_checks)),
        'risk_ready_days': sum(r['risk_ready'] for r in daily_checks), 'consumption_fraction_range': [min(r['consumption_fraction'] for r in daily_checks), max(r['consumption_fraction'] for r in daily_checks)],
        'maximum_source_age_days': max(r['publication_age_days'] for r in daily_checks), 'target_activity': activity,
        'native_accounts': validations, 'native_tables_read': 42, 'Base_normal_cost_parity': parity, 'nonfallback_required_participation': participation,
        'power_readback': power, 'development_metrics': report['development_metrics'], 'financial_interpretation': INTERPRETATION,
        'budget_delta': delta, 'preparation_seconds': inputs['preparation_seconds'], 'old_trials_preserved': len(old['trials']),
        'history_queries': 10, 'exact_documents': 5, 'continuous_matches': 115, 'CLI_cap': 50, 'metadata_original_gaps_preserved': 4,
        'external_search_gaps_preserved': 10, 'synthetic_tests': '3 passed in 1.33s; frozen code and test hashes bound',
        'strict_historical_PIT_qualified': False, 'captured_version_usable_days': 0, 'candidate_full_return': None,
        'temporary_cleanup': 'No temporary directory or browser created. Development stdout was truncated by the display budget; full result and report files independently read.', 'next_action': NEXT}
    write_json(AUDIT/'readback.json', proof); write_json(AUDIT/'daily-state-review.json', {'rows': daily_checks})
    write_json(AUDIT/'NAS-objects.json', {'references': refs, 'objects': objects}); write_json(AUDIT/'lane-before-audit.json', before)
    assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k not in ['development_metrics', 'next_action', 'native_accounts', 'nonfallback_required_participation', 'Base_normal_cost_parity', 'financial_interpretation']}, ensure_ascii=False), flush=True)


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
    source_report = read_json(ROOT/'reports/aer-household-budget-development.json')
    body = {'category': 'administrative_development_review', 'history_application': read_json(HISTORY/'history-application.json'),
        'history_ref': source_report['history_ref'], 'source_ref': source_report['evidence_ref'], 'review_ref': bundle,
        'outcome': source_report['result'], 'next_action': NEXT}
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, observed=EXPLANATION, explanation=EXPLANATION, next_action=NEXT,
        learning_refs=[bundle, source_report['history_ref']], independent_account_readback=ref(AUDIT/'readback.json'), financial_interpretation=INTERPRETATION)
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
    handoff = l.handoff(compact=True); assert handoff['lease'] is None and not handoff['pending_trials'] and handoff['next_round'] == 216
    write_json(POST/'validation.json', {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'],
        'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'lease': None, 'pending_trials': [], 'next_round': 216})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': git('rev-parse', 'HEAD'), 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
