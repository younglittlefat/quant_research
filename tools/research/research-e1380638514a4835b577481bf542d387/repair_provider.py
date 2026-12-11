"""Preserve the zero-account failure and bind a correction using repair_of."""
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference,record_delivery
from workflow import context
root,out,report,ledger=context(Path(__file__).resolve().parents[3])
old=root/'tools/research'/out.name/'provider.py';new=old.with_name('provider_v2.py')
s=old.read_text(encoding='utf-8').replace("result['details']['receipt'].update({'model':model,'arm':arm,'signal_clock':'T close information, next raw open; no Base warm-up','optional_assets_reason':'Each rule selects any qualifying macro7 carrier; no individual ETF or asset class is an indispensable leg. No fixed allocation or hedge claims.'})", "for key,value in {'model':model,'arm':arm,'signal_clock':'T close information, next raw open; no Base warm-up','optional_assets_reason':'Each rule selects any qualifying macro7 carrier; no individual ETF or asset class is an indispensable leg. No fixed allocation or hedge claims.'}.items():result['details']['receipt'][key]=value")
new.write_text(s,encoding='utf-8')
t=ledger.status()['state']['trials']['TREND58-VOLUME-CORR']
write_json(out/'provider-failure.json',{'trial':t,'phase':'frozen target precheck before first account','accounts_generated':0,'error':'DataFrame.update given scalar dict instead of per-column assignment','old_provider_ref':reference(old),'corrected_provider_ref':reference(new),'economic_change':False,'parent_correction':False})
ledger.abandon({'trial_id':t['trial_id'],'reason':'Native receipt DataFrame scalar-dict update failed before any account; original infrastructure failure preserved; no economic conclusion.','next_action':'Same candidate repair_of with preserved source and exact per-column correction.'})
record_delivery(ledger,item_id=t['trial_id'],classification='variant',status='blocked',trial_id=t['trial_id'],result_ref=reference(out/'provider-failure.json'))
(report/'implementation-error.md').write_text('# 收益前实现错误及更正\n\n首候选冻结后目标预检发现原生receipt是DataFrame，而provider误用dict-style update导致标量错误。正式原trial沿相同冻结字节登记infrastructure_failure，零账户、零收益；原provider.py、plan.json、execution-receipt.json和failure原件均保留。新provider_v2.py只改逐列赋值，沿repair_of链，同候选不增数。执行者自行发现和修复，无父经济纠偏。\n\n历史compression summary SHA ec7cdde…未在对象目录登记，原检索指针保留；该缺件不证明本轮方向新颖。收益前本地rg通配路径曾报Windows语法错，改为rg reports -g plan.md后完整读到56轮计划，排除了重复隔夜草案。以上均账户前发生。\n',encoding='utf-8')
