"""Verify FIRE68 budget changes and bond rotations from saved original accounts."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261001-b-10')
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'
OUT = CHILD / 'artifacts/research-sessions' / RUN
BONDS = ['511010.SH', '511260.SH']
cache = RunStore(OUT / 'campaign/_accounts')
results = {}
refs = []
for item in ['FIRE68-03', 'FIRE68-05']:
    path = OUT / 'campaign/bank_fire_cashflow/items' / item / 'result.json'
    results[item] = read_json(path)
    refs.append(reference(path))

def load(item, role):
    ref = results[item]['accounts'][role]
    tables, _ = cache.load_account(ref['account_id'], ref['identity'], required=True)
    return tables, ref

switches, duplicate_controls = [], []
for suffix in ['', '_cost', '_delay', '_withdrawal', '_withdrawal_cost']:
    tables, ref = load('FIRE68-05', 'candidate' + suffix)
    frozen, orders = tables['frozen_targets'], tables['orders']
    weights = frozen[frozen.ts_code.isin(BONDS)].pivot(index='formation_date', columns='ts_code', values='target_weight')
    active = weights.loc[weights.index >= pd.Timestamp('2022-07-06')]
    favored = active.idxmax(axis=1)
    changed = favored[favored.ne(favored.shift())].iloc[1:]
    assert len(changed) == 2
    for day, bond in changed.items():
        fills = orders[(orders.formation == day) & orders.ts_code.isin(BONDS)]
        assert len(fills) == 2 and (fills.status == 'filled').all()
        sums = fills.groupby('ts_code').fill_quantity.sum()
        other = next(code for code in BONDS if code != bond)
        assert sums[bond] > 0 and sums[other] < 0
        trade_day = fills.trade_date.max()
        positions = tables['positions'].query('trade_date == @trade_day and ts_code in @BONDS')
        nav = float(tables['daily_equity'].loc[tables['daily_equity'].trade_date == trade_day, 'nav_cny'].iloc[0])
        actual_weights = (positions.set_index('ts_code').market_value / nav).to_dict()
        assert actual_weights[bond] > actual_weights[other]
        switches.append({'role': 'candidate' + suffix, 'formation': str(day.date()),
            'execution': str(trade_day.date()), 'favored_bond': bond,
            'filled_quantities': sums.to_dict(), 'actual_close_nav_weights': actual_weights})
    control = results['FIRE68-05']['accounts']['control' + suffix]
    extra = results['FIRE68-05']['accounts']['extra' + suffix]
    assert control['account_id'] == extra['account_id']
    duplicate_controls.append({'suffix': suffix, 'account_id': control['account_id']})

budget = []
for role in ['candidate', 'control', 'parent', 'extra']:
    tables, ref = load('FIRE68-03', role)
    ft = tables['frozen_targets']
    stock_weight = ft[~ft.ts_code.isin(BONDS)].groupby('formation_date').target_weight.sum()
    daily = tables['daily_equity'].set_index('trade_date')
    records = []
    for day, weight in stock_weight.items():
        orders = tables['orders'].loc[tables['orders'].formation == day]
        assert len(orders)
        execution = orders.trade_date.min()
        p = tables['positions'].loc[(tables['positions'].trade_date == execution) & ~tables['positions'].ts_code.isin(BONDS)]
        records.append({'formation': str(day.date()), 'target_stock_weight': float(weight),
                        'execution': str(execution.date()), 'actual_stock_market_value_cny': float(p.market_value.sum()),
                        'actual_stock_nav_weight': float(p.market_value.sum() / daily.loc[execution, 'nav_cny'])})
    budget.append({'role': role, 'account_id': ref['account_id'], 'records': records})
c = budget[0]['records']
assert len(c) == 17 and all(abs(x['target_stock_weight'] - .5) < 1e-9 for x in c[:2])
assert sum(abs(x['target_stock_weight'] - .4) < 1e-9 for x in c[2:-1]) == 12
assert sum(abs(x['target_stock_weight'] - .5) < 1e-9 for x in c[2:-1]) == 2
assert c[-1]['formation'] == '2025-12-19' and abs(c[-1]['target_stock_weight'] - .5) < 1e-9
target = ROOT / 'reports/fire-ten-rounds-20261001-b/receipts/round-10/allocation-realization-check.json'
assert not target.exists()
write_json(target, {'run_id': RUN, 'bond_switches': switches, 'identical_control_and_extra_accounts': duplicate_controls,
    'budget_roles': budget, 'refs': refs, 'parent_account_replays': 0,
    'scope': 'Saved frozen targets, actual orders and actual close holdings; two post-warmup bond direction changes in all five scenarios. Budget proxy is not actual account cash and the final zero-duty 50% setting is neutral.'})
store = CentralStore()
refs += [reference(target), reference(Path(__file__))]
store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
print('Original allocation paths verified:', len(switches), 'bond switches;', len(budget), 'budget roles;',
      len(duplicate_controls), 'identical control/extra scenario accounts', flush=True)
