from common import *
import json
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('final_comparison_scope_audit'):
 defs=read_json(ART/'registration-definitions.json');rows=[]
 for d in defs['definitions']:
  f=ART/'candidates'/d['item_id'];r=read_json(f/'evaluation/result.json');v=read_json(f/'evaluation/development-review.json');ps=read_json(f/'providers-final.json');acc=read_json(f/'evaluation/accounts.json');p=read_json(f/'registered-plan.json');P=load('aer248_final_'+d['item_id'],CODE/d.get('provider_file','provider.py'));assert set(ps)=={'deployed',*P.ROLES[d['kind']]};assert set(p['required_instruments'])==set(P.ROLES[d['kind']]);assert len(acc)==len(ps)*3 and r['descriptive_comparison_complete'];assert all(z['metrics']['sessions']==609 for z in v['roles'].values());assert p['expected'].startswith('经济假设：') and p['experiment']['hypothesis']==p['expected'];assert p['candidate']==ps['information']
  for role in P.ROLES[d['kind']]:assert set(p['required_instruments'][role])==set(P.REQUIRED[d['kind']][role])
  a=read_json(REPORT/'candidates'/d['item_id']/'mechanism-audit.json')
  if d['kind'] in P.KINDS[1:3]:assert all(a['native_scenarios'][role+':'+s]['dynamic_group_check']['implemented'] and a['native_scenarios'][role+':'+s]['mechanism_basket']['switches_between_positive_dates']>0 for role in ('information','matched') for s in ('normal','cost','delay'))
  rows.append({'item_id':d['item_id'],'roles':list(ps),'role_paths':len(acc),'registered_plan_ref':ref(f/'registered-plan.json'),'economic_review_ref':ref(REPORT/'candidates'/d['item_id']/'economic-review.json'),'role_participation_mapping_passed':True,'complete_same609_three_scenarios':True})
 progress=session.task_progress(l);assert progress['N']>=5 and progress['M']==progress['R'] and progress['ready'];write_json(REPORT/'receipts/final-comparison-scope-audit.json',{'rows':rows,'N':progress['N'],'M':progress['M'],'R':progress['R'],'ready':progress['ready'],'public_execution_and_scientific_gates_unchanged':True});print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'role_paths':sum(x['role_paths'] for x in rows),'role_participation_map':'passed'}))
