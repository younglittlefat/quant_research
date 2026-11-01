"""Independent checks of original saved accounts, with no account execution."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, json_value
from quant_research.continuity.execution import provider_dependencies
from quant_research.continuity.contracts import runtime_identity, environment_identity
from quant_research.core.experiment import canonical_hash
from composition_inventory import freeze_json
from signal_audit import tables


def fsta_engine(contract, workspace):
    """Only the original valuation inputs; never regenerate signal features."""
    dependencies = contract['original_computation_dependencies']
    modules = {'quant_research.'+name[:-3].replace('/', '.'): dependencies[name] for name in
               ('markets/weight_integrity.py', 'markets/weight_account.py',
                'lanes/fsta_definitions.py', 'lanes/fsta.py')}
    provider = {'entrypoint': dependencies['lanes/fsta.py'], 'dependency_modules': modules,
                'dependencies': list(modules.values()), 'dependency_mode': 'frozen'}
    return provider_dependencies(provider, workspace, strict=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--contract', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--snapshot-root', type=Path)
    args = parser.parse_args()
    contract = json.loads(args.contract.read_bytes())
    lane = contract['original_definition']['lane']
    if lane in ('bank_fire_cashflow', 'equity_market_neutral', 'adaptive_etf_rotation') and args.snapshot_root is None:
        parser.error('--snapshot-root is required for FIRE, EMN and AER original execution sources')
    args.output.mkdir(parents=True, exist_ok=False)
    verifier_copy = args.output/'verifier.py'
    verifier_copy.write_bytes(Path(__file__).read_bytes())
    verifier_sha256 = file_hash(verifier_copy)
    assert file_hash(Path(__file__)) == verifier_sha256, 'verifier changed before audit'
    freeze_json(args.output/'invocation.json', {'contract': str(args.contract),
        'contract_sha256': file_hash(args.contract), 'snapshot_root': str(args.snapshot_root) if args.snapshot_root else None,
        'verifier_sha256': verifier_sha256})
    workspace = Path(__file__).resolve().parents[2]
    store, seen, records = CentralStore(), {}, []
    if lane == 'financial_sector_tactical_allocation':
        source_refs = {'prices': contract['inputs']['prices']}
        prices = pd.read_parquet(store.resolve(source_refs['prices']['sha256']))
        prices.trade_date = pd.to_datetime(prices.trade_date)
        frozen = fsta_engine(contract, workspace)
    elif lane == 'trend_following':
        source_refs = {name: contract['inputs'][name] for name in ('request', 'quotes', 'events')}
        request = json.loads(store.resolve(source_refs['request']['sha256']).read_bytes())
        assets = request['constraints']['assets']
        quotes = pd.read_parquet(store.resolve(source_refs['quotes']['sha256']))
        quotes.trade_date = pd.to_datetime(quotes.trade_date)
        quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(assets)]
        events = [e for e in json.loads(store.resolve(source_refs['events']['sha256']).read_bytes()) if e['symbol'] in assets]
        ref = request['trial']['candidate']['config']['account_code_ref']
        dependency = {'path': str(store.resolve(ref['sha256'])), 'sha256': ref['sha256']}
        provider = {'entrypoint': dependency, 'dependencies': [dependency], 'dependency_mode': 'frozen',
                    'dependency_modules': {'_signal_adoption_original_account': dependency}}
        frozen = provider_dependencies(provider, workspace, strict=True)
    elif lane in ('bank_fire_cashflow', 'equity_market_neutral'):
        from quant_research.lanes.adapters import Context
        from quant_research.adapters.market_inputs import load_stock_market
        from quant_research.lanes.fire_complements import FIRERound6
        from quant_research.runner import code_identity
        context = Context(args.snapshot_root, initial_cash=contract['cohort']['initial_cash'])
        domains = ('fire', 'stocks') if lane == 'bank_fire_cashflow' else ('stocks',)
        source_refs = {}
        for domain in domains:
            snapshot = context.snapshot(domain)
            expected = contract.get('snapshot_identities', {}).get(domain, contract.get('snapshot_identity'))
            assert snapshot.identity == expected, 'execution snapshot differs from original contract'
            source_refs[domain] = {'identity': snapshot.identity,
                'manifest_sha256': file_hash(snapshot.root/'manifest.json'), 'root': str(snapshot.root)}
            for account in contract['accounts'].values():
                if domain in account['identity']['sources']:
                    assert account['identity']['sources'][domain] == snapshot.identity
        engine = (FIRERound6(context, start=contract['cohort']['start'], end=contract['cohort']['end'])
                  if lane == 'bank_fire_cashflow' else load_stock_market(context.snapshot('stocks')))
        frozen = nullcontext({'current_independent_audit_code': code_identity(),
                              'scope': 'current independent N on original immutable account identities and verified original execution sources'})
    elif lane == 'adaptive_etf_rotation':
        from quant_research.adapters.storage import Snapshot
        from quant_research.runner import code_identity
        from quant_research.lanes.aer_actual import ActualDailyETF
        snapshot = Snapshot(args.snapshot_root)
        assert all(a['identity']['sources']['etf'] == snapshot.identity for a in contract['accounts'].values())
        source_refs = {'etf': {'identity': snapshot.identity, 'root': str(snapshot.root),
                               'manifest_sha256': file_hash(snapshot.root/'manifest.json')}}
        amount = snapshot.table('capacity_amounts').copy()
        amount.trade_date = pd.to_datetime(amount.trade_date)
        adv = amount.pivot(index='trade_date', columns='ts_code', values='amount').sort_index().rolling(20, min_periods=20).mean()*1000.
        marks = snapshot.table('execution_marks').copy()
        marks.trade_date = pd.to_datetime(marks.trade_date)
        panels = {field: marks.pivot(index='trade_date', columns='ts_code', values=field)
                  for field in ('eligible', 'valuation_open', 'valuation_close')}
        frozen = nullcontext({'current_independent_audit_code': code_identity(),
                              'scope': 'current independent ETF N and frozen source snapshot; first tradable print'})
    else:
        raise ValueError('no saved-account audit configured for lane: '+lane)
    with frozen as sources:
        for role, account in contract['accounts'].items():
            row = {'role': role, 'account_id': account['account_id'],
                   'manifest_sha256': account['manifest_sha256'], 'account_replays': 0}
            started = time.perf_counter()
            try:
                manifest = json.loads(store.resolve(account['manifest_sha256']).read_bytes())
                assert manifest['identity'] == account['identity']
                assert canonical_hash(manifest['identity']) == account['account_id']
                if account['account_id'] in seen:
                    prior = seen[account['account_id']]
                    assert prior['manifest_sha256'] == account['manifest_sha256']
                    row.update(status=prior['status'], reused_verified_audit=True)
                else:
                    books = tables(store, {**account, 'tables': manifest['tables']})
                    if lane == 'financial_sector_tactical_allocation':
                        cls = sys.modules['quant_research.lanes.fsta'].FSTAResearch
                        engine = cls.__new__(cls)
                        engine.prices, engine.initial_cash = prices, account['identity']['initial_cash']
                        engine.calendar = pd.DatetimeIndex(sorted(prices.trade_date.unique()))
                        audit = engine.audit(books, books['frozen_targets'], account['identity']['cost'])
                    elif lane == 'trend_following':
                        audit = sys.modules['_signal_adoption_original_account'].audit(books, quotes, events,
                            cost=account['identity']['cost'], initial_cash=account['identity']['initial_cash'])
                    elif lane == 'bank_fire_cashflow':
                        audit = engine.audit(books, books['frozen_targets'], account['identity']['cost'])
                    elif lane == 'adaptive_etf_rotation':
                        targets = books['frozen_targets'].set_index('formation_date')
                        account_engine = ActualDailyETF(snapshot, targets, account['identity']['initial_cash'], {})
                        account_engine.adv = adv
                        account_engine.session = {'clock': 'first_tradable_print', **{
                            field: frame.reindex(index=targets.index, columns=targets.columns)
                            for field, frame in panels.items()}}
                        account_engine.session['eligible'] = account_engine.session['eligible'].eq(True)
                        audit = account_engine.audit(books, targets, account['identity']['cost'])
                    else:
                        from quant_research.core.audit import audit_cash_account
                        from quant_research.core.source_audit import cash_sources
                        audit = audit_cash_account(books, initial_cash=account['identity']['initial_cash'],
                                                   execution_units=account['identity'].get('execution_units', 'round_lot_100'))
                        audit['sources'] = cash_sources(books, engine, account['identity']['cost'])
                    row.update(audit=audit, tables_verified=list(books),
                               status='passed' if audit['status'] == 'passed' and
                                      audit.get('sources', {}).get('status', 'passed') == 'passed' else 'failed')
            except Exception:
                row.update(status='failed', error=traceback.format_exc())
            row['seconds'] = time.perf_counter()-started
            row = json_value(row)
            seen[account['account_id']] = row
            freeze_json(args.output/(role.replace(':', '_')+'.json'), row)
            records.append(row)
            print(role, row['status'], row.get('error', '')[-400:], flush=True)
    assert file_hash(Path(__file__)) == verifier_sha256, 'verifier changed during audit'
    freeze_json(args.output/'summary.json', {'item_id': contract['item_id'],
        'contract_sha256': file_hash(args.contract), 'verifier_sha256': verifier_sha256,
        'verifier_source': {'path': str(verifier_copy), 'sha256': verifier_sha256, 'bytes': verifier_copy.stat().st_size},
        'shared_runtime': runtime_identity(), 'environment': environment_identity(),
        'frozen_audit_dependencies': sources, 'source_refs': source_refs, 'records': records,
        'unique_accounts': len(seen), 'passed_unique_accounts': sum(r['status'] == 'passed' for r in seen.values()),
        'account_replays': 0, 'scope': 'complete original saved books, declared independent audit and original execution sources; historical source limitations unchanged'})
    raise SystemExit(0 if all(r['status'] == 'passed' for r in records) else 1)


if __name__ == '__main__':
    main()
