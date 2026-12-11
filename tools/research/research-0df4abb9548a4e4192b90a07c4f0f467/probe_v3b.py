"""Return-blind target checks and legal executable plan finalization."""
from copy import deepcopy
from pathlib import Path
import json,sys
import pandas as pd,numpy as np
ROOT=Path.cwd().resolve();RUN='research-0df4abb9548a4e4192b90a07c4f0f467';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import Snapshot,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.lanes import aer_actual
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity,required_sleeve_feasibility
from provider import generate as original_generate
from provider_v3 import REQUIRED
from provider_v3 import generate as cash_generate
ref=session.reference
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);m=read_json(ART/'contract.json');defs=read_json(ART/'frozen-designs-v3.json')
with session.session_scope(l) as timer,timer.stage('return_blind_target_probe'),Snapshot.reuse_scope():
 l.preflight();s=read_json(ART/'source-check.json')
 r=pd.read_parquet(s['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index)
 seen=pd.read_parquet(s['observed']['path']).set_index('trade_date');seen.index=pd.to_datetime(seen.index)
 base_p=aer_actual.prepare({'workspace':ROOT,'config':m['benchmarks']['deployed']['config'],'window':defs['window'],
   'constraints':m['constraints'],'execution':m['execution']})
 base=base_p['targets'];rows=[read_json(ART/'candidates'/f'AER230-{i:02d}'/'target-probe.json') for i in (1,2,3)]
 for d in defs['definitions'][3:]:
  generator=cash_generate if d['item_id']=='AER230-04' else original_generate
  targets,receipt=generator(base,r,seen,d['kind']);ready=receipt.loc[receipt.risk_ready,'formation_date']
  assert len(ready)>0
  start=pd.Timestamp(ready.iloc[0])
  # For these formulas, every signal reads the prefix of the full retained source.
  cut=417;short,_=generator(base.iloc[:cut],r,seen,d['kind'])
  roles={}
  for role,t in targets.items():
   assert t.iloc[:cut].equals(short[role]),'future suffix changed a prefix target'
   required=REQUIRED[d['kind']][role]
   details={'decisions':base_p['sessions'],'receipt':receipt,
    'implementation':{'version':2,'signal_start':start.date().isoformat(),
      'required_instruments':list(required),'participation':required}}
   check=prepare_check(base_p['adapter'],t,details,base_p['sessions'],m['constraints'])
   feas=required_sleeve_feasibility(t.loc[start:],base_p['adapter'].quotes['close'],
     m['execution']['initial_cash'],list(required))
   assert feas['passed'],(d['item_id'],role,feas)
   required_targets={code:{'positive_target_days':int(t.loc[start:,code].gt(0).sum()),
     'first_positive_date':str(t.loc[start:,code].gt(0).idxmax().date()),
     'maximum_target_weight':float(t.loc[start:,code].max())} for code in required}
   assert all(v['positive_target_days']>0 for v in required_targets.values())
   roles[role]={'prepare_check':check,'capital_feasibility':feas,
     'required_targets':required_targets,'mean_target_gross':float(t.loc[start:].sum(axis=1).mean())}
  activity={other:target_activity(targets['information'],base if other=='deployed' else targets['matched'],m['criteria'])
            for other in ['deployed','matched']}
  diff=float((targets['information']-targets['matched']).abs().to_numpy().max())
  assert diff>1e-6
  row={'item_id':d['item_id'],'signal_start':start.date().isoformat(),'roles':roles,
   'target_activity':activity,'maximum_candidate_control_gap':diff,
   'fallback_days':int(receipt.base_fallback.sum()),'prefix_invariant':True,'candidate_accounts':0}
  dest=ART/'candidates'/d['item_id'];receipt.to_parquet(dest/'target-probe-receipt.parquet',index=False)
  write_json(dest/'target-probe.json',row);rows.append(row)
  suffix='-v3' if d['item_id']=='AER230-04' else ''
  plan=read_json(dest/('probe-plan'+suffix+'.json'));providers=read_json(dest/('providers'+suffix+'.json'));direction=read_json(dest/('direction-input'+suffix+'.json'))
  card=deepcopy(plan['feasibility']);card.update(decision='proceed_historical',
    effective_events=int(activity['matched']['interventions']),
    effective_events_unit='event_blocks_v2 substantive target events versus frozen necessary control; fills and independent power still unknown',
    reason='Original source fields checked; actual causal target changes and first-positive lot feasibility observed without candidate returns. Native participation/fills and scientific gates remain separate.')
  assert card['effective_events']>0
  card=assess_feasibility(card,workspace=ROOT);plan['feasibility']=card;direction['feasibility']=card
  plan['data_refs'] += [ref(dest/'target-probe.json'),ref(CODE/'probe_v3b.py')]
  write_json(dest/'plan-input.json',plan);write_json(dest/'providers-final.json',providers);write_json(dest/'direction-final.json',direction)
  print(json.dumps({'item':d['item_id'],'signal_start':row['signal_start'],
    'target_events':{k:v['interventions'] for k,v in activity.items()},
    'required':{role:val['required_targets'] for role,val in roles.items()}},ensure_ascii=False),flush=True)
 write_json(REPORT/'receipts/actual-target-audit.json',
  {'rows':rows,'preflight':base_p['source_preflight'],'returns_computed':False})

 active=dict(defs)
 active['definitions']=[dict(x) for x in defs['definitions']]
 active['definitions'][0]['probe_plan_ref']=ref(ART/'candidates/AER230-01/probe-plan-v2.json')
 active['definitions'][3]['probe_plan_ref']=ref(ART/'candidates/AER230-04/probe-plan-v3.json')
 write_json(ART/'active-designs.json',active)
