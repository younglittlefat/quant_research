from common import *
import sys,json
f=ART/'candidates'/('AER248-%02d'%int(sys.argv[1]));v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json')
print(json.dumps({'roles':{k:{'metrics':x['metrics'],'fee':x['fees_cny'],'fills':x['filled_orders'],'cash':x['mean_cash_weight'],'new_rule':v['account_summary']['roles'][k]['periods']['new_rule']} for k,x in v['roles'].items()},'bad':v['bad_windows'],'gates':{k:{'passed':x['passed'],'evidence':x['evidence']} for k,x in r['gates'].items()}},ensure_ascii=False))
