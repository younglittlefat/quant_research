"""Read-only clarification of zero-holding denominators and full native fill chronology."""
from common import *
import sys,json,pandas as pd
from quant_research.adapters.storage import RunStore
start=int(sys.argv[1]) if len(sys.argv)>1 else 2;end=int(sys.argv[2]) if len(sys.argv)>2 else start;l=MySQLResearchLedger(LANE,workspace=ROOT);defs=read_json(ART/'active-designs.json')['definitions']
for index in range(start,end+1):
 d=defs[index-1];f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];old=read_json(f/'native-zero-holding-original.json');acc=read_json(f/'evaluation/accounts.json');store=RunStore(f/'evaluation/run');rows=[];corrected=[];loaded={}
 with session.session_scope(l) as timer,timer.stage('zero_holding_denominator_precision_existing_books'):
  for z in old['rows']:
   r=dict(z);details=[];key=z['role']+':'+z['scenario'];positive=[x for x in z['details'] if x['weight']>1e-12];reason=pd.Series([x['reason'] for x in positive],dtype=str).value_counts().to_dict();none=z['zero_holding_days']-z['positive_target_zero_holding_days'];assert sum(reason.values())==z['positive_target_zero_holding_days'];assert z['reason_days'].get('no_positive_signal_target',0)==none
   if positive:
    if key not in loaded:
     a=acc[key];tabs,_=store.load_account(a['account_id'],a['identity'],required=True);o=tabs['order_ledger'];o=o.loc[o.filled_shares.ne(0)].copy();o.trade_date=pd.to_datetime(o.trade_date);loaded[key]=o
    o=loaded[key];dates=pd.DatetimeIndex(sorted(o.loc[o.ts_code.eq(z['instrument']),'trade_date'].unique()))
    for x in positive:
     y=dict(x);y['original_last3_actual_fill_dates']=[str(v.date()) for v in dates[dates<pd.Timestamp(x['date'])][-3:]];details.append(y)
   r['positive_target_details_full_native_fill_chronology']=details;r['positive_target_reason_days']=reason;r['no_positive_target_zero_days']=none;r['old_details_ref_scope']='old original retains first audit chronology restricted to new signal period; this precision uses all native actual fill dates before each zero-holding date';corrected.append(r);rows.append({k:r[k] for k in ('role','scenario','instrument','sessions','zero_holding_days','no_positive_target_zero_days','positive_target_zero_holding_days','positive_target_reason_days')})
  write_json(f/'zero-holding-precision-original-v2.json',{'rows':corrected,'original_ref':ref(f/'native-zero-holding-original.json'),'accounts_ref':ref(f/'evaluation/accounts.json'),'accounts_rerun':0});write_json(rp/'zero-holding-summary-v2.json',{'rows':rows,'source_ref':ref(f/'zero-holding-precision-original-v2.json'),'original_summary_ref':ref(rp/'zero-holding-summary.json'),'all_zero_vs_positive_target_subsets_separate':True})
  a=read_json(rp/'analysis.json');note='零仓精确分母附注：reason_days原是全部零仓日分解，非正目标子集；以下表分开总零仓/无正目标/正目标零仓，并只对正目标子集分解订单原因。原固定50000/T-close一手可行域不能保证后续actualNAV、执行日rawopen与原政策，既不放宽new_trade也不重算账户。最近3实际成交日期以全原生账（包含新规则前成交）校正另存；旧初次审计限定新信号期的日期字段保留。'
  a['cost_and_exposure']+=note;write_json(rp/'analysis-zero-precision-v2.json',a);lines=['# '+d['item_id']+' 零仓分母与原成交日期精度附注v2','',note,'','|情景/角色/载体|总零仓日|无正目标日|正目标零仓日|正目标子集原因及日数|','|---|---:|---:|---:|---|']
  for z in rows:
   if z['positive_target_zero_holding_days']>0:lines.append('|'+z['scenario']+'/'+z['role']+'/'+z['instrument']+f"|{z['zero_holding_days']}|{z['no_positive_target_zero_days']}|{z['positive_target_zero_holding_days']}|"+'；'.join(k+':'+str(v) for k,v in z['positive_target_reason_days'].items())+'|')
  for k in ('hypothesis','pnl_drivers','risk_and_regimes','cost_and_exposure','controls_and_qualification','decision'):lines+=['',k+'：'+a[k]]
  (rp/'zero-holding-precision-addendum-v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n');er=session.economic_review(l,trial_id=d['trial_id'],report_ref=ref(rp/'zero-holding-precision-addendum-v2.md'),analysis=a,evidence_refs=[ref(rp/'review.md'),ref(rp/'zero-holding-summary-v2.json'),ref(f/'zero-holding-precision-original-v2.json'),ref(f/'evaluation/result.json')],output=rp/'economic-review-zero-precision-v2.json');session.record_delivery(l,item_id=d['item_id']+'-review-zero-precision-v2',trial_id=d['trial_id'],classification='variant',status='completed',result_ref=ref(f/'evaluation/result.json'),economic_review_ref=er);print(json.dumps({'item':d['item_id'],'addendum':ref(rp/'zero-holding-precision-addendum-v2.md'),'candidate_rows':[z for z in rows if z['role']=='information' and z['positive_target_zero_holding_days']>0],'accounts_rerun':0},ensure_ascii=False),flush=True)
