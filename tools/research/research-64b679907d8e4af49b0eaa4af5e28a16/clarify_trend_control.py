"""Append an explicit control interpretation; never edit the registered review."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER220-04';OUT=ART/'candidates/AER220-04/evaluation'
r=pd.read_parquet(OUT/'receipt-information.parquet');cols=[c for c in r if c.startswith('information_raw_carrier_')];raw=r[cols].sum(axis=1,min_count=1)
zero=r[r.rebalance & raw.eq(0)];count=int((r.risk_ready & raw.eq(0)).sum())
evidence={'no_positive_formation_count':len(zero),'formation_count':int(r.rebalance.sum()),'no_positive_formation_dates':zero.formation_date.astype(str).tolist(),'no_positive_ready_days':count,'receipt_ref':session.reference(OUT/'receipt-information.parquet'),'original_review_ref':session.reference(REPORT/'review.md'),'original_economic_review_ref':session.reference(REPORT/'economic-review.json')}
write_json(REPORT/'control-interpretation-evidence.json',evidence)
text=('控制保留了候选“所有四载体均无正趋势时双方原始gross=0”的总体现金开关，移除的是有正趋势时对单资产支持集的筛选；因此严格说不是完全无趋势策略。实际28个形成点中无正资产0次，546个就绪处理日中该零gross开关触发0日，本cohort没有靠这一共同现金开关改变收益。此计数来自实际provider回执，不用净目标为零反推（净零还可能来自共同风险缩放）。候选现金30.330%与控制38.321%的差额仍包含支持集、风险缩放和实际整手敞口差，1.549pp对控制增益不能称纯信号收益。')
analysis=read_json(REPORT/'analysis.json');analysis['hypothesis']+=' '+text;analysis['controls_and_qualification']+=' '+text
write_json(REPORT/'analysis-addendum.json',analysis)
(REPORT/'review-addendum.md').write_text('# AER220-04：必要控制解释补充\n\n'+text+'\n\n本补充保留原review.md及economic-review.json字节，不重跑账户、不改原控制或收益风险结论。完整609日、50000元、三角色三情景结果与六项复盘沿用原件。\n\n'+'\n\n'.join(k+'：'+v for k,v in analysis.items())+'\n',encoding='utf-8')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('economic_review_clarification'):
    result=session.reference(OUT/'result.json')
    er=session.economic_review(l,trial_id='AER220-ABSOLUTE_TREND-DEVELOPMENT',report_ref=session.reference(REPORT/'review-addendum.md'),analysis=analysis,evidence_refs=[result,session.reference(OUT/'development-review.json'),session.reference(REPORT/'control-interpretation-evidence.json')],output=REPORT/'economic-review-addendum.json')
    session.record_delivery(l,item_id='AER220-04-review-clarification',trial_id='AER220-ABSOLUTE_TREND-DEVELOPMENT',classification='variant',status='completed',result_ref=result,economic_review_ref=er)
print(json.dumps(evidence,ensure_ascii=False))
