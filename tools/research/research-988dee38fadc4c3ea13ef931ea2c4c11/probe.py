from common import *
from copy import deepcopy
import numpy as np,pandas as pd,json
from quant_research.adapters.storage import Snapshot
from quant_research.continuity.execution import prepare
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity,required_sleeve_feasibility
P=provider();l=MySQLResearchLedger(LANE,workspace=ROOT);defs=read_json(ART/'frozen-designs.json');source=read_json(ART/'source-audit.json');mandate=read_json(ART/'contract.json')
def panel(key):
 x=pd.read_parquet(source[key]['path']).set_index('trade_date');x.index=pd.to_datetime(x.index);return x
returns=panel('returns_ref');observed=panel('observed_ref');panels=P.quote_panels(pd.read_parquet(source['quote_ref']['path']))
request={'lane':LANE,'mandate':mandate,'window':defs['window'],'constraints':mandate['constraints'],'execution':mandate['execution'],'require_dependency_modules':True}
with session.session_scope(l) as timer,timer.stage('return_blind_target_probe'),Snapshot.reuse_scope():
 l.preflight();basep=prepare(mandate['benchmarks']['deployed'],request,ROOT,role='deployed');base=basep['targets'];assert base.shape==(609,44);rows=[];parents=[]
 for d in defs['definitions']:
  folder=ART/'candidates'/d['item_id'];providers=read_json(folder/'providers.json');prepared={'deployed':basep}
  for role in ('information','matched','fixed'):prepared[role]=prepare(providers[role],request,ROOT,role=role)
  targets={r:x['targets'] for r,x in prepared.items()};roles={};start=prepared['information']['details']['implementation']['signal_start'];receipts={r:x['details']['receipt'] for r,x in prepared.items() if r!='deployed'}
  for role in ('information','matched','fixed'):
   x=prepared[role];t=x['targets'];required=P.REQUIRED[d['kind']][role];check=prepare_check(x['adapter'],t,x['details'],x['sessions'],mandate['constraints']);write_json(folder/('prepare-check-'+role+'.json'),check);assert check['status']=='passed',(d['item_id'],role,check)
   lots=required_sleeve_feasibility(t.loc[start:],x['adapter'].quotes['close'],50000,list(required));assert lots['passed'],(d['item_id'],role,lots)
   cut=417;short,_=P.generate(base.iloc[:cut],returns,observed,d['kind'],role,panels);assert short.equals(t.iloc[:cut]),(d['item_id'],role,'future prefix')
   positive={c:{'positive_target_days':int(t.loc[start:,c].gt(0).sum()),'first_positive_date':str(t.loc[start:,c].gt(0).idxmax().date()),'maximum_target_weight':float(t.loc[start:,c].max())} for c in required};assert all(v['positive_target_days'] for v in positive.values())
   roles[role]={'capital_feasibility':lots,'required_targets':positive,'prepare_check_ref':ref(folder/('prepare-check-'+role+'.json')),'signal_start':x['details']['implementation']['signal_start'],'mean_target_gross':float(t.loc[start:].sum(axis=1).mean()),'frozen_dependencies':x['_dependency_receipt']}
   receipts[role].to_parquet(folder/('target-receipt-'+role+'.parquet'),index=False);t.to_parquet(folder/('targets-'+role+'.parquet'))
  if d['kind'] in P.KINDS[:2]:
   oldkind='sector_diagonal_shrinkage' if d['kind']==P.KINDS[0] else 'style_estimated_continuation';old,_=P.PARENT.generate(base,returns,observed,oldkind,'information');assert old.equals(targets['matched']);parents.append({'item_id':d['item_id'],'old_kind':oldkind,'provider_ref':ref(OLD245),'cells':int(old.size),'maximum_absolute_gap':0.,'scope':'Exact frozen old implementation on same current source; not old artifact byte identity'})
  if d['kind']==P.KINDS[1]:
   rr=receipts['information'];valid=rr.loc[rr.risk_ready & rr.base_gross.gt(P.ZERO_TOL)];assert len(valid)>0 and valid.iloc[0].mid_share==.5 and not valid.iloc[0].updated
   zero=rr.loc[rr.risk_ready & rr.base_gross.le(P.ZERO_TOL)];assert not zero.updated.any()
  if d['kind']==P.KINDS[2]:
   assert all(receipts[r].base_fallback.equals(receipts['information'].base_fallback) for r in ('matched','fixed'))
   date=pd.Timestamp('2021-12-21');assert receipts['information'].set_index('formation_date').loc[date,'base_fallback']
  if d['kind']==P.KINDS[4]:
   ri=receipts['information'].set_index('formation_date');rm=receipts['matched'].set_index('formation_date');signaldiff=ri.risk_ready & ri.cn_share.ne(rm.cn_share);assert signaldiff.any() and ri.loc[signaldiff,'only_possible_difference'].all()
  activity={r:target_activity(targets['information'],targets[r],mandate['criteria']) for r in ('deployed','matched','fixed')};diff={r:float((targets['information']-targets[r]).abs().to_numpy().max()) for r in ('matched','fixed')};assert all(x>1e-6 for x in diff.values()),(d['item_id'],diff)
  row={'item_id':d['item_id'],'signal_start':start,'roles':roles,'target_activity':activity,'maximum_candidate_control_gap':diff,'fallback_days':int(receipts['information'].base_fallback.sum()),'prefix_invariant':True,'candidate_accounts':0,'source_ref':ref(ART/'source-audit.json')};write_json(folder/'target-probe.json',row);rows.append(row)
  plan=read_json(folder/'probe-plan.json');direction=read_json(folder/'direction-input.json');card=deepcopy(plan['feasibility']);card.update(decision='proceed_historical',effective_events=int(activity['matched']['interventions']),effective_events_unit='event_blocks_v2 target events, not actual fills/power',reason='All frozen role/source/causal prefix/first-positive lots pass; scientific12/42/power unchanged, full descriptive comparison');assert card['effective_events']>0;card=assess_feasibility(card,workspace=ROOT);plan['feasibility']=card;direction['feasibility']=card
  plan['data_refs'] += [ref(folder/'target-probe.json'),ref(Path(__file__)),*[ref(folder/('target-receipt-'+r+'.parquet')) for r in ('information','matched','fixed')]]
  write_json(folder/'plan-input.json',plan);write_json(folder/'providers-final.json',providers);write_json(folder/'direction-final.json',direction)
  print(json.dumps({'item_id':d['item_id'],'signal_start':start,'events':{r:x['interventions'] for r,x in activity.items()},'target_gap':diff,'lots_all_pass':True,'fallback_days':row['fallback_days'],'candidate_accounts':0},ensure_ascii=False),flush=True)
 write_json(ART/'target-audit-full.json',{'rows':rows,'parent_checks':parents,'source_preflight':basep['source_preflight'],'returns_computed':False});write_json(REPORT/'receipts/target-audit-summary.json',{'full_ref':ref(ART/'target-audit-full.json'),'rows':[{'item_id':x['item_id'],'signal_start':x['signal_start'],'events':{r:y['interventions'] for r,y in x['target_activity'].items()},'prefix_invariant':True,'all_lots_pass':True} for x in rows],'parent_checks':parents});write_json(ART/'active-designs.json',defs)