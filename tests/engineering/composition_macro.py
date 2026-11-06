"""Frozen macro providers versus the public src input/preparation/recipe path."""
import argparse
from dataclasses import replace
import json
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.continuity.execution import provider_call, provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity
from quant_research_signal_runtime import adapter
from quant_research_signals import aer, preparation, trend, holdouts
from composition_inventory import OUT, ROOT, freeze_json
from composition_validate import LIMITS, spec, frozen_original
from signal_p1 import exact_saved

AER = {'A200-01': (aer.supplier_delivery, 'vintages'), 'A202-01': (aer.fiscal_maturity, 'deposit_source'),
       'A203-01': (aer.fx_quantity, 'fx_quantity'), 'A204-01': (aer.treasury_auction, 'auction_queries'),
       'A207-01': (aer.drought, 'drought_release'), 'A208-01': (aer.claims, 'releases'),
       'A209-01': (aer.energy_balance, 'petroleum_release'), 'A210-01': (aer.semiconductor_billings, 'records')}
AER.update({'A205-01': (holdouts.gold_quantity, 'gold_quantity'), 'A206-01': (holdouts.reserve_change, 'reserve_release')})


def aer_pair(sample, contract, view, side, store=None):
    mechanism, source = AER[sample['item_id']]
    if side == 'B':
        definition = spec(sample, contract, view, mechanism, contract['roles'])
        bundle = adapter.build_signal(definition, view)
        return {r: adapter.legacy_output(bundle, r) for r in contract['roles']}
    values, cfg = view.values, contract['preparation_parameters']
    base = values['base'].copy()
    base.formation_date = pd.to_datetime(base.formation_date)
    base = base.set_index('formation_date').reindex(columns=cfg['execution_codes'], fill_value=0.)
    base = base.loc[cfg['window']['start']:cfg['window']['end']]
    base.index.name = None
    panels = []
    for name in ('returns', 'observed'):
        frame = values[name].copy()
        frame.trade_date = pd.to_datetime(frame.trade_date)
        panels.append(frame.set_index('trade_date'))
    raw = values[source].copy()
    if source == 'auction_queries':
        raw = pd.DataFrame(raw)
        raw.formation_date = pd.to_datetime(raw.formation_date)
        raw = raw.set_index('formation_date')
    elif isinstance(raw, pd.DataFrame):
        for field in ('available_at', 'map_date'):
            if field in raw:
                raw[field] = pd.to_datetime(raw[field])
    alias = '_composition_macro_'+sample['item_id'].replace('-', '_')
    with provider_dependencies(frozen_original(store, contract['original_provider'], alias), ROOT, strict=True):
        targets, receipt = sys.modules[alias].generate(base, *panels, raw)
    result = {}
    for role, target in targets.items():
        r = receipt.copy()
        for key, value in cfg['receipt_columns'][role].items():
            r[key] = value
        result[role] = (target.reindex(columns=cfg['output_columns'], fill_value=0.).rename_axis('formation_date'),
                        {'decisions': base.index, 'receipt': r, 'implementation': cfg['implementation']})
    return result


def trend_providers(sample):
    trial = sample['request']['trial']
    return {'candidate': trial['candidate'], **{'control:'+k: v for k, v in trial['controls'].items()}}


def trend_specs(sample, contract, view, *, binding=None):
    definitions = []
    for role, provider in trend_providers(sample).items():
        cfg = provider['config']
        params = {'arm': cfg['arm'], 'policy_config_sha256': canonical_hash(cfg), 'source_gate_sha256': cfg['admission_ref']['sha256']}
        model = cfg.get('model')
        fn = trend.absolute_momentum
        if model:
            fn = holdouts.allocation if model in ('strength_budget', 'breadth_budget') else trend.allocation
            params.update(model=model, trace=sample['family'] == 'trend08', daily_parent=cfg.get('daily_parent', False))
        definition = spec(sample, contract, view, fn, (cfg['arm'],), params, preparation.trend_prices, binding=binding)
        definition = replace(definition, preparation_parameters={'symbols': cfg['symbols'],
            'features': ['downside'] if sample['family'] == 'trend05' else ['tail', 'ulcer', 'liquidity']},
            allow_empty_decisions=model == 'turnover_band' and cfg['arm'] == 'cash')
        definitions.append((role, definition))
    return definitions


def trend_pair(sample, contract, view, side, store=None):
    if side == 'A':
        results = {}
        for role, provider in trend_providers(sample).items():
            result = provider_call(provider, {**sample['request'], 'workspace': str(ROOT)}, ROOT)
            results[role] = result['targets'], result['details']
        return results
    specs = trend_specs(sample, contract, view)
    return {role: adapter.legacy_output(bundle, definition.roles[0]) for (role, definition), bundle in
            zip(specs, adapter.build_signals([d for _, d in specs], view))}


def compare(store, sample, contract, old, new):
    checks = {}
    for role, (target, detail) in new.items():
        expected, original = old[role]
        pd.testing.assert_frame_equal(target, expected, check_exact=True)
        pd.testing.assert_frame_equal(detail['receipt'], original['receipt'], check_exact=True)
        pd.testing.assert_index_equal(detail['decisions'], original['decisions'], exact=True)
        assert detail.get('implementation', {}) == original.get('implementation', {})
        for key in ('formation_trace',):
            if key in original:
                pd.testing.assert_frame_equal(detail[key], original[key], check_exact=True)
        if sample['family'] == 'aer':
            account_key = 'candidate' if role == 'information' else 'control'
            account = sample['accounts'][account_key]
            exact_saved(target.reset_index(), pd.read_parquet(store.resolve(account['tables']['frozen_targets']['sha256'])))
            exact_saved(detail['receipt'], pd.read_parquet(store.resolve(account['tables']['formation_receipt']['sha256'])))
        else:
            account = sample['accounts'][role+':normal']
            assert frame_identity(target) == account['identity']['targets'], (role, 'saved target fingerprint')
            assert frame_identity(detail['receipt']) == account['identity']['formation_receipt'], (role, 'saved receipt fingerprint')
        assert list(detail['decisions']) == list(pd.DatetimeIndex(account['identity']['decision_dates']))
        checks[role] = 'exact original and frozen account identity'
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--family', choices=['aer', 'trend05', 'trend08'], required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--holdouts', action='store_true')
    args = parser.parse_args()
    destination = OUT/'macro'/args.run/args.family
    destination.mkdir(parents=True, exist_ok=False)
    samples = [s for s in json.loads((OUT/'inventory.json').read_bytes())['samples']
               if s['family'] == args.family and s['holdout'] == args.holdouts]
    store = CentralStore()
    failed = False
    for sample in samples:
        try:
            contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
            view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
            call = aer_pair if args.family == 'aer' else trend_pair
            started = time.perf_counter()
            old = call(sample, contract, view, 'A', store)
            old_seconds = time.perf_counter()-started
            started = time.perf_counter()
            new = call(sample, contract, view, 'B')
            new_seconds = time.perf_counter()-started
            checks = compare(store, sample, contract, old, new)
            row = {'item_id': sample['item_id'], 'status': 'passed', 'checks': checks,
                   'old_seconds': old_seconds, 'new_seconds': new_seconds, 'exploratory': True}
        except Exception:
            failed = True
            row = {'item_id': sample['item_id'], 'status': 'failed', 'error': traceback.format_exc()}
        row['code_files'] = adapter.source_identity()
        freeze_json(destination/(sample['item_id']+'.json'), row)
        print(sample['item_id'], row['status'], row.get('error', '')[-1800:], flush=True)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
