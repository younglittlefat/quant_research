"""Independent checks of original saved accounts, with no account execution."""
import argparse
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
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    contract = json.loads(args.contract.read_bytes())
    workspace = Path(__file__).resolve().parents[2]
    assert contract['original_definition']['lane'] == 'financial_sector_tactical_allocation'
    store, seen, records = CentralStore(), {}, []
    prices_ref = contract['inputs']['prices']
    prices = pd.read_parquet(store.resolve(prices_ref['sha256']))
    prices.trade_date = pd.to_datetime(prices.trade_date)
    with fsta_engine(contract, workspace) as sources:
        cls = sys.modules['quant_research.lanes.fsta'].FSTAResearch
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
                    engine = cls.__new__(cls)
                    engine.prices, engine.initial_cash = prices, account['identity']['initial_cash']
                    engine.calendar = pd.DatetimeIndex(sorted(prices.trade_date.unique()))
                    audit = engine.audit(books, books['frozen_targets'], account['identity']['cost'])
                    row.update(audit=audit, tables_verified=list(books),
                               status='passed' if audit['status'] == 'passed' else 'failed')
            except Exception:
                row.update(status='failed', error=traceback.format_exc())
            row['seconds'] = time.perf_counter()-started
            row = json_value(row)
            seen[account['account_id']] = row
            freeze_json(args.output/(role.replace(':', '_')+'.json'), row)
            records.append(row)
            print(role, row['status'], row.get('error', '')[-400:], flush=True)
    freeze_json(args.output/'summary.json', {'item_id': contract['item_id'],
        'contract_sha256': file_hash(args.contract), 'verifier_sha256': file_hash(Path(__file__)),
        'shared_runtime': runtime_identity(), 'environment': environment_identity(),
        'frozen_audit_dependencies': sources, 'prices_ref': prices_ref, 'records': records,
        'unique_accounts': len(seen), 'passed_unique_accounts': sum(r['status'] == 'passed' for r in seen.values()),
        'account_replays': 0, 'scope': 'complete original saved books and frozen independent audit; historical source limitations unchanged'})
    raise SystemExit(0 if all(r['status'] == 'passed' for r in records) else 1)


if __name__ == '__main__':
    main()
