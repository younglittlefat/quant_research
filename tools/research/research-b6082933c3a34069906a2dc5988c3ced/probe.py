"""Return-blind actual target and prefix audit, then finalize source feasibility."""
from operations import *
from copy import deepcopy
import pandas as pd,numpy as np
from provider_v2 import generate,REQUIRED
from quant_research.lanes import aer_actual
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity,required_sleeve_feasibility
l=MySQLResearchLedger(LANE,workspace=ROOT);m=read_json(ART/'contract.json');defs=read_json(ART/'frozen-designs.json')
with session.session_scope(l) as timer,timer.stage('return_blind_actual_target_probe'),Snapshot.reuse_scope():
 l.preflight();s=read_json(ART/'source-check.json')
 r=pd.read_parquet(s['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index)
 seen=pd.read_parquet(s['observed']['path']).set_index('trade_date');seen.index=pd.to_datetime(seen.index)
 q=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes');amount=q.pivot(index='trade_date',columns='ts_code',values='raw_amount')
 p=aer_actual.prepare({'workspace':ROOT,'config':m['benchmarks']['deployed']['config'],'window':defs['window'],'constraints':m['constraints'],'execution':m['execution']})
 base=p['targets'];rows=[]
 for d in defs['definitions']:
  targets,receipt=generate(base,r,seen,amount,d['kind']);start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0]);roles={}
  # Prefix check keeps the public calendar and data library, but generation only consumes rows <= each date.
  cut=417;short,_=generate(base.iloc[:cut],r,seen,amount,d['kind'])
  for role,t in targets.items():
   assert t.iloc[:cut].equals(short[role]),'prefix differs'
   required=['511260.SH'] if d['kind']=='duration_rotation' and role=='matched' else REQUIRED[d['kind']]
   details={'decisions':p['sessions'],'receipt':receipt,'implementation':{'signal_start':start.date().isoformat(),'required_instruments':required}}
   check=prepare_check(p['adapter'],t,details,p['sessions'],m['constraints'])
   feas=required_sleeve_feasibility(t.loc[start:],p['adapter'].quotes['close'],50000.,required)
   assert feas['passed'],(d['item_id'],role,feas)
   pos={c:{'target_days':int(t.loc[start:,c].gt(0).sum()),'max_target_weight':float(t.loc[start:,c].max()),'max_initial_lot_equivalents':float((50000*t.loc[start:,c]/(100*p['adapter'].quotes['close'].reindex(t.loc[start:].index)[c])).max())} for c in required}
   roles[role]={'prepare_check':check,'required_feasibility':feas,'required_targets':pos,'risk_ceiling_passed':True,'mean_target_gross':float(t.loc[start:].sum(axis=1).mean())}
  activity=target_activity(targets['information'],targets['matched'],m['criteria']);assert (targets['information']-targets['matched']).abs().to_numpy().max()>1e-10
  row={'item_id':d['item_id'],'signal_start':start.date().isoformat(),'roles':roles,'control_target_activity':activity,'formation_rebalances':int(receipt.rebalance.sum()),'fallback_days':int(receipt.base_fallback.sum()),'prefix_invariant':True,'candidate_accounts':0}
  rows.append(row)
  dest=ART/'candidates'/d['item_id'];receipt.to_parquet(dest/'target-probe-receipt.parquet',index=False)
  write_json(dest/'target-probe.json',row)
  plan=read_json(dest/'probe-plan.json');providers=read_json(dest/'providers.json');direction=read_json(dest/'direction-input.json')
  for role in ['information','matched']:
   providers[role]['entrypoint']=ref(CODE/'provider_v2.py')
  plan['candidate']=providers['information'];plan['controls']={'matched':providers['matched']}
  card=deepcopy(plan['feasibility']);card.update(decision='proceed_historical',effective_events=int(activity['interventions']),effective_events_unit='actual20-session-sampled target-vector interventions versus the frozen necessary control;not fills,independent observations or power',reason='Inputs verified;bounded target probe finds real target differences and first-new-rule required lots feasible. Formal fill/activity/power and post-save required participation still evaluated unchanged.')
  assert card['effective_events']>0;card=assess_feasibility(card,workspace=ROOT);plan['feasibility']=card;direction['feasibility']=card
  plan['data_refs'] += [ref(dest/'target-probe.json'),ref(CODE/'provider_v2.py'),ref(CODE/'probe.py')]
  write_json(dest/'plan-input.json',plan);write_json(dest/'providers-final.json',providers);write_json(dest/'direction-final.json',direction)
  print(json.dumps({'item_id':d['item_id'],'start':row['signal_start'],'formations':row['formation_rebalances'],'target_interventions':activity['interventions'],'required':{k:v['required_targets'] for k,v in roles.items()}},ensure_ascii=False),flush=True)
 write_json(REPORT/'receipts/actual-target-audit.json',{'rows':rows,'preflight':p['source_preflight'],'returns_computed':False})
 write_json(REPORT/'receipts/preparation-correction.json',{'old_provider':ref(CODE/'provider.py'),'new_provider':ref(CODE/'provider_v2.py'),'stage':'Before actual candidate targets,registration or accounts','reason':'Code inspection found tuple column selection ambiguous for participation;use explicit list. Calendar prefix must use the known official whole calendar from the library index,not treat a partial evaluation end as month end. Full declared cohort boundaries are whole months;economic formula unchanged. Frozen old bytes and probe plans preserved.','candidate_accounts':0})
