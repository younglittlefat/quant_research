from pathlib import Path
import json
p=Path('artifacts/research-sessions/research-47c857de41fc4649acc0af245b2c6426/candidates/AER222-01/evaluation')
v=json.loads((p/'development-review.json').read_text(encoding='utf-8'));r=json.loads((p/'result.json').read_text(encoding='utf-8'))
print('review keys',v.keys());print('account_summary keys',v['account_summary'].keys())
for k,row in v['roles'].items():
 print(k,{x:row.get(x) for x in ['metrics','fees_cny','mean_cash_weight','filled_orders']})
 if k.endswith(':normal'):print('pnl',row['asset_pnl_cny'],'weights',row['mean_asset_weights'],'years',row['annual_regimes'])
print('pairs',v['comparisons']);print('bad',v['bad_windows'])
print('activity',r['target_activity'])
print('implementation',r['required_sleeve_participation'])
print('gates',{k:{'passed':g['passed'],'checks':g['checks'],'n':g['evidence']['interventions'],'fill':g['evidence']['effective_interventions'],'days':g['evidence']['active_days'],'power':g['evidence']['power_planning']} for k,g in r['gates'].items()})
print('summary sample',json.dumps(v['account_summary'],ensure_ascii=False)[:7000])
