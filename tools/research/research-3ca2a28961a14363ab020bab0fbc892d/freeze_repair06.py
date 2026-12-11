from pathlib import Path
from copy import deepcopy
import json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
OLD='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT';NEW=OLD+'-REPAIR1';ref=session.reference
old=read_json(ART/'candidates/AER226-06/registered-plan.json');state=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT).status()['state'];trial=state['trials'][OLD]
assert trial['status']=='blocked' and trial['outcome']['status']=='infrastructure_failure' and not trial['reflection']['pending']
old_code=CODE/'provider_v2.py';new_code=CODE/'provider_v3.py'
s=old_code.read_text(encoding='utf-8');a='"matched": {BOND: "new_trade"},';b='"matched": {BOND: "holding"},';assert s.count(a)==1
assert not new_code.exists();new_code.write_text(s.replace(a,b),encoding='utf-8')
assert new_code.read_text(encoding='utf-8').replace(b,a)==s
folder=ART/'candidates/AER226-06-R1';report=REPORT/'candidates/AER226-06-R1';folder.mkdir(parents=True,exist_ok=True);report.mkdir(parents=True,exist_ok=True)
text='''# AER226-06 关联实施修复，收益前冻结\n\n父试验 AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT 已生成七个原生账户，静态 511260 对照误声明 new_trade，普通账户虽在新规则段持有 545 日却无新买，公共实施检查阻断，另缺成本和延迟对照。本修复不更动父试验、其代码字节、账户或失败资格。\n\n经济定义保持原 06：159919 近20日收益严格高于 511260 且为正时，按两者近63日日收益标准差的逆波权重持有权益/国债；否则国债。必要强对照固定 511260；每角色原 Base gross 和44资产协方差风险下封顶，609日、5万元、T收盘形成，T+1/T+2原生整手与原费用。它检验组合相对固定债的价值，不能推断逆波相对等权增量。\n\n仅将静态对照 511260 的参与语义从 new_trade 更正为 holding。固定国债被连续持有，在新规则段未必重新买入；holding 要求目标对齐的正持仓。候选仍保持 159919 与 511260 的 new_trade 规则并须有真实信号后买入。provider_v3 与原 provider_v2 除此一个字串外完全相同；候选继续使用原 provider_v2。修复后的三情景真实账、费用、风险及与每日 Base 的比较仍受原门，历史 PIT、容量与未来确认缺口不变。\n\n原父试验失败仍保留并单独经济复盘；修复是同一候选的关联尝试，不计新增不同候选。因为控制 provider 哈希变更，中央会保留旧比较的独立完成债务；不得借修复改写旧资格。\n'''
(report/'plan.md').write_text(text,encoding='utf-8')
providers=read_json(ART/'candidates/AER226-06/providers-final.json');providers['matched']['entrypoint']=ref(new_code)
plan=deepcopy(old)
plan['trial_id']=NEW;plan['repair_of']=OLD;plan['repair_reason']='Static fixed-bond role was incorrectly declared new_trade; real old normal book had 545 holding days but zero new-rule buys. Repair changes only matched participation to holding; economic targets/formula unchanged.'
plan['repair_refs']=[ref(REPORT/'candidates/AER226-06/review-initial-failure.md'),ref(REPORT/'candidates/AER226-06/economic-review-initial-failure.json'),ref(old_code)]
plan['controls']={'matched':providers['matched']};plan['candidate']=providers['information']
plan['data_refs'] += [ref(report/'plan.md'),ref(new_code),*plan['repair_refs']]
plan['diagnostic_code_ref']=ref(Path(__file__))
write_json(folder/'plan-input.json',plan);write_json(folder/'providers-final.json',providers)
write_json(ART/'repair-06-freeze.json',{'repair_of':OLD,'trial_id':NEW,'old_provider':ref(old_code),'new_provider':ref(new_code),'only_code_change':{'from':a,'to':b},'plan':ref(folder/'plan-input.json'),'economic_definition_changed':False,'old_failed_comparison_retained':True})
print(json.dumps({'repair':NEW,'old_status':trial['status'],'provider_only_change':True},ensure_ascii=False))
