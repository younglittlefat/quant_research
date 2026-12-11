"""Bounded engineering admission; no Top10 selection or formal research result."""
import ast
from pathlib import Path
import time
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, write_json, file_hash
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_reference import FIREReference
from quant_research.markets import cash_account
from quant_research.runner import account_identity, execute_account

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/round6-fire/base-engineering-v3'
SNAPSHOT = 'D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'


def main():
    context = Context(SNAPSHOT)
    adapter = FIREReference(context, start='2019-01-02', end='2019-01-31')
    targets, details = adapter.base_targets()
    source = ROOT/'tools/verify_legacy_parity.py'
    original = next(n for n in ast.parse(source.read_text(encoding='utf-8')).body
                    if isinstance(n, ast.ClassDef) and n.name == 'DeployedBasePolicy')
    namespace = {}
    exec(compile(ast.Module(body=[original], type_ignores=[]), str(source), 'exec'), namespace)
    original_policy = namespace['DeployedBasePolicy']
    cache, expected = RunStore(OUT/'actual'), RunStore(OUT/'original-policy')
    scenarios = {'normal': (1., 1, False), 'cost': (2., 1, False), 'delay': (1., 2, False),
                 'withdrawal': (1., 1, True), 'withdrawal_cost': (2., 1, True),
                 'withdrawal_delay': (1., 2, True)}
    cache.freeze('plan.json', {'scope': 'engineering January 2019 only; no research comparison or Top10 ranking',
                              'start': adapter.start, 'end': adapter.end, 'capital': adapter.initial_cash,
                              'snapshot': adapter.sources, 'original_policy_ref': reference(source),
                              'scenarios': scenarios})
    preflight = adapter.preflight(targets, details)
    failures = []
    for label, kwargs in [('old_50k', {'initial_cash': 50000}), ('beyond_coverage', {})]:
        try:
            bad = FIREReference(Context(SNAPSHOT, **kwargs), start='2019-01-02',
                                end='2026-09-18' if label == 'beyond_coverage' else '2019-01-31')
            bad.preflight(*bad.base_targets())
        except Exception as exc:
            failures.append({'case': label, 'status': 'correctly_rejected', 'error': str(exc)})
        else:
            raise AssertionError('required negative case was admitted: '+label)
    cache.freeze('preflight.json', {'status': 'passed', 'million': preflight, 'negative_cases': failures})
    receipts = []
    for label, (cost, delay, withdrawal) in scenarios.items():
        started = time.monotonic()
        identity = account_identity(adapter, targets, details, cost=cost, delay=delay, withdrawal=withdrawal)
        account_id = canonical_hash(identity)
        values, ref = execute_account(adapter, cache, cache, account_id, identity, targets, details,
                                       cost=cost, delay=delay, withdrawal=withdrawal)
        tables, _ = cache.load_account(account_id, identity, required=True)
        expected_id = 'original-policy-'+label
        if expected.load_account(expected_id, identity) is None:
            control = cash_account.replay(adapter.market, original_policy(targets),
                                           initial_cash=adapter.initial_cash, start=adapter.start, end=adapter.end,
                                           cost_multiple=cost, delay=delay, withdrawal=withdrawal,
                                           execution_units=adapter.execution_units)
            audit = adapter.audit(control, targets, cost)
            for table in control.values():
                if isinstance(table, pd.DataFrame) and not len(table.columns):
                    table.columns = pd.Index([], dtype='object')
            control['frozen_targets'], control['formation_receipt'] = targets, details['receipt']
            expected.save_account(expected_id, control, identity, audit)
        control, _ = expected.load_account(expected_id, identity, required=True)
        for name in tables:
            pd.testing.assert_frame_equal(tables[name], control[name], check_exact=True)
        daily = tables['daily_equity']
        receipts.append({'scenario': label, 'account': ref, 'comparison': '9 tables exact',
                         'metrics': metrics(daily.daily_return), 'withdrawn_cny': float(daily.withdrawal_cny.sum()),
                         'cost_cny': float(daily.cost_cny.sum()), 'unmet_withdrawal_cny': float(daily.unmet_withdrawal_cny.sum()),
                         'held': sorted(set(tables['positions'].loc[tables['positions'].position_after.gt(0), 'ts_code'])),
                         'elapsed_seconds': time.monotonic()-started})
        write_json(OUT/'results.json', receipts)
        print(label, 'exact parity', len(daily), 'sessions', flush=True)
    normal = receipts[0]['account']
    rep = validate_delivery(lambda: {'adapter': adapter, 'targets': targets, 'details': details},
                            root=OUT/'representative', reference_root=expected.root,
                            reference_account={'account_id': 'original-policy-normal', 'identity': normal['identity']},
                            cost=1., delay=1, store=CentralStore(),
                            bindings={'source_identity': adapter.sources, 'policy': reference(source),
                                      'window': adapter.session, 'scope': 'engineering representative only'})
    write_json(ROOT/'reports/round6-fire/receipts/base-engineering.json',
               {'status': 'passed', 'scope': '2019 January engineering only; formal matrix not run',
                'representative_ref': rep, 'results_ref': reference(OUT/'results.json'),
                'normal_identity': normal['identity'], 'new_research_candidates': 0})
    print('representative archive/readback passed', flush=True)


if __name__ == '__main__':
    main()
