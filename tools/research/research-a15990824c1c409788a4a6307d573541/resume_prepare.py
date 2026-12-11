"""Preserve the zero-account failures, revalidate runtime and link before replay."""
from common import *
from study_v3 import make_adapter,CANDIDATES
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.runner import run_campaign,frame_identity
l=ledger()
closed=session.stage_session(l,span_id='3ba4e602bd5c4a8e9c12f433a50e1d0a')
freeze(REPORT/'receipts/boundary-wait-finished.json',closed)
for alert in closed['alerts']:
 from quant_research.core.experiment import canonical_hash
 session.record_review(l,trigger=canonical_hash(alert),reason='Continue after observed zero-account guard failures and explicit parent public runtime repair; all preserved originals are readable.',gap='No economic account yet. Private pair capacity corrected before returns, source masks and five formulas retained.',alternative='Complete same public preparation and representative validation, link pre-account repair, then first comparison and immediate review; do not repeat failed economic inputs.')
with session.session_scope(l) as timer,timer.stage('runtime_revalidation_and_zero_account_repair'):
 pre=l.preflight();freeze(REPORT/'receipts/preflight-after-runtime.json',pre)
 ref=validate_delivery(base,root=OUT/'representative-repair1',reference_root=SETUP/'base-account-v3',reference_account=read_json(SETUP/'base-account-result-v3.json'),cost=1.,delay=1,store=l.store,bindings={'central_base':read_json(OUT/'mandate.json')['benchmarks']['research_base'],'cohort':WINDOW,'initial_cash':1000000,'scope':'EMN56 exact funded Base after public preceding-session implementation boundary repair'})
 session.record_validation(l,ref);freeze(REPORT/'receipts/representative-repair1.json',ref)
 a=make_adapter();audit=read_json(REPORT/'receipts/target-only-v3.json');declared={(r['item_id'],r['role']):r for r in audit['rows']};checks=[]
 for r in CANDIDATES:
  for role,direction in a.target_directions.items():
   t,d=a.targets(r['key'],direction)
   assert frame_identity(t)==declared[(r['item_id'],role)]['target_hash']
   check=prepare_check(a,t,d,a.evaluation_sessions,read_json(OUT/'mandate.json')['constraints'])
   checks.append({'item_id':r['item_id'],'role':role,'check':check})
 freeze(REPORT/'receipts/implementation-target-v3.json',{'provider_ref':session.reference(Path(__file__).with_name('study_v3.py')),'checks':checks,'account_replays':0,'scope':'Actual all-role target declarations checked; realized participation awaits each account'})
 run_campaign(a,OUT/'campaign_repair1',limit=0,feasibility=read_json(OUT/'feasibility_v4.json'))
 linked=session.link_campaign_repair(l,old_plan_ref=session.reference(OUT/'campaign'/LANE/'plan.json'),new_plan_ref=session.reference(OUT/'campaign_repair1'/LANE/'plan.json'),failure_ref=session.reference(OUT/'campaign'/LANE/'delivery-summary.json'),reason='Original campaign has no workloads or accounts and preserves the preceding-session boundary rejection. Public fix accepts the genuine immediately preceding exchange session. Private study_v3 corrects the excessive industry>=14 filter into >=2 plus min(7,floor(n/2)) pairing capacity; full 50 names/max7/2% and all frozen experiments/noncode policies/cohort/Base/fees/qualification remain identical, while eligible pools and residual ranks explicitly change. Old/new provider bytes and target-only evidence are preserved, no returns were observed.')
 freeze(REPORT/'receipts/campaign-repair.json',linked)
 print({'preflight':pre,'representative_ref':ref,'target_declarations_checked':len(checks),'repair':linked})