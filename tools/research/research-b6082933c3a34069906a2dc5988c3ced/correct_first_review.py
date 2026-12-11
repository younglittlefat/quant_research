"""Preserve first review and append the parent-identified exposure-scope correction."""
from operations import *
import pandas as pd
from quant_research.adapters.storage import RunStore
folder=REPORT/'candidates/AER221-01';out=ART/'candidates/AER221-01/evaluation';l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_review_correction'):
 store=RunStore(out/'run');rows={}
 for role in ['information:normal','matched:normal']:
  a=read_json(out/'accounts.json')[role];t,_=store.load_account(a['account_id'],required=True);h=t['holding_ledger'];cal=pd.DatetimeIndex(t['daily_equity'].trade_date);first=pd.Timestamp('2021-10-08');eq=h[~h.ts_code.isin(['511010.SH','511260.SH','518800.SH','518880.SH'])]
  rows[role]={'all_cohort_equity':float(eq.weight.sum()/len(cal)),'post_new_rule_equity':float(eq.loc[pd.to_datetime(eq.trade_date)>=first].weight.sum()/sum(cal>=first)),'per_asset_all':(eq.groupby('ts_code').weight.sum()/len(cal)).to_dict()}
 evidence={'origin':'Parent review identified ambiguity after first review was registered;before second review,second accounts already completed.','old_report_ref':ref(folder/'review.md'),'old_analysis_ref':ref(folder/'analysis.json'),'old_economic_review_ref':ref(folder/'economic-review.json'),'rows':rows,'account_replays':0,'impact':'Only first review cost/exposure prose mixed full-cohort and post-new-rule scope. All tabulated metrics,returns and decisions unchanged;later prose must specify its denominator.'}
 write_json(folder/'exposure-correction-evidence.json',evidence)
 old='权益不足1%。';new='全cohort权益合计1.821%（控制1.978%），含共同预热510300/513100/513500；新规则执行期权益合计0.759%（控制0.934%）。这两个分母和资产集合不能混用。'
 analysis=read_json(folder/'analysis.json');assert old in analysis['cost_and_exposure'];analysis['cost_and_exposure']=analysis['cost_and_exposure'].replace(old,new);write_json(folder/'analysis-correction.json',analysis)
 text=(folder/'review.md').read_text(encoding='utf-8');assert old in text;text=text.replace(old,new);lines=text.splitlines();lines[0]+='（权益口径更正）';lines[1:1]=['','父核读后更正费用与暴露段的一处全周期/新规则期权益口径。原review.md、analysis.json、economic-review.json及SHA保留；原账户零重跑。所有数值表和关闭决定不变。']
 (folder/'review-correction.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 refs=[ref(out/'development-review.json'),ref(out/'result.json'),ref(out/'comparisons.json'),ref(folder/'mechanism-audit.json'),ref(folder/'exposure-correction-evidence.json')]
 econ=session.economic_review(l,trial_id='AER221-DOWNSIDE_BUDGET-DEVELOPMENT',report_ref=ref(folder/'review-correction.md'),analysis=analysis,evidence_refs=refs,output=folder/'economic-review-correction.json')
 session.record_delivery(l,item_id='AER221-01-review-correction',trial_id='AER221-DOWNSIDE_BUDGET-DEVELOPMENT',classification='variant',status='completed',result_ref=ref(out/'result.json'),economic_review_ref=econ)
 print(json.dumps(rows))
