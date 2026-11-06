"""Native strategy differential harness; never dispatches a funded account."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.lanes.adapters import Context
from quant_research.continuity.execution import provider_dependencies
from quant_research.continuity.contracts import environment_identity
from quant_research_signal_runtime import adapter
from quant_research_signals import native
from quant_research_signals.model import AdmittedInput, SignalSpec
from signal_p1 import exact_saved

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")


@contextmanager
def original(store, sample, module):
    identity = sample['accounts']['candidate']['identity']
    digest = identity.get('computation_files', identity.get('code_files'))['lanes/'+module+'.py']
    path = store.resolve(digest)
    reference = {'path': str(path), 'sha256': digest, 'bytes': path.stat().st_size}
    name = 'quant_research.lanes.'+module
    provider = {'entrypoint': reference, 'dependencies': [reference],
                'dependency_modules': {name: reference}, 'dependency_mode': 'frozen'}
    with provider_dependencies(provider, Path.cwd(), strict=True):
        yield sys.modules[name], reference


def check(store, sample, values, refs, mechanism, parameters, old, traces=None):
    roles = tuple(old)
    limitations = ('Historical reproduction only; original source and account-model limitations retained.',)
    spec = SignalSpec(sample['definition'], mechanism, parameters,
                      {**{k: r['sha256'] for k, r in refs.items()}, 'prepared_values': adapter.fingerprint(values)},
                      adapter.source_identity(), {'timezone': 'Asia/Shanghai', 'information_cutoff': 'original DecisionClock', 'execution': 'original T+1'},
                      roles, limitations, environment=environment_identity())
    start = time.perf_counter()
    bundle = adapter.build_signal(spec, AdmittedInput(values, refs, limitations))
    seconds = time.perf_counter()-start
    golden_errors = []
    for role in roles:
        targets, decisions, receipt = old[role]
        pd.testing.assert_frame_equal(bundle.targets[role], targets, check_exact=True)
        pd.testing.assert_frame_equal(bundle.receipts[role], receipt, check_exact=True)
        pd.testing.assert_index_equal(bundle.decisions, decisions, exact=True)
        if traces is not None:
            pd.testing.assert_frame_equal(bundle.explanation['trace'][role], traces[role], check_exact=True)
        account = sample['accounts'][role]
        frozen = pd.read_parquet(store.resolve(account['tables']['frozen_targets']['sha256']))
        output = bundle.targets[role]
        if 'formation_date' not in output:
            output = output.rename_axis('formation_date').reset_index()
        try:
            exact_saved(output, frozen)
        except AssertionError as exc:
            golden_errors.append({'role': role, 'kind': 'targets', 'account_id': account['account_id'], 'error': str(exc)})
        frozen = pd.read_parquet(store.resolve(account['tables']['formation_receipt']['sha256']))
        try:
            exact_saved(bundle.receipts[role], frozen)
        except AssertionError as exc:
            golden_errors.append({'role': role, 'kind': 'receipt', 'account_id': account['account_id'], 'error': str(exc),
                                  'historical_identity_binds_receipt': 'formation_receipt' in account['identity']})
        # Stored old decision_dates are the authority, without date inference.
        expected = pd.DatetimeIndex(account['identity']['decision_dates'])
        assert list(bundle.decisions) == list(expected)
    return {'item_id': sample['item_id'], 'lane': sample['lane'], 'signal_exact': not golden_errors,
            'calculator_exact': True, 'saved_targets_exact': not any(x['kind'] == 'targets' for x in golden_errors),
            'saved_receipts_exact': not any(x['kind'] == 'receipt' for x in golden_errors), 'golden_errors': golden_errors,
            'roles': list(roles), 'public_signal_seconds': seconds, 'inputs': refs,
            'code_files': spec.code_files, 'holdout': sample['holdout']}


def reference(path):
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def persist(records, stage, label):
    write_json(OUT/(stage+'-'+label+'.json'), records)


def failed(sample):
    return {'item_id': sample['item_id'], 'lane': sample['lane'], 'signal_exact': False,
            'error': traceback.format_exc(), 'holdout': sample['holdout']}


def etfs(store, samples, stage):
    records = []
    with original(store, samples[0], 'etf') as (module, source):
        start = time.perf_counter()
        snapshot = Snapshot(OUT/'inputs/etf')
        inputs = module.build(snapshot)
        prepare_seconds = time.perf_counter()-start
        manifest = OUT/'inputs/etf/manifest.json'
        refs = {'snapshot': {'path': str(manifest), 'sha256': file_hash(manifest), 'bytes': manifest.stat().st_size}, 'preparation_source': source}
        for sample in samples:
            key = sample['definition']['formula_key'].split(':')[1]
            values = {k: v for k, v in inputs.items() if k != 'quotes'}
            values['features'] = {key: inputs['features'][key]}
            before = time.perf_counter()
            old = {r: module.targets(inputs, sample['lane'], key, direction=d) for r, d in [('candidate', 1), ('control', 0), ('reverse', -1)]}
            old_seconds = time.perf_counter()-before
            mechanism = native.etf_rotation if sample['lane'] == 'adaptive_etf_rotation' else native.trend_confirmation
            try:
                record = check(store, sample, values, refs, mechanism, {'key': key}, old)
            except Exception:
                record = failed(sample)
            record.update(old_signal_seconds=old_seconds, shared_prepare_seconds=prepare_seconds)
            records.append(record)
            print(sample['item_id'], record['signal_exact'], 'A', old_seconds, 'B', record.get('public_signal_seconds'), flush=True)
            persist(records, stage, 'etfs')
    return records


def stocks(store, samples, stage):
    records = []
    with original(store, samples[0], 'stocks') as (module, source):
        started = time.perf_counter()
        snapshot = Snapshot(OUT/'inputs/stocks')
        quotes = snapshot.table('quotes')
        calendar = pd.DatetimeIndex(sorted(pd.to_datetime(quotes.trade_date).unique()))
        features = module.build(snapshot, calendar)
        prepare_seconds = time.perf_counter()-started
        refs = {'snapshot': reference(OUT/'inputs/stocks/manifest.json'), 'preparation_source': source}
        for sample in samples:
            key = sample['definition']['formula_key'].split(':')[1]
            fire = sample['lane'] == 'bank_fire_cashflow'
            end = '2025-12-31' if fire else '2026-09-08'
            required = ['formation_date', 'ts_code', 'available_at', 'industry', 'source_ann_date',
                        'circ_mv', 'adv20', 'beta120', 'vol120', 'payout', key]
            values = {'features': features[list(dict.fromkeys(required))]}
            started = time.perf_counter()
            old = {}
            try:
                for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1)]:
                    target, receipt = module.targets(features, sample['lane'], key, direction=direction, end=end)
                    old[role] = target, pd.DatetimeIndex(receipt.formation_date), receipt
                seconds = time.perf_counter()-started
                record = check(store, sample, values, refs, native.fire_income if fire else native.equity_residual,
                               {'key': key, 'end': end}, old)
                record.update(old_signal_seconds=seconds, shared_prepare_seconds=prepare_seconds)
            except Exception:
                record = failed(sample)
            records.append(record)
            print(sample['item_id'], record['signal_exact'], record.get('public_signal_seconds', record.get('error', '')[-220:]), flush=True)
            persist(records, stage, 'stocks')
    return records


def sectors(store, samples, stage):
    records = []
    with original(store, samples[0], 'fsta') as (module, source):
        started = time.perf_counter()
        research = module.FSTAResearch(samples[0]['lane'], Context(OUT/'inputs', initial_cash=100_000_000.))
        prepare_seconds = time.perf_counter()-started
        refs = {'snapshot': reference(OUT/'inputs/fsta/manifest.json'), 'preparation_source': source}
        values = {'base': research.base, 'features': research.features['formation_features'],
                  'financial_targets': research.snapshot.table('financial_targets')}
        for sample in samples:
            key = sample['definition']['formula_key'].split(':')[1]
            old, traces = {}, {}
            started = time.perf_counter()
            try:
                for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1), ('random', 2), ('financial', 3), ('bank', 4)]:
                    target, details = research.targets(key, direction)
                    old[role] = target, details['decisions'], details['receipt']
                    traces[role] = details['trace']
                seconds = time.perf_counter()-started
                if key == 'sector_risk_budget':
                    mechanism, parameters = native.sector_risk_budget, {'key': key}
                else:
                    sector = {'broker_activity_elasticity': 'broker', 'insurer_rate_elasticity': 'insurer'}.get(key)
                    mechanism, parameters = native.sector_rank, {'key': key, 'qualified_sector': sector}
                record = check(store, sample, values, refs, mechanism, parameters, old, traces=traces)
                record.update(old_signal_seconds=seconds, shared_prepare_seconds=prepare_seconds)
            except Exception:
                record = failed(sample)
            records.append(record)
            print(sample['item_id'], record['signal_exact'], record.get('public_signal_seconds', record.get('error', '')[-220:]), flush=True)
            persist(records, stage, 'sectors')
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', choices=['p1', 'p2'], required=True)
    parser.add_argument('--family', choices=['etfs', 'stocks', 'sectors'], default='etfs')
    parser.add_argument('--holdouts', action='store_true')
    args = parser.parse_args()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    prefixes = {'etfs': ('A196-', 'T42-'), 'stocks': ('F40-', 'E53-'), 'sectors': ('FSTA02-',)}
    samples = [s for s in samples if s['item_id'] == 'T42-01'] if args.stage == 'p1' else [
        s for s in samples if s['item_id'].startswith(prefixes[args.family]) and s['holdout'] == args.holdouts]
    stage = args.stage+('-holdouts' if args.holdouts else '')
    records = {'etfs': etfs, 'stocks': stocks, 'sectors': sectors}[args.family](CentralStore(), samples, stage)
    if not all(r['signal_exact'] for r in records):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
