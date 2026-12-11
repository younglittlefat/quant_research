from pathlib import Path
import json,sys
RUN='research-47c857de41fc4649acc0af245b2c6426';item='AER222-'+sys.argv[1].zfill(2)
p=Path('artifacts/research-sessions')/RUN/'candidates'/item/'evaluation'
v=json.loads((p/'development-review.json').read_text(encoding='utf-8'))
r=json.loads((p/'result.json').read_text(encoding='utf-8'))
for variant in ('normal','cost','delay'):
 for role in ('information','deployed','matched'):
  row=v['roles'][role+':'+variant];m=row['metrics']
  print(variant,role,'annual',round(m['annual_return']*100,3),'vol',round(m['annual_volatility']*100,3),'dd',round(m['max_drawdown']*100,3),'sharpe',round(m['sharpe'],3),'fee',round(row['fees_cny'],2),'cash',round(row['mean_cash_weight']*100,3),'orders',row['filled_orders'])
for role in ('information','matched'):
 row=v['roles'][role+':normal']
 print(role,'pnl',row['asset_pnl_cny'],'year',row['annual_regimes'])
 a=v['account_summary']['roles'][role+':normal']
 for period in ('full_cohort','new_rule'):
  s=a['periods'][period]
  print(role,period,'calendar',s['start'],s['sessions'],'cash',round(s['mean_cash_weight']*100,3),'weights',{k:round(x*100,3) for k,x in s['mean_asset_weights'].items()},'pnl',{k:round(x,2) for k,x in s['asset_pnl_cny'].items()},'fee',round(s['native_flow_totals'].get('commission_cny',0),2),'concentration',round((s['largest_absolute_contribution_share'] or 0)*100,2))
for key,pair in v['comparisons'].items():print('pair',key,'annual_pp',round(pair['annual_return_gap']*100,3),'vol_pp',round(pair['volatility_increment']*100,3),'dd_pp',round(pair['drawdown_increment']*100,3))
print('bad',v['bad_windows'])
print('activity',{k:{'events':x['interventions'],'days':x['target_active_days']} for k,x in r['target_activity'].items()})
print('implementation',{k:{'passed':x['passed'],'required':x['required_instruments']} for k,x in r['required_sleeve_participation'].items() if k.endswith(':normal')})
print('gates',{k:{'pass':x['passed'],'n':x['evidence']['interventions'],'filled':x['evidence']['effective_interventions'],'days':x['evidence']['active_days'],'power':round((x['evidence']['power_planning']['power_for_1pp'] or 0)*100,3)} for k,x in r['gates'].items()})
print('stop',r['stop_stage'])
