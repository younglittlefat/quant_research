from pathlib import Path
import json
from quant_research.adapters.storage import read_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R)
p=P/'candidates/AER245-04R/interpretive-addendum.md';assert not p.exists()
text='原review“控制、参与和资格：三角色同609日”为旧模板措辞，实际information、matched等权、volume纯平均金额、deployed真实Base共四角色×三情景=12路径，原表和账户库存正确。候选对volume普通仅+0.032pp，成本/T+2为−0.054/−0.238pp，不支持在单纯成交金额配置之外增加该价格活动代理。对等权普通/成本略好、T+2更差，三情景波动及回撤幅度均更差；Base三情景收益均更优。固定实现关闭，不调代理窗口或5%-35%界限。固定bps费用不能测量真实冲击节约，volume差额亦含价格变动、量价关系和倒数平均关系。原review字节及实际冻结公式保持，本文只追加经济解释与角色措辞更正，不重算账户。'
p.write_text(text+'\n',encoding='utf-8');defs=read_json(A/'active-designs-v4.json')['definitions'];tid=next(d['trial_id'] for d in defs if d['item_id']=='AER245-04R');old=l.status()['state']['trials'][tid]['reflection'];l.reflect({**old,'trial_id':tid,'explanation':text,'failure_boundary':text,'memory_application':old['memory_application']+' '+text,'learning_refs':old.get('learning_refs',[])+[session.reference(p)]})
lines=['# 目标偏好、执行对齐与实持切换','', '下表只读本轮已完成原生mechanism-audit。形成状态日、第一正目标可执行日期、实际信号买入和实际正持有、主导及篮子变化分别保留，不把任何一种当独立事件。T+1普通/成本与T+2延迟使用账户参与审计给出的first_execution；首实际持有若更晚按真实holding记录，不猜拒单或现金原因。','']
for d in defs:
 audit=read_json(P/'candidates'/d['item_id']/'mechanism-audit.json');raw=audit['raw_formation'];lines += ['', d['item_id']+'目标形成状态：'+str(raw['selected'])+'；已观察形成分母'+str(raw['sessions'])+'日，正目标日另见原件；并非有资金日或成交日。','','|候选|角色/情景|第一可执行日|实际首信号买入/首正持有|机制主导变化|持仓篮子变化|','|---|---|---|---|---:|---:|']
 for key,x in audit['native_scenarios'].items():
  first=x.get('participation',{}).get('first_execution');detail='；'.join(code+':'+str(y['first_buy_signal_date'])+'/'+str(y['first_positive_holding_date']) for code,y in x['required'].items());m=x.get('mechanism_dominant');switch=m['switches_between_positive_dates'] if m else '不适用';lines.append(f'|{d["item_id"]}|{key}|{first}|{detail}|{switch}|{x["holding_basket_changes"]}|')
 lines += ['', '原件SHA：'+session.reference(P/'candidates'/d['item_id']/'mechanism-audit.json')['sha256']+'。主导变化按正持有日相邻资产市值排名，可能含价格漂移，双腿均持续持有时篮子可不变；行业组主导与完整账户主导不同。new_trade真正实施以signal_date对齐的正filled_shares买单及目标对齐持有检查，不把买笔数称切换数。']
(P/'mechanism-summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps({'04R_appendix':str(p),'mechanism_summaries':len(defs)},ensure_ascii=False))

