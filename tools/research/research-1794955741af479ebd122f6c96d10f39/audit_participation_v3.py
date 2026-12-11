"""Read native non-Base books against every frozen version-2 role declaration."""
from pathlib import Path
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.implementation import inspect_participation
from study_v3 import OUT, REPORT

pre = read_json(OUT/'target-preflight-v3.json')
cache = RunStore(OUT/'campaign/_accounts')
rows = []
for i in range(1, 6):
    item = f'FIRE57-{i:02}'
    result = read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    for role, ref in result['accounts'].items():
        check = pre[item]['implementation'][role.split('_')[0]]
        assert ref['identity']['targets'] == check['targets_sha256'], (item,role,'target identity')
        assert check['status'] == 'passed'
        tables, _ = cache.load_account(ref['account_id'], ref['identity'], required=True)
        actual = inspect_participation(tables, check, int(ref['identity']['delay']))
        stock_orders = tables['orders']
        stock_orders = stock_orders[stock_orders.fill_quantity.ne(0) & ~stock_orders.ts_code.isin(['511010.SH','511260.SH'])]
        targets = tables['frozen_targets']
        stock_targets = targets[~targets.ts_code.isin(['511010.SH','511260.SH'])]
        names = stock_targets.groupby('formation_date').ts_code.apply(set)
        switches = sum(x != y for x,y in zip(names.iloc[1:],names.iloc[:-1]))
        assert len(stock_orders) > 0 and switches > 0
        assert actual['status'] == 'passed', (item,role,actual)
        rows.append({'item_id':item,'role':role,'account_id':ref['account_id'],
                     'target_sha256':check['targets_sha256'],'implementation':actual,
                     'stock_fills':len(stock_orders),'stock_target_switches':switches})
result = {'scope':'Every candidate, control, reverse and parent native role; actual original books and frozen v2 target calendars',
          'roles':len(rows),'all_passed':True,'rows':rows}
assert len(rows)==80
write_json(OUT/'all-role-participation.json',result)
write_json(REPORT/'receipts/all-role-participation-summary.json',
           {'roles':len(rows),'all_passed':True,
            'minimum_bond_holding_days':min(v['holding_days'] for r in rows for v in r['implementation']['required_instruments'].values()),
            'minimum_stock_fills':min(r['stock_fills'] for r in rows),
            'minimum_stock_target_switches':min(r['stock_target_switches'] for r in rows),
            'detail_path':str(OUT/'all-role-participation.json')})
print(result['roles'], 'role participation passed')

