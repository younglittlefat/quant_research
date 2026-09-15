"""Verify source79 and A206 actual NAS evidence; preserve all previous failures."""
from bisect import bisect_right
from copy import deepcopy
from pathlib import Path
import argparse
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import norm

from aer_development_evaluation import ref
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT/'artifacts/aer-fed-reserve-development-v1'
OUT = ROOT/'artifacts/aer-fed-reserve-review-v1'
TRIAL = 'AER-FED-RESERVE-DEVELOPMENT-80'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-fed-vintage-input.md', 'tools/aer_fed_vintage_input.py', 'reports/aer-fed-vintage-input.json',
    'docs/adaptive-etf-fed-reserve-development.md', 'tools/aer_fed_reserve_provider.py', 'tools/aer_fed_reserve_development.py',
    'tests/test_aer_fed_reserve.py', 'reports/aer-fed-reserve-development.json', 'reports/aer-fed-reserve-review.md', 'tools/aer_fed_reserve_review.py']


def independent_targets(store, manifest):
    def input_frame(folder, name):
        bundle = read_json(store.resolve(file_hash(ROOT/'artifacts'/folder/'artifact_bundle.json')))
        return pd.read_parquet(store.resolve(bundle['files'][name]['sha256']))
    def recorded(name): return pd.read_parquet(store.resolve(manifest[name]['sha256']))
    base = recorded('targets-deployed.parquet').set_index('trade_date')
    risk = input_frame('aer-ready-base-v3', 'legacy-return-library.parquet').set_index('trade_date')[base.columns]
    seen = input_frame('aer-day-night-data-v1', 'observed_components.parquet').set_index('trade_date')[base.columns]
    releases = input_frame('aer-fed-vintage-input-v1', 'release-based-input.parquet').sort_values('available_at')
    clocks = releases.available_at.tolist(); assert clocks == sorted(set(clocks)) and len(clocks) == 288
    assert not releases.explicit_release_date.eq('2025-01-02').any()
    daily_inputs = input_frame('aer-fed-vintage-input-v1', 'daily-known-input.parquet')
    values = [c for c in releases if any(c.endswith('_'+s) for s in ['weekly_average', 'published_week_change', 'published_year_change', 'wednesday_stock'])]
    assert len(daily_inputs) == 1222 and len(values) == 36
    for row in daily_inputs.itertuples():
        index = bisect_right(clocks, row.cutoff)-1; selected = releases.iloc[index]
        assert index >= 0 and selected.source_sha256 == row.source_sha256 and selected.available_at == row.available_at
        assert selected.explicit_release_date == row.explicit_release_date and 0 <= row.source_age_days <= 21
        for column in values: assert getattr(row, column) == selected[column]
    targets = {r: recorded('targets-'+r+'.parquet').set_index('trade_date') for r in ['information', 'fixed_us']}
    receipts = {r: recorded('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    assert len(base) == 609
    columns = ['reserve_balances_weekly_average', 'reserve_balances_published_week_change',
        'reserve_balances_published_year_change', 'reserve_balances_wednesday_stock']
    previous = None; max_error = 0.; eligible_days = 0; sources = set(); refreshes = []
    for date in base.index:
        cutoff = date+pd.Timedelta(hours=23, minutes=59); index = bisect_right(clocks, cutoff)-1
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        latest = releases.iloc[index] if index >= 0 else None
        eligible = (len(history) == 63 and np.isfinite(history.to_numpy()).all() and observed.index.equals(history.index)
            and not observed.isna().any().any() and observed[['513500.SH', '511260.SH']].all().all() and index >= 0
            and clocks[index] >= cutoff-pd.Timedelta(days=21) and np.isfinite(latest[columns].to_numpy(float)).all())
        b = base.loc[date].to_numpy(float)
        if not eligible: previous = None
        else:
            eligible_days += 1; changed = previous != latest.source_sha256; previous = latest.source_sha256
            sources.add(latest.explicit_release_date)
            if changed: refreshes.append(str(date.date()))
            covariance = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_variance = float(b@covariance@b)
        for role in targets:
            rec = receipts[role].loc[date]; assert bool(rec.warmup_base_fallback) == (not eligible)
            if not eligible:
                expected = b; assert not rec.source_changed
            else:
                assert bool(rec.source_changed) == changed and rec.source_release_date == latest.explicit_release_date
                assert rec.source_report_date == latest.report_date and rec.source_sha256 == latest.source_sha256
                assert rec.source_available_at == latest.available_at and rec.source_available_at <= cutoff
                assert rec.published_reserve_week_change_million_usd == latest.reserve_balances_published_week_change
                assert rec.reported_reserve_average_million_usd == latest.reserve_balances_weekly_average
                fraction = float(latest.reserve_balances_published_week_change > 0) if role == 'information' else .5
                expected = b*.8
                expected[base.columns.get_loc('513500.SH')] += .2*b.sum()*fraction
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1.-fraction)
                variance = float(expected@covariance@expected)
                scale = min(1., np.sqrt(max(0., base_variance)/variance)) if variance > 1e-28 else 0.
                expected *= scale
            error = float(np.max(np.abs(expected-targets[role].loc[date].to_numpy(float)))); max_error = max(max_error, error)
            assert error < 1e-12
    return {'formation_dates': len(base), 'roles_checked': 2, 'eligible_days': eligible_days,
        'source_releases_consumed': len(sources), 'information_read_dates': refreshes, 'maximum_target_difference': max_error,
        'full_source_daily_prefixes_checked': len(daily_inputs), 'full_source_original_fields_checked': len(values),
        'method': 'Independent bisect publication selection and numpy covariance; complete source prefixes and frozen development formula; no account replay.',
        'future_information_used': False}, receipts


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    before = ledger.status(); handoff = ledger.handoff(compact=True)
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-reserve-development.json')['handoff']['ledger_sha256']
    assert handoff['new_trials'] == 80 and handoff['next_round'] == 207
    assert handoff['lease'] is None and not handoff['pending_trials'] and not OUT.exists()
    manifests = {}; verified = []
    for name in ['aer-fed-vintage-preparation-v1', 'aer-fed-vintage-input-v1', 'aer-history-v30',
            'aer-fed-reserve-preparation-v1', 'aer-fed-reserve-development-v1']:
        parent = ROOT/'artifacts'/name; manifest = read_json(store.resolve(file_hash(parent/'artifact_bundle.json')))
        for member, obj in manifest['files'].items():
            assert file_hash(parent/member) == obj['sha256'] and store.resolve(obj['sha256']).read_bytes() == (parent/member).read_bytes()
        manifests[name] = manifest; verified.append({'bundle': name, 'ref': ref(parent/'artifact_bundle.json'),
            'members': len(manifest['files']), 'nas_bytes_readback_passed': True})
        print(json.dumps({'verified_bundle': name, 'members': len(manifest['files'])}), flush=True)
    source = read_json(ROOT/'artifacts/aer-fed-vintage-input-v1/review.json')
    assert source['source_ready_for_development'] and source['observed']['source78_conflicts_retained'] == 81
    assert source['observed']['max_abs_unexplained_gap_million_usd'] == 1 and not source['first_vintage_certified']
    history = ROOT/'artifacts/aer-history-v30'
    for i in range(9):
        result = read_json(history/f'{i:02}-search.json')['result']; scan = result['legacy']['external_scan']
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209 and len(scan['skipped_documents']) == 10
        assert not result['legacy']['results_truncated']
    exact = read_json(history/'exact-review.json')['legacy_objects']
    assert len(exact) == 5 and sum(x['original_status'].startswith('Actual NAS') for x in exact) == 1
    for i, row in enumerate(exact):
        doc = read_json(history/f'exact-{i:02}-metadata.json')
        assert store.legacy_document(doc['run_id'], doc['logical_name']) == doc
        assert file_hash(history/row['saved_file']) == row['saved_file_sha256']
    manifest = manifests['aer-fed-reserve-development-v1']['files']
    target_checks, receipts = independent_targets(store, manifest)
    result = read_json(ROOT/'reports/aer-fed-reserve-development.json'); accounts = read_json(INPUT/'accounts.json')
    audits = read_json(INPUT/'native-audits.json'); design = read_json(INPUT/'design.json')
    assert design['plan']['required_instruments'] == {r: ['513500.SH', '511260.SH'] for r in ['information', 'fixed_us']}
    tables = {}; validations = []; participation = {}; cash = {}
    for role, account in accounts.items():
        account_id = account['account_id']; prefix = 'run/accounts/'+account_id+'/'
        obj = manifest[prefix+'manifest.json']; assert obj['sha256'] == account['manifest_sha256']
        am = read_json(store.resolve(obj['sha256']))
        assert am['identity'] == account['identity'] and canonical_hash(am['identity']) == account_id
        assert len(am['tables']) == 7 and audits[role]['status'] == 'passed'
        table = {}
        for name, spec in am['tables'].items():
            assert spec['sha256'] == manifest[prefix+spec['file']]['sha256']
            frame = pd.read_parquet(store.resolve(spec['sha256']))
            assert len(frame) == spec['rows'] and frame.columns.tolist() == spec['columns']; table[name] = frame
        tables[role] = table; daily = table['daily_equity'].set_index('trade_date')
        held = table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index, fill_value=0.)
        error = float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max()); assert error < 1e-7
        observed = metrics(daily.daily_return.to_numpy())
        metric_error = max(abs(float(v)-float(result['development_metrics'][role][k])) for k, v in observed.items()); assert metric_error < 1e-12
        wealth_error = abs(50000.*float((1.+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1])); assert wealth_error < 1e-7
        cash[role] = float(daily.cash_weight.mean())
        validations.append({'role': role, 'account_id': account_id, 'nas_tables_read': 7, 'identity_verified': True,
            'metric_max_difference': metric_error, 'accounting_max_error_cny': error, 'compounded_nav_error_cny': wealth_error,
            'opening_tradability_certified': audits[role]['capacity']['opening_tradability_certified']})
        if role.startswith('deployed:'): continue
        name = role.split(':')[0]; receipt = receipts[name]
        active = (~receipt.warmup_base_fallback).shift(1, fill_value=False).reindex(daily.index, fill_value=False)
        active_dates = active.index[active]; rows = []
        for code in design['plan']['required_instruments'][name]:
            holdings = table['holding_ledger']; orders = table['order_ledger']
            selected = holdings.loc[holdings.trade_date.isin(active_dates)&holdings.ts_code.eq(code)&holdings.shares.gt(0)&holdings.market_value_cny.gt(0)]
            buys = orders.loc[orders.trade_date.isin(active_dates)&orders.ts_code.eq(code)&orders.filled_shares.gt(0)]
            assert len(selected) > 0 and len(buys) > 0, 'Required instrument only participated during Base fallback'
            rows.append({'instrument': code, 'holding_days_on_mechanism_execution_dates': int(selected.trade_date.nunique()),
                'buy_fills_on_mechanism_execution_dates': len(buys), 'passed': True})
        participation[role] = {'mechanism_execution_dates': int(active.sum()), 'instruments': rows,
            'scope': 'T+1 actual whole-portfolio holdings; no hypothetical separated basket or new account replay.'}
    prior = ROOT/'artifacts/aer-ready-base-v3'; prior_refs = read_json(prior/'accounts.json')
    prior_manifest = read_json(store.resolve(file_hash(prior/'artifact_bundle.json'))); parity = []
    for variant in ['normal', 'cost']:
        old_id = prior_refs['2021-07-01_2023-12-29:'+variant]['account_id']
        old_obj = prior_manifest['files']['run/accounts/'+old_id+'/daily_equity.parquet']
        a = pd.read_parquet(store.resolve(old_obj['sha256'])); b = tables['deployed:'+variant]['daily_equity']
        current_id = accounts['deployed:'+variant]['account_id']
        assert a.item_id.unique().tolist() == [old_id] and b.item_id.unique().tolist() == [current_id]
        pd.testing.assert_frame_equal(a.drop(columns='item_id'), b.drop(columns='item_id'), check_exact=True)
        parity.append({'variant': variant, 'old_account_id': old_id, 'current_account_id': current_id,
            'only_excluded_identifier': 'item_id', 'all_other_daily_columns_exactly_equal': True})
    power = []
    for key, gate in result['result']['gates'].items():
        other, variant = key.split(':')
        a = tables['information:'+variant]['daily_equity'].set_index('trade_date').daily_return
        b = tables[other+':'+variant]['daily_equity'].set_index('trade_date').daily_return
        block_means = [float((a-b).iloc[i:i+20].mean()*252) for i in range(0, len(a)-19, 20)]
        se = float(np.std(block_means, ddof=1)/np.sqrt(len(block_means)))
        mde = float((norm.ppf(1-.05/4)+norm.ppf(.8))*se); p = float(norm.cdf(.01/se-norm.ppf(1-.05/4)))
        frozen = gate['evidence']['power_planning']
        assert len(block_means) == frozen['block_count'] == 30
        assert abs(mde-frozen['mde_at_80pct_power']) < 1e-12 and abs(p-frozen['power_for_1pp']) < 1e-12
        assert gate['passed'] is False and p < .8 and mde > .01
        power.append({'comparison': key, 'power': p, 'mde': mde, 'independent_block_readback_passed': True})
    assert len(validations) == 6 and len(power) == 4 and not result['result']['full_candidate_replay_allowed']
    old = read_json(ROOT/'artifacts/aer-fed-vintage-preparation-v1/lane-before.json')['state']
    for key, value in old['trials'].items(): assert before['state']['trials'][key] == value
    assert len(old['trials']) == 78 and before['state']['confirmations'] == old['confirmations']
    assert before['state']['exposures'][:len(old['exposures'])] == old['exposures']
    for key, value in old['rounds'].items(): assert before['state']['rounds'][key] == value
    for key, delta in [('trials', 2), ('attempts', 2), ('data_calls', 0)]: assert before['state']['used'][key]-old['used'][key] == delta
    assert before['state']['versions'][:-2] == old['versions']
    original = ledger.mandate(old); current = deepcopy(ledger.mandate(before['state']))
    for key in ['trials', 'attempts']: assert current['budget'][key]-original['budget'][key] == 2
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert current['budget'][key] == original['budget'][key]
    assert current['plan_allocation'] == {'engineering': 64, 'research': 16}
    for key in ['budget', 'plan_allocation', 'requirements_ref']: current[key] = original[key]
    assert current == original
    financial = {'bundle_readback': verified, 'native_account_validation': validations, 'base_parity': parity,
        'independent_target_checks': target_checks, 'mechanism_period_participation': participation, 'mean_cash_weights': cash,
        'power_readback': power, 'prior78_trials_and_failed_source78_exactly_preserved': True,
        'scientific_rules_old_exposure_prefix_and_confirmation_budget_preserved': True,
        'full_candidate_return': None, 'deployment_qualified': False, 'new_account_replays': 0,
        'source79_scope': source['qualified_scope'], 'history_original_NAS_gaps': 4,
        'tests': {'provider': 3, 'file_temporary_directories_created': False}}
    OUT.mkdir(); write_json(OUT/'financial-readback.json', financial); write_json(OUT/'lane-before.json', before)
    write_json(OUT/'project-checks.json', project_check(OUT/'project', PROJECT)); assert ledger.status() == before
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id': TRIAL,
        'observed': 'All4 original power/MDE comparisons fail despite15/20effective interventions and realrequired participation. Normal annual information0.813%,Base0.624%,fixedUS1.530%;stressed information-5.321%,Base-5.155%,fixedUS-3.480%.',
        'explanation': 'Published reserve-change timing shows no incremental allocation advantage over fixedUS in this exposed development sample. Ample-reserve buffering and previously reflected information remain plausible; different cash,USbeta,duration and costs prevent a causal conclusion. No replacement candidate.',
        'asset_attribution': {'ref': ref(INPUT/'development-review.json'), 'interpretation': 'Normal US ETF PnL information714/fixed1287 CNY;government bond1604/fixed1894. These native contributions include costs and should not have fees subtracted twice.'},
        'regime_attribution': {'ref': ref(INPUT/'development-review.json'), 'interpretation': 'FixedUS exceeds information in partial2021,2022 and2023 under bothcosts. Information normal-6.66%,-0.266%,+9.54%;fixed-6.48%,+0.536%,+10.34%.'},
        'bad_windows': {'ref': ref(INPUT/'development-review.json'), 'interpretation': 'Worst20day normal active sum-1.912% versusBase Dec23,2022-Jan20,2023;-.890% versusfixedUS Jan7-Feb10,2022. Development attribution,not independent tests.'},
        'concentration': {'ref': ref(OUT/'financial-readback.json'), 'interpretation': 'Normal information mean government46.06%,US5.74%,China14.14%;fixed48.93%,6.50%,14.14%;Basegovernment66.89%,China16.98%. Exantecap does not match these realized holdings or cash.'},
        'control_findings': {'ref': ref(OUT/'financial-readback.json'), 'interpretation': 'Bothroles/costs buy and hold bothcarriers on nonfallback executiondates. Fixedcontrol deletesD without shared-risk contamination and beats information. Independent609date targets,42tables,Baseparity and4power calculations verified.'},
        'information_clock': 'Each formation latest own published weekly change under conservative next-midnightET bound,by23:59Shanghai;21dayfreshness,Jan2quarantined,individual63dayBasecovcap,T+1firstprint. Current retained values are not immutable first vintages.',
        'failure_boundary': 'Source79 admits only36conditional original fields and preserves78failed81conflicts. Stop A206exactdevelopment;no full-windowreturns,signflip,adjacentbalance-sheetcomponent substitution,capital/sleeve/frequency/tenor tuning or control promotion. Allhistory remains exposed.',
        'next_action': 'Search a materially distinct economic mechanism after exact central history and complete source readiness; newplan/attempt capacity requires bounded same-ledger revision under existing authorization.',
        'learning_refs': [bundle]})
    ledger.reflect(reflection); after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']: assert before['state'][key] == after[key]
    for key, trial in before['state']['trials'].items():
        excluded = {'reflection', 'reflections'} if key == TRIAL else set()
        assert {k: v for k, v in trial.items() if k not in excluded} == {k: v for k, v in after['trials'][key].items() if k not in excluded}
    summary = {'evidence_ref': bundle, 'financial_readback': financial, 'state_preservation_checked': True, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-fed-reserve-review.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'evidence_ref': bundle, 'members_verified': sum(x['members'] for x in verified),
        'native_accounts': len(validations), 'tables': 42, 'independent_targets': target_checks,
        'participation': participation, 'mean_cash_weights': cash, 'handoff': summary['handoff']}, ensure_ascii=False))


def final_checks():
    out = ROOT/'artifacts/aer-fed-reserve-final-checks-v1'; assert not out.exists()
    names = PROJECT+['reports/aer-fed-reserve-review.json']
    status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    assert sorted(line[3:] for line in status.splitlines()) == sorted(names)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); handoff = ledger.handoff(compact=True)
    assert handoff['ledger_sha256'] == read_json(ROOT/'reports/aer-fed-reserve-review.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing']
    out.mkdir(); checks = project_check(out/'project', names)
    write_json(out/'validation.json', {'files': checks, 'git_diff_check': 'passed', 'handoff': handoff, 'temporary_directories_created': False})
    store = CentralStore(); bundle = store.freeze_tree(out)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (out/rel).read_bytes()
    print(json.dumps({'final_checks_bundle': bundle, 'project_files': len(checks)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--final-checks', action='store_true'); args = parser.parse_args()
    (final_checks if args.final_checks else main)()
