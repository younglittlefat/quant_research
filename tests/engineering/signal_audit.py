"""Full independent checks of saved books after exact target/receipt parity.

No replay, account creation, task state, delivery or PUBLIC mutation.
"""
import argparse
import json
from pathlib import Path
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.core.audit import audit_etf_account, audit_cash_account
from quant_research.core.source_audit import etf_sources, cash_sources
from quant_research.lanes.aer_actual import ActualDailyETF
from quant_research.lanes import etf
from signal_native import original

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")


def tables(store, account):
    paths = store.resolve_many(v['sha256'] for v in account['tables'].values())
    result = {name: pd.read_parquet(paths[ref['sha256']]) for name, ref in account['tables'].items()}
    for name, f in result.items():
        ref = account['tables'][name]
        assert len(f) == ref['rows'] and list(f) == ref['columns']
    return result


def supplementary(store, samples):
    from quant_research.adapters.market_inputs import load_stock_market, load_fire_market, add_government_funds
    from quant_research.lanes.fsta import FSTAResearch
    records = []
    snapshots, market, market_error = {}, None, None
    for item in ['A196-01', 'F40-01', 'E53-01', 'FSTA02-01']:
        sample = next(s for s in samples if s['item_id'] == item)
        name = 'etf' if item.startswith('A') else 'fsta' if item.startswith('FSTA') else 'stocks'
        if name not in snapshots:
            snapshots[name] = Snapshot(OUT/'inputs'/name)
        snapshot = snapshots[name]
        roles = ['candidate', 'control', 'reverse', 'candidate_cost', 'candidate_delay']
        if item.startswith('F40'):
            roles += ['candidate_withdrawal', 'control_withdrawal', 'candidate_withdrawal_cost']
        if name == 'stocks' and market is None and market_error is None:
            try:
                market = load_stock_market(snapshot)
            except Exception:
                market_error = traceback.format_exc()
        lane_market = market
        if item.startswith('F40') and market is not None:
            lane_market = add_government_funds(market, load_fire_market(Snapshot(OUT/'inputs/fire')))
        if name == 'etf':
            with original(store, sample, 'etf') as (module, _):
                inputs = module.build(snapshot)
        if name == 'fsta':
            # Only the exact inputs consumed by audit; no feature recomputation.
            weight = FSTAResearch.__new__(FSTAResearch)
            weight.prices = snapshot.table('prices').copy()
            weight.prices.trade_date = pd.to_datetime(weight.prices.trade_date)
            weight.calendar = pd.DatetimeIndex(sorted(weight.prices.trade_date.unique()))
            weight.initial_cash = sample['accounts']['candidate']['identity']['initial_cash']
        for role in roles:
            account = sample['accounts'][role]
            books = tables(store, account)
            started = time.perf_counter()
            record = {'item_id': item, 'role': role, 'account_id': account['account_id'],
                      'manifest_sha256': account['manifest_sha256'], 'replays': 0}
            try:
                if name == 'etf':
                    target = books['frozen_targets'].set_index('formation_date')
                    quotes = {k: v.reindex(index=target.index, columns=target.columns) for k, v in inputs['quotes'].items()}
                    record['audit'] = audit_etf_account(books, target, quotes, initial_cash=account['identity']['initial_cash'])
                    dividends, splits, basis = etf.actions(snapshot, list(target.columns))
                    dividends = dividends[pd.to_datetime(dividends.record_date).isin(target.index)].copy()
                    splits = [e for e in splits if pd.Timestamp(e['record_date']) in target.index
                              and pd.Timestamp(e['effective_date']) in target.index]
                    record['audit']['sources'] = etf_sources(books, dividends, splits, basis)
                elif name == 'stocks':
                    record['audit'] = audit_cash_account(books, initial_cash=account['identity']['initial_cash'])
                    if market_error:
                        record['source_error'] = market_error
                    else:
                        record['audit']['sources'] = cash_sources(books, lane_market, account['identity']['cost'])
                    if item.startswith('F40'):
                        held = set(books['positions'].loc[books['positions'].position_after.gt(0), 'ts_code'])
                        record['required_sleeves_absent'] = sorted({'511010.SH', '511260.SH'}-held)
                else:
                    record['audit'] = weight.audit(books, books['frozen_targets'], account['identity']['cost'])
            except Exception:
                record['error'] = traceback.format_exc()
            record['seconds'] = time.perf_counter()-started
            records.append(record)
            write_json(OUT/'p2-account-audits.json', records)
            print(item, role, 'audit', record.get('audit', {}).get('status'),
                  'source_gap', bool(record.get('source_error')), 'error', record.get('error', '')[-160:], flush=True)
    if any(r.get('error') or r.get('source_error') or r.get('required_sleeves_absent')
           or r.get('audit', {}).get('status') != 'passed'
           or r.get('audit', {}).get('sources', {}).get('status', 'passed') != 'passed'
           for r in records):
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', choices=['p1', 'p2'], required=True)
    args = parser.parse_args()
    store = CentralStore()
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    if args.stage == 'p2':
        return supplementary(store, samples)
    selected = ['A208-01', 'A211-01', 'T42-01']
    records, seen = [], set()
    for item in selected:
        sample = next(s for s in samples if s['item_id'] == item)
        snapshot = Snapshot(OUT/'inputs'/('aer_execution' if item.startswith(('A208', 'A211')) else 'etf'))
        for role in ('candidate', 'control', 'reverse'):
            account = sample['accounts'][role]
            aid = account['account_id']
            if aid in seen:
                records.append({'item_id': item, 'role': role, 'account_id': aid, 'reuse_verified_in_this_run': True})
                continue
            started = time.perf_counter()
            books = tables(store, account)
            targets = books['frozen_targets'].set_index('formation_date')
            cash = account['identity']['initial_cash']
            assert snapshot.identity == account['identity']['sources']['etf']
            if item.startswith(('A208', 'A211')):
                a = ActualDailyETF(snapshot, targets, cash, {})
                amounts = snapshot.table('capacity_amounts').copy()
                amounts.trade_date = pd.to_datetime(amounts.trade_date)
                a.adv = amounts.pivot(index='trade_date', columns='ts_code', values='amount').sort_index().rolling(20, min_periods=20).mean()*1000.
                marks = snapshot.table('execution_marks').copy()
                marks.trade_date = pd.to_datetime(marks.trade_date)
                def panel(field):
                    return marks.pivot(index='trade_date', columns='ts_code', values=field).reindex(index=targets.index, columns=targets.columns)
                a.session = {'clock': 'first_tradable_print', 'eligible': panel('eligible').eq(True),
                             'valuation_open': panel('valuation_open'), 'valuation_close': panel('valuation_close')}
                audit = a.audit(books, targets, account['identity']['cost'])
            else:
                with original(store, sample, 'etf') as (module, _):
                    inputs = module.build(snapshot)
                quotes = {k: v.reindex(index=targets.index, columns=targets.columns) for k, v in inputs['quotes'].items()}
                audit = audit_etf_account(books, targets, quotes, initial_cash=cash)
                dividends, splits, basis = etf.actions(snapshot, list(targets.columns))
                dividends = dividends[pd.to_datetime(dividends.record_date).isin(targets.index)].copy()
                splits = [e for e in splits if pd.Timestamp(e['record_date']) in targets.index and pd.Timestamp(e['effective_date']) in targets.index]
                audit['sources'] = etf_sources(books, dividends, splits, basis)
            assert audit['status'] == 'passed' and audit['sources']['status'] == 'passed'
            records.append({'item_id': item, 'role': role, 'account_id': aid, 'manifest_sha256': account['manifest_sha256'],
                            'audit': audit, 'seconds': time.perf_counter()-started,
                            'tables_verified': list(books), 'replays': 0})
            seen.add(aid)
            print(item, role, 'complete audit passed', flush=True)
            write_json(OUT/(args.stage+'-account-audits.json'), records)


if __name__ == '__main__':
    main()
