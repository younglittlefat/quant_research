"""Native signal-only differential oracle. Saved account books are never replayed.

The A-side supplies the frozen studies with admitted tables, calendar and price
arrays. Account constructors and provenance path reads are replaced by these
read-only fixtures; their calculation functions/closures execute unchanged.
B always uses read_inputs -> declared src preparation -> declared src recipe.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity
from quant_research.continuity.execution import provider_dependencies
from quant_research_signal_runtime import adapter
from quant_research_signals import equity, fire, sector, holdouts
from quant_research_signals.model import SignalSpec
from composition_inventory import OUT, ROOT, freeze_json
from composition_inputs import object_ref
from composition_validate import LIMITS
from signal_p1 import exact_saved


@contextmanager
def old_module(store, sample, contract, values):
    aliases = {'_composition_study': object_ref(store, contract['source_ref'])}
    # Load leaves before users: fire_complements captures its stocks module.
    for path, ref in sorted(contract['shared_source_refs'].items(), key=lambda pair: (pair[0] != 'lanes/stocks.py', pair[0])):
        aliases['quant_research.'+path[:-3].replace('/', '.')] = object_ref(store, ref)
    if sample['family'].startswith('emn'):
        common_path = ROOT/'tools/research'/json.loads((OUT/'discovery'/(sample['family']+'.json')).read_bytes())['run_id']/'common.py'
        aliases['common'] = {'path': str(common_path), 'sha256': file_hash(common_path)}
        aliases['quant_research.lanes.stocks'] = object_ref(store, {'sha256': 'ef7bb9f84fbbf1c13d6f9c30eb868eb2cf9486a400ec5bbc1fb95e7adffb9ac0'})
    provider = {'entrypoint': aliases['_composition_study'], 'dependencies': list(aliases.values()),
                'dependency_modules': {**{k: v for k, v in aliases.items() if k != '_composition_study'},
                                       '_composition_study': aliases['_composition_study']}, 'dependency_mode': 'frozen'}
    with provider_dependencies(provider, ROOT, strict=True):
        module = sys.modules['_composition_study']
        tables = SimpleNamespace(table=lambda name: values[name].copy(), identity=contract['manifest_identity'])
        if sample['family'].startswith('emn'):
            quotes = pd.concat([values['quotes'], values['quote_supplement']], ignore_index=True)
            quotes.trade_date = pd.to_datetime(quotes.trade_date)
            dates, codes = pd.DatetimeIndex(sorted(quotes.trade_date.unique())), sorted(quotes.ts_code.unique())
            arrays = {field: quotes.pivot(index='trade_date', columns='ts_code', values=field).reindex(index=dates, columns=codes).to_numpy(float)
                      for field in ('close', 'pre_close', 'open')}
            seed = SimpleNamespace(snapshot=tables, market=SimpleNamespace(calendar=dates, codes=codes, arrays=arrays))
            module.features(seed, pd.DatetimeIndex(sample['accounts']['candidate']['identity']['decision_dates']))
            yield module, lambda key, direction: module.targets(seed, key, direction), aliases
        elif sample['family'].startswith('fire'):
            from quant_research.lanes.fire_complements import FIRERound6
            assert sys.modules['quant_research.lanes.fire_complements'].stocks is sys.modules['quant_research.lanes.stocks'], 'mixed frozen dependency closure'
            cache = {}
            def cached(key, build):
                if key not in cache:
                    cache[key] = build()
                return cache[key]
            seed = SimpleNamespace(context=SimpleNamespace(snapshot=lambda domain: tables, get=cached),
                                   lane='bank_fire_cashflow', start='2022-01-04', end='2025-12-31')
            seed.feature_frame = lambda: FIRERound6.feature_frame(seed)
            module.FIRERound6 = lambda *args, **kwargs: seed
            module.reference = lambda path: {'path': str(path), 'sha256': contract['source_ref']['sha256']}
            old = module.adapter()
            yield module, old.targets, aliases
        else:
            from quant_research.lanes import fsta
            seed = fsta.FSTAResearch.__new__(fsta.FSTAResearch)
            seed.base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
            seed.base.formation_date = pd.to_datetime(seed.base.formation_date)
            seed.calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
            seed.base = seed.base[seed.base.formation_date < seed.calendar[-2]].reset_index(drop=True)
            seed.snapshot, seed.frames = tables, {}
            seed.features = fsta.build_features(tables, seed.base)
            seed.research_policy = {}
            module.FSTAResearch = lambda *args, **kwargs: seed
            module.ref = lambda path: {'path': str(path), 'sha256': contract['source_ref']['sha256']}
            module.read_json = lambda path: {}
            old = module.adapter()
            yield module, old.targets, aliases


def recipe(sample, contract, view, *, binding=None):
    family, key = sample['family'], contract['key']
    if family == 'emn55':
        fn, preparation = equity.annual_changes, adapter.prepare_stock_inputs
        parameters, prep = {'key': key}, {'mode': 'annual_pairs', 'decisions': sample['accounts']['candidate']['identity']['decision_dates']}
    elif family == 'emn56':
        fn, preparation = equity.annual_and_price, adapter.prepare_stock_inputs
        parameters, prep = {'key': key}, {'mode': 'annual_levels', 'decisions': sample['accounts']['candidate']['identity']['decision_dates']}
    elif family.startswith('fire'):
        fn, preparation, prep = fire.income, adapter.prepare_stock_inputs, {'mode': 'fire', 'report_ties': 'frozen_pandas_order'}
        parents = {'debt_cash': 'self_funded_capex', 'physical_cash': 'cash_on_assets',
                   'working_risk': 'working_risk', 'cash_margin': 'operating_margin', 'low_turnover': 'low_turnover',
                   'low_beta': 'low_vol', 'cash_working': 'working_parent', 'recurring_margin': 'operating_margin',
                   'financing_gap': 'simple_debt', 'residual_payout': 'cash_distribution_parent'}
        parameters = {'key': key, 'parent': parents[key], 'budget': key if key in ('working_risk', 'low_turnover') else 'fixed',
                      'size_liquidity_only': key == 'low_beta', 'parent_is_control': key == 'low_turnover'}
    else:
        fn, preparation, prep = sector.monthly_ranking, adapter.prepare_sector_inputs, {}
        parents = {'residual_downside_semideviation': 'residual_variance', 'relative_downside_impact': 'downside_impact_asymmetry',
                   'dividend_price_trap_filter': 'dividend_carry'}
        implementation = sample['accounts']['candidate']['identity'].get('implementation_check', {}).get('declaration', {})
        parameters = {'key': key, 'direct_parent': family == 'fsta09', 'parent': parents.get(key), 'implementation': implementation}
    if sample['holdout']:
        fn = (holdouts.deleveraging if family == 'emn55' else holdouts.customer_receivable if family == 'emn56' else
              holdouts.cash_income if family.startswith('fire') else holdouts.sector_ranking)
        if family.startswith('fire'):
            parameters = {'key': key}
    binding = binding or {'input_hashes': {**{k: r['sha256'] for k, r in view.references.items()},
        'prepared_values': adapter.fingerprint(view.values)}, 'code_files': adapter.source_identity(shared_preparation=True),
        'environment': environment_identity()}
    return SignalSpec(sample['definition'], fn, parameters,
        binding['input_hashes'], binding['code_files'], {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
        tuple(contract['roles']), LIMITS, environment=binding['environment'], preparation=preparation, preparation_parameters=prep)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--family', choices=['emn55', 'emn56', 'fire48', 'fire49', 'fsta08', 'fsta09'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--holdouts', action='store_true')
    args = parser.parse_args()
    destination = OUT/'native'/args.run/args.family
    if destination.exists():
        raise ValueError('validation attempt already exists')
    destination.mkdir(parents=True)
    samples = [s for s in json.loads((OUT/'inventory.json').read_bytes())['samples']
               if s['family'] == args.family and s['holdout'] == args.holdouts]
    store = CentralStore()
    contracts = {s['item_id']: json.loads((OUT/'inputs'/s['item_id']/'contract.json').read_bytes()) for s in samples}
    contract = contracts[samples[0]['item_id']]
    started = time.perf_counter()
    view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
    read_seconds = time.perf_counter()-started
    originals, results = {}, []
    try:
        started = time.perf_counter()
        with old_module(store, samples[0], contract, view.values) as (module, target, aliases):
            for sample in samples:
                originals[sample['item_id']] = {role: target(contracts[sample['item_id']]['key'], direction)
                    for role, direction in contract['roles'].items()}
        old_seconds = time.perf_counter()-started
        specs = [recipe(s, contracts[s['item_id']], view) for s in samples]
        started = time.perf_counter()
        bundles = adapter.build_signals(specs, view)
        new_seconds = time.perf_counter()-started
        for sample, bundle in zip(samples, bundles):
            checks = {}
            for role, (old_target, old_detail) in originals[sample['item_id']].items():
                target, details = adapter.legacy_output(bundle, role)
                pd.testing.assert_frame_equal(target, old_target, check_exact=True)
                pd.testing.assert_frame_equal(details['receipt'], old_detail['receipt'], check_exact=True)
                pd.testing.assert_index_equal(details['decisions'], old_detail['decisions'], exact=True)
                assert details.get('implementation', {}) == old_detail.get('implementation', {}), (role, 'implementation')
                account = sample['accounts'][role]
                for name, actual in [('frozen_targets', target), ('formation_receipt', details['receipt'])]:
                    saved = pd.read_parquet(store.resolve(account['tables'][name]['sha256']))
                    exact_saved(actual, saved)
                checks[role] = 'exact original and saved targets/receipt/decisions/implementation'
            row = {'item_id': sample['item_id'], 'status': 'passed', 'checks': checks, 'code_files': specs[0].code_files}
            results.append(row)
            freeze_json(destination/(sample['item_id']+'.json'), row)
            print(sample['item_id'], 'passed', flush=True)
        freeze_json(destination/'timings.json', {'read_seconds': read_seconds, 'old_signal_preparation_seconds': old_seconds,
            'new_signal_preparation_seconds': new_seconds, 'old_sources': aliases, 'exploratory': True})
    except Exception:
        error = traceback.format_exc()
        freeze_json(destination/'failure.json', {'status': 'failed', 'error': error, 'code_files': adapter.source_identity(shared_preparation=True)})
        print(error, flush=True)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
