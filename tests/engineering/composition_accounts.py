"""Full existing independent N on representative saved books; zero replays."""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, json_value
from quant_research.adapters.market_inputs import load_stock_market
from quant_research.core.audit import audit_cash_account
from quant_research.core.source_audit import cash_sources
from quant_research.continuity.execution import provider_dependencies
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.fsta import FSTAResearch
from quant_research.lanes.aer_actual import ActualDailyETF
from composition_inventory import OUT, ROOT, freeze_json
from signal_audit import tables


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    destination = OUT/'accounts'/args.run
    destination.mkdir(parents=True, exist_ok=False)
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    selected = ['A200-01', 'A210-01', 'EMN55-01', 'FIRE48-01', 'FSTA08-01', 'TREND-R5-CLASS-BUDGET']
    store, seen, results = CentralStore(), {}, []
    for item in selected:
        sample = next(s for s in samples if s['item_id'] == item)
        contract = json.loads((OUT/'inputs'/item/'contract.json').read_bytes())
        source_error, engine = None, None
        if sample['family'].startswith('emn'):
            snapshot = Snapshot(Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks'))
            assert snapshot.identity == sample['accounts']['candidate']['identity']['sources']['stocks']
            try:
                engine = load_stock_market(snapshot)
            except Exception:
                source_error = traceback.format_exc()
        elif sample['family'].startswith('fire'):
            context = Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6)
            for domain in ('fire', 'stocks'):
                assert context.snapshot(domain).identity == sample['accounts']['candidate']['identity']['sources'][domain]
            try:
                engine = FIRERound6(context)
            except Exception:
                source_error = traceback.format_exc()
        elif sample['family'].startswith('fsta'):
            engine = FSTAResearch.__new__(FSTAResearch)
            engine.prices = pd.read_parquet(contract['references']['prices']['path'])
            assert file_hash(Path(contract['references']['prices']['path'])) == contract['references']['prices']['sha256']
            engine.prices.trade_date = pd.to_datetime(engine.prices.trade_date)
            engine.calendar = pd.DatetimeIndex(sorted(engine.prices.trade_date.unique()))
            engine.initial_cash = sample['accounts']['candidate']['identity']['initial_cash']
        elif sample['family'] == 'aer':
            snapshot = Snapshot(OUT.parent/'signal-layer-20261101/inputs/aer_execution')
            assert snapshot.identity == sample['accounts']['candidate']['identity']['sources']['etf']
        roles = (['candidate:normal', 'control:cash:normal', 'control:no_trend:normal', 'control:parent7:normal',
                  'deployed:normal', 'candidate:cost', 'candidate:delay'] if sample['family'].startswith('trend') else
                 ['candidate', 'control', 'reverse', 'candidate_cost', 'candidate_delay'])
        if sample['family'].startswith('fire'):
            roles += ['parent', 'candidate_withdrawal', 'control_withdrawal', 'candidate_withdrawal_cost']
        elif sample['family'].startswith('emn'):
            roles.append('parent')
        elif sample['family'].startswith('fsta'):
            roles += ['random', 'financial', 'bank']
        for role in roles:
            account = sample['accounts'][role]
            identity = account['account_id']
            row = {'item_id': item, 'role': role, 'account_id': identity, 'manifest_sha256': account['manifest_sha256'], 'replays': 0}
            if identity in seen:
                row.update(status=seen[identity], verified_account_reuse=True)
            else:
                started = time.perf_counter()
                try:
                    books = tables(store, account)
                    row['tables_verified'] = list(books)
                    info = account['identity']
                    if sample['family'].startswith(('emn', 'fire')):
                        row['audit'] = audit_cash_account(books, initial_cash=info['initial_cash'],
                                                         execution_units=info.get('execution_units', 'round_lot_100'))
                        if source_error:
                            row['source_error'] = source_error
                        elif sample['family'].startswith('fire'):
                            row['audit'] = engine.audit(books, books['frozen_targets'], info['cost'])
                        else:
                            row['audit']['sources'] = cash_sources(books, engine, info['cost'])
                        if sample['family'].startswith('fire'):
                            held = set(books['positions'].loc[books['positions'].position_after.gt(0), 'ts_code'])
                            row['required_sleeves_absent'] = sorted({'511010.SH', '511260.SH'}-held)
                    elif sample['family'].startswith('fsta'):
                        row['audit'] = engine.audit(books, books['frozen_targets'], info['cost'])
                    elif sample['family'] == 'aer':
                        targets = books['frozen_targets'].set_index('formation_date')
                        account_adapter = ActualDailyETF(snapshot, targets, info['initial_cash'], {})
                        amount = snapshot.table('capacity_amounts').copy()
                        amount.trade_date = pd.to_datetime(amount.trade_date)
                        account_adapter.adv = amount.pivot(index='trade_date', columns='ts_code', values='amount').sort_index().rolling(20, min_periods=20).mean()*1000.
                        marks = snapshot.table('execution_marks').copy()
                        marks.trade_date = pd.to_datetime(marks.trade_date)
                        def panel(field):
                            return marks.pivot(index='trade_date', columns='ts_code', values=field).reindex(index=targets.index, columns=targets.columns)
                        account_adapter.session = {'clock': 'first_tradable_print', 'eligible': panel('eligible').eq(True),
                                                   'valuation_open': panel('valuation_open'), 'valuation_close': panel('valuation_close')}
                        row['audit'] = account_adapter.audit(books, targets, info['cost'])
                    else:
                        provider = sample['request']['trial']['candidate']
                        ref = provider['config']['account_code_ref']
                        path = store.resolve(ref['sha256'])
                        dependency = {'path': str(path), 'sha256': ref['sha256']}
                        frozen = {'entrypoint': dependency, 'dependencies': [dependency], 'dependency_mode': 'frozen',
                                  'dependency_modules': {'_composition_independent_trend_account': dependency}}
                        runtime = json.loads(Path(contract['references']['runtime']['path']).read_bytes())
                        quotes = pd.read_parquet(contract['references']['quotes']['path'])
                        quotes.trade_date = pd.to_datetime(quotes.trade_date)
                        assets = sample['request']['constraints']['assets']
                        quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(assets)]
                        events = [e for e in json.loads(store.resolve(runtime['sources']['events']['sha256']).read_bytes()) if e['symbol'] in assets]
                        with provider_dependencies(frozen, ROOT, strict=True):
                            row['audit'] = sys.modules['_composition_independent_trend_account'].audit(books, quotes, events,
                                cost=info['cost'], initial_cash=info['initial_cash'])
                    row['status'] = ('passed' if not row.get('source_error') and not row.get('required_sleeves_absent')
                        and row['audit']['status'] == 'passed' and row['audit'].get('sources', {}).get('status', 'passed') == 'passed' else 'blocked')
                except Exception:
                    row.update(status='failed', error=traceback.format_exc())
                row['seconds'] = time.perf_counter()-started
                seen[identity] = row['status']
            row = json_value(row)
            freeze_json(destination/(item+'-'+role.replace(':', '_')+'.json'), row)
            results.append(row)
            print(item, role, row['status'], row.get('error', row.get('source_error', ''))[-350:], flush=True)
    freeze_json(destination/'summary.json', {'records': results, 'unique_accounts': len(seen),
        'passed_unique_accounts': sum(s == 'passed' for s in seen.values()), 'account_replays': 0,
        'scope': 'complete saved books, existing independent N, sources and required sleeves; retained source failures cannot be waived'})
    raise SystemExit(0 if all(s == 'passed' for s in seen.values()) else 1)


if __name__ == '__main__':
    main()
