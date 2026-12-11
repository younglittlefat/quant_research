from common import *
import json,sys
f=ART/'candidates'/('AER248-%02d'%int(sys.argv[1]));v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json');b={}
for role in read_json(f/'providers-final.json'):
 b[role]={s:{**v['roles'][role+':'+s]['metrics'],'fee':v['roles'][role+':'+s]['fees_cny'],'fills':v['roles'][role+':'+s]['filled_orders'],'cash':v['roles'][role+':'+s]['mean_cash_weight']} for s in ('normal','cost','delay')}
p=v['account_summary']['roles']['information:normal']['periods'];q=v['account_summary']['roles']['matched:normal']['periods'];print(json.dumps({'roles':b,'info_periods':p,'matched_new':q['new_rule'],'gates':{k:{'passed':x['passed'],**x['evidence']} for k,x in r['gates'].items()},'bad':v['bad_windows']['matched:normal']},ensure_ascii=False))
