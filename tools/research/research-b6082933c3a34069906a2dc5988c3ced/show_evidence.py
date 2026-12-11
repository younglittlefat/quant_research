"""Compact display of already generated economic evidence, no replay."""
from operations import *
def main(index):
 d=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];out=ART/'candidates'/d['item_id']/'evaluation';v=read_json(out/'development-review.json');a=read_json(REPORT/'candidates'/d['item_id']/'mechanism-audit.json');g=read_json(out/'result.json')
 for key,row in v['roles'].items():
  if key.startswith('deployed:'):continue
  print(key,{**row['metrics'],'fees':row['fees_cny'],'cash':row['mean_cash_weight'],'orders':row['filled_orders']})
  if key.endswith(':normal'):
   print('annual',row['annual_regimes']);print('pnl',row['asset_pnl_cny']);print('weights',row['mean_asset_weights']);print('new',a['rows'][key]['carriers']);print('costcomponents',{k:z for k,z in a['rows'][key].items() if k.endswith('_cny')})
 print('comparison',{k:{x:z for x,z in row.items() if x not in ['candidate','control']} for k,row in v['comparisons'].items()});print('bad',v['bad_windows'])
 for k,z in g['gates'].items():
  e=z['evidence'];print('gate',k,z['passed'],e['interventions'],e['effective_interventions'],e['active_days'],e['power_planning'])
 print('stop',g['stop_stage'])
if __name__=='__main__':main(sys.argv[1])
