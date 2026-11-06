"""Exact comparisons against frozen source and saved accounts, never rerun NAV."""
import argparse
from dataclasses import replace
import json
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from quant_research.continuity.contracts import environment_identity
from quant_research.continuity.execution import provider_call, provider_dependencies
from quant_research_signal_runtime import adapter
from quant_research_signals import aer, preparation, trend
from quant_research_signals.model import SignalSpec
from composition_inventory import OUT, ROOT, freeze_json
from signal_p1 import exact_saved

LIMITS = ('Original retained-vintage, exposure and source limitations remain unchanged.',
          'Historical same-day fiscal tie order is reproduced only when explicitly declared; not a new-research default.')


def spec(sample, contract, view, mechanism, roles, params=None, prepare=preparation.aer_panels, *, binding=None):
    binding = binding or {'input_hashes': {**{k: r['sha256'] for k, r in view.references.items()},
        'prepared_values': adapter.fingerprint(view.values)}, 'code_files': adapter.source_identity(),
        'environment': environment_identity()}
    return SignalSpec(sample['definition'], mechanism, params or {},
        binding['input_hashes'], binding['code_files'], {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
        tuple(roles), LIMITS, environment=binding['environment'], preparation=prepare,
        preparation_parameters=contract['preparation_parameters'])


def frozen_original(store, provider, alias):
    p = store.resolve(provider['entrypoint']['sha256'])
    ref = {'path': str(p), 'sha256': file_hash(p)}
    return {'entrypoint': ref, 'dependencies': [ref], 'dependency_modules': {alias: ref}, 'dependency_mode': 'frozen'}


def aer_vertical(store, sample, mechanism, source):
    contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
    view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
    # A's input shape is exactly the original prepare routine's data transforms.
    values = dict(view.values)
    cfg = contract['preparation_parameters']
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
    alias = '_composition_old_'+sample['item_id'].replace('-', '_')
    provider = frozen_original(store, contract['original_provider'], alias)
    started = time.perf_counter()
    with provider_dependencies(provider, ROOT, strict=True):
        old_targets, old_receipt = sys.modules[alias].generate(base, *panels, values[source])
    old_seconds = time.perf_counter()-started
    definition = spec(sample, contract, view, mechanism, old_targets)
    started = time.perf_counter()
    result = adapter.build_signal(definition, view)
    new_seconds = time.perf_counter()-started
    checks = {}
    for role in old_targets:
        expected = old_targets[role].reindex(columns=cfg['output_columns'], fill_value=0.).rename_axis('formation_date')
        pd.testing.assert_frame_equal(result.targets[role], expected, check_exact=True)
        receipt = old_receipt.copy()
        for key, value in cfg['receipt_columns'][role].items():
            receipt[key] = value
        pd.testing.assert_frame_equal(result.receipts[role], receipt, check_exact=True)
        account = sample['accounts']['candidate' if role == 'information' else 'control']
        exact_saved(result.targets[role].reset_index(), pd.read_parquet(store.resolve(account['tables']['frozen_targets']['sha256'])))
        exact_saved(result.receipts[role], pd.read_parquet(store.resolve(account['tables']['formation_receipt']['sha256'])))
        pd.testing.assert_index_equal(result.decisions, pd.DatetimeIndex(account['identity']['decision_dates']), exact=True)
        checks[role] = 'exact original and saved targets/receipt/decisions'
    return {'item_id': sample['item_id'], 'checks': checks, 'old_generate_seconds': old_seconds,
            'new_prepare_and_public_seconds': new_seconds, 'code_files': definition.code_files}


def trend_vertical(store, sample):
    contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
    view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
    provider = sample['request']['trial']['controls']['parent7']
    request = {**sample['request'], 'workspace': str(ROOT)}
    old = provider_call(provider, request, ROOT)
    cfg = provider['config']
    params = {'arm': cfg['arm'], 'policy_config_sha256': canonical_hash(cfg),
              'source_gate_sha256': cfg['admission_ref']['sha256']}
    vertical = {'definition': {'item_id': 'TREND-PARENT7-VERTICAL', 'lane': 'trend_following',
        'hypothesis': 'Frozen cross-asset absolute trend parent',
        'formula': 'positive252 momentum; inverse63 volatility; .25 cap; .75 gross; .045 risk cap',
        'formula_key': 'original_crossasset_momentum_parent7', 'comparison': 'exact saved parent7 normal role'}}
    definition = spec(vertical, contract, view, trend.absolute_momentum, (cfg['arm'],), params, preparation.trend_prices)
    result = adapter.build_signal(definition, view)
    target, details = adapter.legacy_output(result, cfg['arm'])
    pd.testing.assert_frame_equal(target, old['targets'], check_exact=True)
    pd.testing.assert_frame_equal(details['receipt'], old['details']['receipt'], check_exact=True)
    pd.testing.assert_index_equal(details['decisions'], old['details']['decisions'], exact=True)
    assert details['decision_mode'] == old['details']['decision_mode']
    return {'item_id': 'TREND-PARENT7-VERTICAL', 'checks': 'exact frozen full prepare output',
            'code_files': definition.code_files, 'original_provider': provider['entrypoint']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True, help='new evidence identity; existing evidence cannot be overwritten')
    args = parser.parse_args()
    destination = OUT/'verticals'/args.run
    if destination.exists():
        raise ValueError('validation attempt already exists')
    destination.mkdir(parents=True)
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    store = CentralStore()
    tasks = [('A200-01', lambda s: aer_vertical(store, s, aer.supplier_delivery, 'vintages')),
             ('A210-01', lambda s: aer_vertical(store, s, aer.semiconductor_billings, 'records')),
             ('TREND-R5-CLASS-BUDGET', lambda s: trend_vertical(store, s))]
    results = []
    for item, run in tasks:
        try:
            row = {**run(next(s for s in samples if s['item_id'] == item)), 'status': 'passed'}
        except Exception:
            row = {'item_id': item, 'status': 'failed', 'error': traceback.format_exc(),
                   'code_files': adapter.source_identity()}
        freeze_json(destination/(item+'.json'), row)
        print(item, row['status'], row.get('error', ''), flush=True)
        results.append(row)
    raise SystemExit(0 if all(r['status'] == 'passed' for r in results) else 1)


if __name__ == '__main__':
    main()
