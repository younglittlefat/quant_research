"""Compact native-account matrix; role paths, canonical IDs, and cache origin stay separate."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
root=Path.cwd().resolve();run='research-dbb40c97f2bd47c9bcc902bb4f8ed928'
art=root/'artifacts/research-sessions'/run;report=root/'reports'/run
rows=[];paths=[];unique=set()
for d in read_json(art/'active-designs.json')['definitions']:
    item=d['item_id'];folder=art/'candidates'/item;out=folder/'evaluation'
    result=read_json(out/'result.json');review=read_json(out/'development-review.json')
    accounts=read_json(out/'accounts.json');audit=read_json(report/'candidates'/item/'mechanism-audit.json')
    assert result['descriptive_comparison_complete'] and len(accounts)==9
    assert (report/'candidates'/item/'economic-review.json').is_file()
    scenarios={}
    for scenario in ('normal','cost','delay'):
        scenarios[scenario]={role:{
            'annual_return':review['roles'][role+':'+scenario]['metrics']['annual_return'],
            'annual_volatility':review['roles'][role+':'+scenario]['metrics']['annual_volatility'],
            'max_drawdown':review['roles'][role+':'+scenario]['metrics']['max_drawdown'],
            'mean_cash_weight':review['roles'][role+':'+scenario]['mean_cash_weight'],
            'fees_cny':review['roles'][role+':'+scenario]['fees_cny'],
            'filled_orders':review['roles'][role+':'+scenario]['filled_orders']}
            for role in ('information','matched','deployed')}
        for other in ('matched','deployed'):
            scenarios[scenario]['gap_to_'+other]=review['comparisons'][other+':'+scenario]['annual_return_gap']
    for role,a in accounts.items():
        unique.add(a['account_id'])
        paths.append({'item_id':item,'role':role,'account_id':a['account_id'],
                      'reused':bool(a['reused']),'cache_origin':a['cache_origin'],
                      'manifest_sha256':a['manifest_sha256']})
    rows.append({'item_id':item,'kind':d['kind'],'allocation':d['allocation'],
                 'classification':d['classification'],'trial_id':d['trial_id'],'status':result['status'],
                 'target_events':{other:result['target_activity'][other]['interventions']
                                  for other in ('matched','deployed')},
                 'native_gates':{key:{'target_events':g['evidence']['interventions'],
                                      'effective_filled_events':g['evidence']['effective_interventions'],
                                      'active_return_days':g['evidence']['active_days'],
                                      'power_for_1pp':g['evidence']['power_planning']['power_for_1pp'],
                                      'passed':g['passed']}
                                 for key,g in result['gates'].items()},
                 'scenarios':scenarios,
                 'required_native':{key:value['required'] for key,value in audit['native_scenarios'].items()},
                 'references':{'review':session.reference(report/'candidates'/item/'review.md'),
                               'result':session.reference(out/'result.json'),
                               'account_bundle':read_json(folder/'evaluation-receipt.json')['bundle']}})
representative=read_json(art/'representative/delivery/representative.json')
assert len(representative['account_refs'])==1
rep=representative['account_refs'][0]
receipt={'run_id':run,'formal_comparisons':len(rows),'formal_role_paths':len(paths),
         'formal_unique_account_ids':len(unique),
         'formal_new_role_paths':sum(not x['reused'] for x in paths),
         'formal_reused_role_paths':sum(x['reused'] for x in paths),
         'representative_paths':1,'representative_unique_account_ids':1,
         'representative_reused':bool(rep['reused']),'representative_account_id':rep['account_id'],
         'all_formal_and_representative_unique_account_ids':len(unique|{rep['account_id']}),
         'registered_comparison_attempts':len(rows),'zero_account_prescreens':0,
         'rows':rows,'account_paths':paths,
         'scope':'Five complete nine-role native bundles. Registered comparison attempts and completed candidates are five; no repaired or partial attempts. Account role paths, canonical IDs and new/reused flags are distinct. Representative is separate and does not count N.'}
assert len(rows)==5 and len(paths)==45
write_json(report/'receipts/economic-matrix.json',receipt)
print(json.dumps({k:receipt[k] for k in ('formal_comparisons','formal_role_paths','formal_unique_account_ids',
                                         'formal_new_role_paths','formal_reused_role_paths',
                                         'all_formal_and_representative_unique_account_ids')},ensure_ascii=False))
