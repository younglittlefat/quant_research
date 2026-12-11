from pathlib import Path
import json
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R)
texts={
'AER245-02':'内部六行业日权重L1从0.03362降至0.02841，但普通成交259→278笔、费用2211.47→2309.03元，候选三情景净年化均低于精确父（差−0.170/−0.101/−0.150pp）。所以固定50%对角收缩没有把估计权重平滑转化为可执行净改善。候选仍三情景胜旧同TEN核六行业等权（+1.940/+1.826/+1.230pp），保留“普通Cov配置比该等权好”的历史判断；不支持增加收缩或替代真实Base。内部权重、最终44资产风险封顶和原生整手费用分别是不同环节。本冻结实现关闭，不据此调收缩比例。',
'AER245-03':'本冻结双腿相对定价实现三情景收益、波动和回撤均比固定各半更差，年化差−1.934/−2.297/−1.576pp。对Base普通目标/有效成交事件21/13，对固定控制20/14，已达到原12次门；但对应1pp设计功效仅1.94%/4.00%，更多活动仍未解决独立证据不足。收益风险负结果与功效失败共同成为本实现的关闭依据，不再据此调拟合窗、信号窗或70/30比例。报告的“样本外误差”仅指先前63日拟合窗后20日预测误差；整段609日研究历史已曝光，不是独立OOS，也不是因果传导或领先证据。'}
defs=read_json(A/'active-designs-v3.json')['definitions']
for item,text in texts.items():
 p=P/'candidates'/item/'interpretive-addendum.md';assert not p.exists()
 if item=='AER245-02':
  q=read_json(P/'candidates'/item/'sector-estimation-summary.json');assert abs(q['candidate_internal_daily_L1_mean']-.028413021485242926)<1e-12
 else:
  q=read_json(A/'candidates'/item/'evaluation/result.json');e=q['gates']['deployed:normal']['evidence'];assert e['interventions']==21 and e['effective_interventions']==13
 p.write_text(text+'\n\n原review字节保留。本说明为复盘后、04R执行前追加，由已完成原账读取，不重算账户。\n',encoding='utf-8')
 tid=next(x['trial_id'] for x in defs if x['item_id']==item);old=l.status()['state']['trials'][tid]['reflection'];l.reflect({**old,'trial_id':tid,'explanation':text,'failure_boundary':text,'memory_application':old['memory_application']+' '+text,'learning_refs':old.get('learning_refs',[])+[session.reference(p)]})
write_json(A/'platform-interruption-resumption.json',{'recorded_at':datetime.now(timezone.utc).isoformat(),'cause':'remote compact task: Selected model is at capacity','same_agent':'/root/oct02_aer_round01','model':'GPT-6.1-sol','reasoning':'xhigh','same_run':run,'clock_reset':False,'new_task':False,'new_round_or_candidate_count':0,'no_running_candidate_process_on_resumption':True,'prior_completed_candidates':3,'remaining_execution':['AER245-04R','AER245-05'],'recovery_status_ref':session.reference(A/'recovery-status.stdout.json'),'resumption_source':'Parent explicit resume message after capacity interruption'})
print(json.dumps({'appendices':list(texts),'same_run':run},ensure_ascii=False))
