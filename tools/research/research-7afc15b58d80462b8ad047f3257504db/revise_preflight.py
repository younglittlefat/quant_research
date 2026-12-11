from common import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
import ast
assert not (OUT/'campaign').exists()
old=Path(__file__).with_name('study.py');text=old.read_text(encoding='utf-8')
text=text.replace("PLAN=REPORT/'plan.md'","PLAN=REPORT/'plan-v2.md'")
text=text.replace(";assert diff['control']>=12","")
text=text.replace("'designs.json'","'designs-v2.json'")
text=text.replace("'targets_generated':False,'returns_observed':False}","'targets_generated':True,'returns_observed':False,'previous_design_ref':reference(OUT/'designs.json'),'correction_ref':reference(REPORT/'receipts/preflight-correction.json')}")
ast.parse(text);new=old.with_name('study_v2.py');assert not new.exists();new.write_text(text,encoding='utf-8')
plan=(REPORT/'plan.md').read_text(encoding='utf-8')+'\n关联更正：首次私有目标预检在02差数未达12的模板assert处中断，零账户。公共descriptive_comparison_v1允许完整记录科学门失败，原12次干预门仍在原result qualification独立判断；仅删除错误私有前置assert，所有实际差数按原定义保存。公式、控制、同池、配置、代码同分与五项family不变，原冻结plan/study/designs及失败stdout保留，不计新候选。目标检查修正版绑定study_v2.py和designs-v2.json。\n'
(REPORT/'plan-v2.md').write_text(plan,encoding='utf-8')
write_json(REPORT/'receipts/preflight-correction.json',{'original_design_ref':reference(OUT/'designs.json'),'original_study_ref':reference(old),'original_plan_ref':reference(REPORT/'plan.md'),'revised_study_ref':reference(new),'revised_plan_ref':reference(REPORT/'plan-v2.md'),'reason':'Incorrectprivate assertionmistook qualification12for descriptivereplay admission; publicrunner original12 unchanged','economically_identical':True,'new_candidate_count':0,'accounts_generated':False,'returns_observed':False})
print('FIRE74 privatepreflight gate correction linked; original frozenbytes preserved',flush=True)
