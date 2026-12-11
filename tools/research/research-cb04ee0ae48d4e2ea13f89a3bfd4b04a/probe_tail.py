from common import *
from copy import deepcopy
import numpy as np,pandas as pd,json
from quant_research.adapters.storage import Snapshot
from quant_research.continuity.execution import prepare
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity,required_sleeve_feasibility
P=provider();l=MySQLResearchLedger(LANE,workspace=ROOT);defs=read_json(ART/'frozen-designs.json');source=read_json(ART/'source-audit.json');m=read_json(ART/'contract.json')
def panel(key):
 x=pd.read_parquet(source[key]['path']).set_index('trade_date');x.index=pd.to_datetime(x.index);return x
returns=panel('returns_ref');observed=panel('observed_ref');panels=P.quote_panels(pd.read_parquet(source['quote_ref']['path']))
request={'lane':LANE,'mandate':m,'window':defs['window'],'constraints':m['constraints'],'execution':m['execution'],'require_dependency_modules':True}
bad=ART/'candidates'/'AER247-04';bt={r:pd.read_parquet(bad/('targets-'+r+'.parquet')) for r in P.ROLES[P.KINDS[3]]};zero={'item_id':'AER247-04','candidate_accounts':0,'trial_registered':False,'reason':'Conditional versus unconditional80/20 portfolio downside loss yields exactly identical full609x44 targets; frozen increment falsifier fails before account. Not N or M.','maximum_gap':{r:float((bt['information']-bt[r]).abs().to_numpy().max()) for r in ('matched','fixed','local')},'failed_probe_command':ref(ART/'target-probe-repair01.command.json'),'preserved_source':ref(CODE/'probe.py')};write_json(bad/'zero-account-rejection.json',zero);write_json(REPORT/'candidates'/'AER247-04'/'zero-account-rejection.json',zero)
with session.session_scope(l) as timer,timer.stage('return_blind_target_probe'),Snapshot.reuse_scope():
 l.preflight();basep=prepare(m['benchmarks']['deployed'],request,ROOT,role='deployed');base=basep['targets'];assert base.shape==(609,44);rows=[read_json(ART/'candidates'/('AER247-%02d'%i)/'target-probe.json') for i in (1,2,3)]
 assert np.allclose(base.sum(axis=1),1.) and base.equals(pd.read_parquet(ART/'actual-base-targets.parquet'))
 for d in defs['definitions'][4:]:
  f=ART/'candidates'/d['item_id'];providers=read_json(f/'providers.json');prepared={'deployed':basep}
  for role in P.ROLES[d['kind']]:prepared[role]=prepare(providers[role],request,ROOT,role=role)
  targets={r:x['targets'] for r,x in prepared.items()};roles={};start=prepared['information']['details']['implementation']['signal_start'];receipts={r:x['details']['receipt'] for r,x in prepared.items() if r!='deployed'}
  for role in P.ROLES[d['kind']]:
   x=prepared[role];t=x['targets'];required=P.REQUIRED[d['kind']][role]
   check=prepare_check(x['adapter'],t,x['details'],x['sessions'],m['constraints']);write_json(f/('prepare-check-'+role+'.json'),check);assert check['status']=='passed',(d['item_id'],role,check['status'])
   lots=required_sleeve_feasibility(t.loc[start:],x['adapter'].quotes['close'],50000,list(required));write_json(f/('lot-check-'+role+'.json'),lots);assert lots['passed'],(d['item_id'],role,lots)
   short,_=P.generate(base.iloc[:417],returns,observed,d['kind'],role,panels);assert short.equals(t.iloc[:417]),(d['item_id'],role,'future prefix')
   roles[role]={'capital_feasibility':lots,'prepare_check_ref':ref(f/('prepare-check-'+role+'.json')),'signal_start':x['details']['implementation']['signal_start'],'mean_target_gross':float(t.loc[start:].sum(axis=1).mean()),'frozen_dependencies':x['_dependency_receipt']}
   receipts[role].to_parquet(f/('target-receipt-'+role+'.parquet'),index=False);t.to_parquet(f/('targets-'+role+'.parquet'))
  assert all(receipts[r].base_fallback.equals(receipts['information'].base_fallback) for r in P.ROLES[d['kind']])
  if d['kind']==P.KINDS[1]:
   assert receipts['information'].set_index('formation_date').loc[pd.Timestamp('2022-03-29'),'base_fallback']
  if d['kind']==P.KINDS[3]:
   assert receipts['information'].set_index('formation_date').loc[pd.Timestamp('2021-12-21'),'base_fallback']
  if d['kind']==P.KINDS[0]:
   old,_=P.generate(base,returns,observed,d['kind'],'matched',panels)
   assert old.equals(targets['matched'])
  activity={r:target_activity(targets['information'],targets[r],m['criteria']) for r in targets if r!='information'}
  diff={r:float((targets['information']-targets[r]).abs().to_numpy().max()) for r in targets if r not in ('deployed','information')}
  assert all(v>1e-6 for v in diff.values()),(d['item_id'],diff)
  row={'item_id':d['item_id'],'signal_start':start,'roles':roles,'target_activity':activity,'maximum_candidate_control_gap':diff,'fallback_days':int(receipts['information'].base_fallback.sum()),'prefix_invariant':True,'candidate_accounts':0,'source_ref':ref(ART/'source-audit.json')}
  write_json(f/'target-probe.json',row);rows.append(row)
  plan=read_json(f/'probe-plan-source-count-v2.json');direction=read_json(f/'direction-input-source-count-v2.json');card=deepcopy(plan['feasibility'])
  card.update(decision='proceed_historical',effective_events=int(activity['matched']['interventions']),effective_events_unit='original event_blocks_v2 target events only; not fills or power',reason='Frozen source/causal prefix/target difference/first-positive capital checks pass. Scientific12/42/power unchanged; full descriptive comparison.')
  assert card['effective_events']>0;card=assess_feasibility(card,workspace=ROOT);plan['feasibility']=card;direction['feasibility']=card
  plan['data_refs'] += [ref(f/'target-probe.json'),ref(Path(__file__)),ref(REPORT/'receipts/source-count-correction.json')]
  plan['data_refs'] += [ref(f/('target-receipt-'+r+'.parquet')) for r in P.ROLES[d['kind']]]
  write_json(f/'plan-input.json',plan);write_json(f/'providers-final.json',providers);write_json(f/'direction-final.json',direction)
  print(json.dumps({'item_id':d['item_id'],'signal_start':start,'events':{r:x['interventions'] for r,x in activity.items()},'target_gap':diff,'lots_passed':True,'fallback_days':row['fallback_days'],'candidate_accounts':0},ensure_ascii=False),flush=True)
 write_json(ART/'target-audit-full.json',{'rows':rows,'base_gross_one_days':609,'source_preflight':basep['source_preflight'],'returns_computed':False})
 write_json(REPORT/'receipts/target-audit-summary.json',{'full_ref':ref(ART/'target-audit-full.json'),'rows':[{'item_id':x['item_id'],'signal_start':x['signal_start'],'events':{r:y['interventions'] for r,y in x['target_activity'].items()},'prefix_invariant':True,'first_lots_passed':True} for x in rows]})
 active=deepcopy(defs);active['definitions']=[d for d in defs['definitions'] if d['item_id']!='AER247-04'];write_json(ART/'active-designs.json',active)