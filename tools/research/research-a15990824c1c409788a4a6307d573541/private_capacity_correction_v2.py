"""Zero-account target feasibility after an explicitly preserved private correction."""
from common import *
import pandas as pd
from study_v3 import make_adapter,CANDIDATES,pool_for
import study_v2
from quant_research.runner import frame_identity
from quant_research.adapters.storage import json_value

assert CANDIDATES==study_v2.CANDIDATES
l=ledger()
with session.session_scope(l) as timer,timer.stage('private_target_capacity_correction'):
 a=make_adapter();rows=[];cards=read_json(OUT/'feasibility_v3.json')
 old_plan=read_json(OUT/'campaign'/LANE/'plan.json')
 assert json_value([x.to_dict() for x in a.specs])==old_plan['experiments']
 old_policy={k:v for k,v in old_plan['research_policy'].items() if k not in ['provider_ref','private_dependencies']}
 new_policy={k:v for k,v in a.research_policy.items() if k not in ['provider_ref','private_dependencies']}
 assert old_policy==new_policy
 for r in CANDIDATES:
  for role,direction in a.target_directions.items():
   t,d=a.targets(r['key'],direction);check=a.preflight(t,d)
   assert len(t)==1250 and t.groupby('formation_date').size().eq(50).all()
   assert t.groupby(['formation_date','industry']).size().max()<=7
   assert t.groupby('formation_date').target_weight.sum().sub(1).abs().max()<1e-9
   assert not (pd.to_datetime(t.available_at)>pd.to_datetime(t.formation_date)).any()
   assert (t.groupby('formation_date').ts_code.nunique()==50).all()
   try:
    old,_=study_v2.targets(a,r['key'],direction)
    left=t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
    right=old.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
    delta={'old_target_hash':frame_identity(old),'changed_formations':int(left.sub(right,fill_value=0).abs().sum(axis=1).gt(1e-9).sum())}
   except Exception as exc:
    assert r['item_id']=='EMN56-04' and direction in [1,0,-1]
    delta={'old_target_failure':str(exc),'old_complete_target_unavailable':True}
   rows.append({'item_id':r['item_id'],'role':role,'direction':direction,'target_hash':frame_identity(t),'rows':len(t),'assets':int(t.ts_code.nunique()),'formations':int(t.formation_date.nunique()),'first_signal':str(t.formation_date.min()),'last_signal':str(t.formation_date.max()),'minimum_eligible_pool':int(d['receipt'].source_qualified.min()),'actual_preflight':check,'implementation_declaration':d['implementation'],'correction_delta':delta})
  counts=[len(pool_for(g,r['key'],direction)) for _,g in a.features.groupby('formation_date') for direction in [1,2]]
  cards[r['item_id']]['coverage'] += '; implementation correction: retain industries with at least 2 eligible names and cap each selected count at min(7,floor(eligible_names/2)); corrected minimum eligible pool='+str(min(counts))+'. Pool and industry residual rankings change; no outcomes observed.'
  cards[r['item_id']]['reason'] += ' 收益前修正私有匹配可行性：旧行业至少14股的额外排除改为至少2股、该行业最多min(7,floor(n/2))配对名额；保持50股/2%/行业最多7、原公式与经济符号门、时点/费用/cohort。原池与残差会改变，不能声称目标完全相同。'
 audit={'returns_observed':False,'account_replays':0,'provider_ref':session.reference(Path(__file__).with_name('study_v3.py')),'old_provider_ref':session.reference(Path(__file__).with_name('study_v2.py')),'economic_experiments_and_noncode_policy_unchanged':True,'implementation_check':'pending parent public boundary fix; native preflight is distinct','rows':rows}
 audit_path=REPORT/'receipts/target-only-v3.json';freeze(audit_path,audit)
 for card in cards.values():card['history_refs'] += [session.reference(audit_path),session.reference(REPORT/'receipts/target-capacity-diagnosis.json')]
 freeze(OUT/'feasibility_v4.json',cards)
 freeze(REPORT/'receipts/private-capacity-correction.json',{'old_provider_ref':audit['old_provider_ref'],'new_provider_ref':audit['provider_ref'],'target_audit_ref':session.reference(audit_path),'feasibility_ref':session.reference(OUT/'feasibility_v4.json'),'failure_ref':session.reference(REPORT/'receipts/target-capacity-diagnosis.json'),'workloads_before_correction':0,'accounts_before_correction':0,'economic_experiments_and_noncode_policy_unchanged':True,'targets_and_pool_unchanged':False,'research_base_initial_capital_and_qualification_unchanged':True})
 print([{k:v for k,v in row.items() if k in ['item_id','role','minimum_eligible_pool','correction_delta']} for row in rows])