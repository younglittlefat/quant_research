"""NAS byte, original-field, target and native-account review without a replay."""
from decimal import Decimal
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
INPUT = ROOT/'artifacts/aer-semiconductor-billings-development-v1'
OUT = ROOT/'artifacts/aer-semiconductor-billings-development-review-v1'
TRIAL = 'AER-SEMICONDUCTOR-BILLINGS-DEVELOPMENT-115'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-energy-balance-development.md', 'tools/aer_semiconductor_billings_provider.py',
    'tools/aer_semiconductor_billings_development.py', 'tools/aer_semiconductor_billings_resume.py', 'tests/test_aer_semiconductor_billings.py',
    'reports/aer-semiconductor-billings-development.json', 'reports/aer-semiconductor-billings-development-review.md',
    'tools/aer_semiconductor_billings_review.py']


def audit():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status(); report = read_json(ROOT/'reports/aer-semiconductor-billings-development.json')
    assert state['sha256'] == report['handoff']['ledger_sha256'] and not OUT.exists()
    assert state['state']['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    verified = []; manifests = {}
    for name in ['aer-history-v44', 'aer-semiconductor-billings-development-preparation-v1', 'aer-semiconductor-billings-startup-failure-v1', 'aer-semiconductor-billings-recovery-v1', 'aer-semiconductor-billings-development-v1']:
        parent = ROOT/'artifacts'/name; sha = file_hash(parent/'artifact_bundle.json')
        manifest = read_json(store.resolve(sha)); manifests[name] = manifest['files']
        for rel, obj in manifest['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (parent/rel).read_bytes()
        verified.append({'bundle': name, 'sha256': sha, 'members': len(manifest['files']), 'nas_bytes_verified': True})
    frozen = manifests['aer-semiconductor-billings-development-v1']
    def frame(name): return pd.read_parquet(store.resolve(frozen[name]['sha256']))
    sm = read_json(store.resolve(state['state']['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0]['sha256']))['files']
    mm = read_json(store.resolve(state['state']['trials']['AER-ENERGY-ANNUAL-INPUT-110']['outcome']['evidence_refs'][0]['sha256']))['files']
    def market(name): return pd.read_parquet(store.resolve(mm[name]['sha256']))
    records = read_json(store.resolve(sm['reported-vintages.json']['sha256']))['records']
    daily = pd.read_parquet(store.resolve(sm['daily-reported-sales.parquet']['sha256']))
    assert len(records) == 65 and len(daily) == 1222
    by_period = {r['period']: r for r in records}; assert len(by_period) == 65
    for r in records:
        assert pd.Timestamp(r['available_at']) == max(pd.Timestamp(t) for t in r['stamps'].values())
    for row in daily.itertuples():
        visible = {r['period']: r for r in records if pd.Timestamp(r['available_at']) <= row.cutoff}
        latest = visible[max(visible)]
        assert row.source_sha256 == latest['source_sha256'] and row.period == latest['period']
        for field, value in latest['values'].items():
            assert getattr(row, field) == float(Decimal(value))
    base = frame('targets-deployed.parquet').set_index('trade_date')
    risk = market('return-library44.parquet').set_index('trade_date')[base.columns]
    seen = market('observed-components44.parquet').set_index('trade_date')[base.columns]
    targets = {r: frame('targets-'+r+'.parquet').set_index('trade_date') for r in ['information', 'fixed_semiconductor']}
    receipts = {r: frame('receipt-'+r+'.parquet').set_index('formation_date') for r in targets}
    assert len(base) == 609 and len(base.columns) == 44
    eligible_days = rising_days = pair_missing_days = 0; max_error = 0.; previous = None; sources = set(); missing = []
    for date in base.index:
        cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai').tz_convert('UTC')
        visible = {r['period']: r for r in records if pd.Timestamp(r['available_at']) <= cutoff}
        latest = visible[max(visible)] if visible else None
        prior_period = str(pd.Period(latest['period'], freq='M')-1) if latest else None
        prior = visible.get(prior_period)
        pair_ready = bool(latest and prior)
        if pair_ready:
            a = Decimal(latest['values']['worldwide']); blevel = Decimal(prior['values']['worldwide'])
            pair_ready = a.is_finite() and blevel.is_finite() and a > 0 and blevel > 0
        else:
            pair_missing_days += 1; missing.append({'date': str(date.date()), 'latest_period': latest['period'] if latest else None, 'required_prior': prior_period})
        history = risk.loc[:date].iloc[-63:]; observed = seen.loc[:date].iloc[-63:]
        risk_ready = (len(history) == 63 and np.isfinite(history.to_numpy()).all() and observed.index.equals(history.index)
            and not observed.isna().any().any() and observed[['512480.SH', '511260.SH']].all().all())
        eligible = pair_ready and risk_ready; b = base.loc[date].to_numpy(float)
        if not eligible:
            previous = None
        else:
            eligible_days += 1; pair = (latest['source_sha256'], prior['source_sha256'])
            changed = previous != pair; previous = pair; sources.add((latest['period'], prior['period']))
            rising_days += int(a > blevel)
            covariance = np.cov(history.to_numpy(), rowvar=False, ddof=1); base_var = float(b@covariance@b)
        for role in targets:
            row = receipts[role].loc[date]
            assert row.cutoff == cutoff and bool(row.source_pair_available) == pair_ready and bool(row.risk_ready) == risk_ready
            assert bool(row.warmup_base_fallback) == (not eligible)
            if pair_ready:
                assert row.source_available_at == pd.Timestamp(latest['available_at']) <= cutoff
                assert row.prior_available_at == pd.Timestamp(prior['available_at']) <= cutoff
                assert row.source_period == latest['period'] and row.prior_period == prior_period
                assert row.source_sha256 == latest['source_sha256'] and row.prior_sha256 == prior['source_sha256']
                assert row.reported_level_change_billions == float(a-blevel)
                assert row.current_level_billions == float(a) and row.prior_level_billions == float(blevel)
                assert row.semiconductor_fraction == float(a > blevel)
            if not eligible:
                expected = b; assert not row.source_changed
            else:
                assert bool(row.source_changed) == changed
                assert row.source_age_days == (cutoff-pd.Timestamp(latest['available_at'])).total_seconds()/86400
                p = float(a > blevel) if role == 'information' else .5
                expected = .8*b
                expected[base.columns.get_loc('512480.SH')] += .2*b.sum()*p
                expected[base.columns.get_loc('511260.SH')] += .2*b.sum()*(1-p)
                variance = float(expected@covariance@expected)
                expected *= min(1., np.sqrt(max(0., base_var)/variance)) if variance > 1e-28 else 0.
                assert expected.min() >= -1e-12 and expected.sum() <= b.sum()+1e-10
                assert expected@covariance@expected <= base_var+1e-12
            error = float(np.max(np.abs(expected-targets[role].loc[date].to_numpy(float))))
            max_error = max(max_error, error); assert error < 1e-12
    accounts = read_json(INPUT/'accounts.json'); audits = read_json(INPUT/'native-audits.json')
    tables = {}; account_checks = []; participation = {}; cash = {}
    for key, account in accounts.items():
        prefix = 'run/accounts/'+account['account_id']+'/'
        assert frozen[prefix+'manifest.json']['sha256'] == account['manifest_sha256']
        am = read_json(store.resolve(account['manifest_sha256']))
        assert am['identity'] == account['identity'] and canonical_hash(am['identity']) == account['account_id']
        table = {}
        for name, spec in am['tables'].items():
            assert spec['sha256'] == frozen[prefix+spec['file']]['sha256']
            value = pd.read_parquet(store.resolve(spec['sha256']))
            assert value.columns.tolist() == spec['columns'] and len(value) == spec['rows']; table[name] = value
        assert len(table) == 7 and audits[key]['status'] == 'passed'; tables[key] = table
        equity = table['daily_equity'].set_index('trade_date')
        held = table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(equity.index, fill_value=0.)
        closure = float((held+equity.cash_cny+equity.receivable_cny-equity.nav_cny).abs().max()); assert closure < 1e-7
        actual = metrics(equity.daily_return.to_numpy())
        error = max(abs(float(v)-float(report['development_metrics'][key][k])) for k, v in actual.items()); assert error < 1e-12
        assert abs(50000.*float((1+equity.daily_return).prod())-float(equity.nav_cny.iloc[-1])) < 1e-7
        account_checks.append({'role': key, 'account_id': account['account_id'], 'tables': 7, 'metric_max_error': error, 'closure_cny': closure})
        cash[key] = float(equity.cash_weight.mean())
        role, variant = key.split(':')
        if role == 'deployed': continue
        active = (~receipts[role].warmup_base_fallback).shift(1 if variant == 'normal' else 2, fill_value=False).reindex(equity.index, fill_value=False)
        dates = active.index[active]; rows = []
        for code in ['512480.SH', '511260.SH']:
            h = table['holding_ledger']; o = table['order_ledger']
            held = h.loc[h.trade_date.isin(dates)&h.ts_code.eq(code)&h.shares.gt(0)&h.market_value_cny.gt(0)]
            bought = o.loc[o.trade_date.isin(dates)&o.ts_code.eq(code)&o.filled_shares.gt(0)]
            assert len(held) and len(bought)
            rows.append({'code': code, 'nonfallback_holding_days': int(held.trade_date.nunique()), 'nonfallback_buy_fills': len(bought)})
        participation[key] = rows
    old_accounts = read_json(store.resolve(mm['accounts.json']['sha256'])); parity = []
    for variant in ['normal', 'cost']:
        if 'deployed:'+variant not in tables: continue
        old_id = old_accounts['2021-07-01_2023-12-29:'+variant]['account_id']
        am = read_json(store.resolve(mm['run/accounts/'+old_id+'/manifest.json']['sha256']))
        for name, spec in am['tables'].items():
            old = pd.read_parquet(store.resolve(spec['sha256'])); new = tables['deployed:'+variant][name]
            pd.testing.assert_frame_equal(old.drop(columns='item_id', errors='ignore'), new.drop(columns='item_id', errors='ignore'), check_exact=True)
        parity.append({'variant': variant, 'native_tables_exactly_equal': 7, 'only_excluded_column': 'item_id'})
    power = []
    for key, gate in report['result']['gates'].items():
        other, variant = key.split(':')
        a = tables['information:'+variant]['daily_equity'].set_index('trade_date').daily_return
        b = tables[other+':'+variant]['daily_equity'].set_index('trade_date').daily_return
        blocks = [float((a-b).iloc[i:i+20].mean()*252) for i in range(0, len(a)-19, 20)]
        se = float(np.std(blocks, ddof=1)/np.sqrt(len(blocks)))
        mde = float((norm.ppf(1-.05/4)+norm.ppf(.8))*se); p = float(norm.cdf(.01/se-norm.ppf(1-.05/4)))
        frozen_power = gate['evidence']['power_planning']
        assert len(blocks) == frozen_power['block_count'] == 30
        assert abs(mde-frozen_power['mde_at_80pct_power']) < 1e-12 and abs(p-frozen_power['power_for_1pp']) < 1e-12
        power.append({'comparison': key, 'power': p, 'mde': mde, 'passed': gate['passed']})
    old = read_json(INPUT/'provenance/preparation/lane-before.json')['state']; current = state['state']
    assert len(old['trials']) == 114 and current['versions'][:-1] == old['versions']
    for k, v in old['trials'].items(): assert current['trials'][k] == v
    for k, v in old['rounds'].items(): assert current['rounds'][k] == v
    assert current['confirmations'] == old['confirmations'] and current['exposures'][:len(old['exposures'])] == old['exposures']
    for k, delta in [('trials', 1), ('attempts', 1), ('data_calls', 0)]: assert current['used'][k]-old['used'][k] == delta
    charged = current['used']['storage_bytes']-old['used']['storage_bytes']
    assert charged == sum(p.stat().st_size for p in INPUT.rglob('*') if p.is_file()) <= 128*1024**2
    original = ledger.mandate(old); mandate = deepcopy(ledger.mandate(current))
    assert mandate['plan_allocation'] == {'engineering': 95, 'research': 20}
    for k in ['trials', 'attempts']: assert mandate['budget'][k] == original['budget'][k]+1
    for k in ['seconds', 'data_calls']: assert mandate['budget'][k] == original['budget'][k]
    assert mandate['budget']['storage_bytes'] == original['budget']['storage_bytes']+96*1024**2
    for k in ['budget', 'plan_allocation', 'requirements_ref']: mandate[k] = original[k]
    assert mandate == original
    prep = manifests['aer-semiconductor-billings-development-preparation-v1']
    for name in ['tools/aer_semiconductor_billings_provider.py', 'tools/aer_semiconductor_billings_development.py', 'tests/test_aer_semiconductor_billings.py', 'tools/aer_development_evaluation.py']:
        assert file_hash(ROOT/name) == prep[name]['sha256']
    recovery = manifests['aer-semiconductor-billings-recovery-v1']
    assert file_hash(ROOT/'tools/aer_semiconductor_billings_resume.py') == recovery['aer_semiconductor_billings_resume.py']['sha256']
    OUT.mkdir(); write_json(OUT/'lane-before.json', state)
    write_json(OUT/'financial-readback.json', {'bundle_readback': verified,
        'independent_target_checks': {'dates': 609, 'roles': 2, 'eligible_days': eligible_days, 'rising_days': rising_days, 'pair_missing_days': pair_missing_days,
            'source_pairs_consumed': len(sources), 'consumed_pairs': sorted(sources), 'missing_pairs': missing, 'maximum_target_difference': max_error,
            'daily_field_cells_checked': 1222*6, 'reported_original_clock_checks': 65},
        'native_account_validation': account_checks, 'base_parity': parity, 'mechanism_period_participation': participation,
        'mean_cash_weights': cash, 'power_readback': power, 'prior114_trials_exactly_preserved': True,
        'scientific_rules_exposure_and_confirmations_preserved': True, 'charged_storage_bytes': charged,
        'startup_missing_method_file_failure_preserved_before_any_plan': True, 'unit_tests': '3 passed in1.52s; unchanged provider and tests; ledger driver is not unit-tested',
        'new_account_replays': 0, 'temporary_fixture_directories_created': False,
        'first_vintage_opening_depth_and_production_equivalence_certified': False})
    assert ledger.status() == state
    print(json.dumps(read_json(OUT/'financial-readback.json'), ensure_ascii=False), flush=True)


def publish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert ledger.status() == before
    write_json(OUT/'project-checks.json', project_check(OUT/'project', PROJECT))
    bundle = store.freeze_tree(OUT)
    for rel, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (OUT/rel).read_bytes()
    update = read_json(OUT/'reflection-update.json')
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(update); reflection.update(trial_id=TRIAL, learning_refs=[bundle], independent_readback=ref(OUT/'financial-readback.json'))
    ledger.reflect(reflection)
    ledger.decide({'mode': 'broad_search', 'reason': update['explanation'], 'next_action': update['next_action'], 'evidence_refs': [bundle]})
    after = ledger.status(); handoff = ledger.handoff(compact=True)
    for k in ['used', 'versions', 'exposures', 'confirmations', 'rounds']: assert after['state'][k] == before['state'][k]
    for k, v in before['state']['trials'].items():
        if k != TRIAL: assert after['state']['trials'][k] == v
        else:
            a = deepcopy(v); b = deepcopy(after['state']['trials'][k])
            for value in [a, b]:
                value.pop('reflection', None); value.pop('reflections', None)
            assert a == b
    summary = {'review_ref': bundle, 'source_ref': ref(INPUT/'artifact_bundle.json'), 'financial_readback': read_json(OUT/'financial-readback.json'),
        'ledger_sha256': after['sha256'], 'handoff': handoff, 'full_candidate_return': None, 'deployment_allowed': False}
    path = ROOT/'reports/aer-semiconductor-billings-development-review.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256'], 'handoff': handoff}, ensure_ascii=False), flush=True)


def checks(post_commit=False):
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    report = read_json(ROOT/'reports/aer-semiconductor-billings-development-review.json')
    assert ledger.status()['sha256'] == report['ledger_sha256']
    manifest = read_json(store.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == manifest['project/'+name]['sha256']
    result = subprocess.run(['git', 'diff', '--check'], cwd=ROOT, capture_output=True, text=True); assert result.returncode == 0
    kind = 'postcommit' if post_commit else 'final-check'
    out = ROOT/'artifacts'/('aer-semiconductor-billings-'+kind+'-v1'); assert not out.exists(); out.mkdir()
    checked = project_check(out/'project', PROJECT+['reports/aer-semiconductor-billings-development-review.json'])
    info = {'ledger_sha256': report['ledger_sha256'], 'review_ref': report['review_ref'], 'checked': checked,
        'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'no_source_or_evaluator_changes': True}
    if post_commit:
        assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()
        info['git_clean'] = True
        info['parent'] = subprocess.check_output(['git', 'rev-parse', 'HEAD^'], cwd=ROOT, text=True).strip()
        assert info['parent'] == 'f56a1255abaa7895a79df40207d17ccade46649f'
    write_json(out/'validation.json', info); bundle = store.freeze_tree(out)
    for name, obj in read_json(store.resolve(bundle['sha256']))['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (out/name).read_bytes()
    print(json.dumps({'kind': kind, 'bundle': bundle, 'git_head': info['git_head']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['audit', 'publish', 'final-checks', 'post-commit'])
    action = parser.parse_args().action
    {'audit': audit, 'publish': publish, 'final-checks': checks, 'post-commit': lambda: checks(True)}[action]()
