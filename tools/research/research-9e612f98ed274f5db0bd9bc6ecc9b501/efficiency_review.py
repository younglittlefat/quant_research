from common import *
from quant_research.continuity.session import load_session,record_review,task_logs
from quant_research.adapters.research_efficiency import summarize,efficiency_alerts
from quant_research.adapters.storage import write_json
from quant_research.core.experiment import canonical_hash
l=ledger();s,path,_=load_session(l);summary=summarize(task_logs(s,path));alerts=efficiency_alerts(summary)
reason='真实Base提款财富目标需要分清风险选择与现金权利；v1组合池被除权排除导致后期不足已以实际行动权益代理更正，商誉真实原页已补齐，现金近端义务式核旧F65-03后零目标撤回。v3五方向全部17形成共同池>=40且行业容量>=43；已有代表七步通过，继续限定草案核定义后进入经济试验。'
gap='尚无任何候选目标/账户。仍需父统一方向反馈、精确历史原件分类、条件方差/峰度强控制代数诊断及冻结实施v2。当前供应商财报非首发PIT，2022至2025已暴露；来源数不等目标差/成交/活动/独立功效。原初未落盘命令时长保持未知。'
alternative='若父认为候选重述旧控制，零目标撤回后选择有来源支持的独立问题；若完整共同池或实施失败，保留原件只修受影响路径或换方向。之后优先冻结/原生prepare/首完整比较立即复盘，不再为字句扩采来源或重跑1872参考。本轮五项下限、全账户复盘与原科学门不变。'
manual={'reason':'parent_requested_source_design_checkpoint','span_id':'e6556f4f83384c34b3ae852b1e9d84e2','run_id':RUN}
triggers=alerts or[manual];receipts=[]
for alert in triggers:receipts.append(record_review(l,trigger=canonical_hash(alert),reason=reason,gap=gap,alternative=alternative))
write_json(REPORT/'receipts/source-efficiency-review.json',{'summary':summary,'program_alerts':alerts,'manual_trigger_used':not alerts,'reviews':receipts,'reason':reason,'gap':gap,'alternative':alternative,'targets_generated':False,'returns_observed':False})
(REPORT/'source-efficiency-review.md').write_text('# FIRE78来源阶段继续价值复盘\n\n'+reason+'\n\n'+gap+'\n\n'+alternative+'\n\n现有task-review入口已登记；机器提示与父要求的人工检查区分保留。详见receipts/source-efficiency-review.json。\n',encoding='utf-8')
print('alerts',alerts,'reviews',receipts,flush=True)
