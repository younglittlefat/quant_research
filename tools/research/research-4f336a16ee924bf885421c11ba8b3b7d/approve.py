"""Run only after explicit parent final direction approval, before any targets."""
from common import *
import argparse,shutil,ast
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference,stage_session
p=argparse.ArgumentParser();p.add_argument('--receipt',required=True);p.add_argument('--review',required=True);x=p.parse_args()
assert not (OUT/'designs.json').exists() and not (OUT/'target-preflight.json').exists() and not (OUT/'campaign').exists()
receipt=Path(x.receipt);feedback=Path(x.review);assert receipt.is_file() and feedback.is_file()
shutil.copy2(receipt,REPORT/'receipts/parent-final-direction-check.json');shutil.copy2(feedback,REPORT/'parent-feedback.md')
text=(REPORT/'plan-draft.md').read_text(encoding='utf-8').replace('收益前方向草案','收益前冻结计划')
text=text.replace('当前五项按2实质历史问题改进、2独立来源探索、1灵活安排；','当前五项按01—04四个独立来源问题、05一个灵活会计调节问题安排；01/02机器分类variant只承认家族关联，不声称对旧FIRE67/FIRE68原实现升级；')
text=text.replace('01 历史改进/variant','01 独立序列信息问题/variant').replace('02 历史改进/variant','02 独立资本消耗敏感性/variant')
text=text.replace('正式冻结须等待父最终方向反馈。','父最终方向/来源核验通过后本计划在目标及收益之前冻结。')
text+='\n'+(REPORT/'plan-clarification.md').read_text(encoding='utf-8')+'\n本澄清优先于初稿历史措辞，不复原旧两年父或最长负串父。source-compact-v2.json的direct_indirect_CFO_difference_count=8已纠正原键名，原值/原件保持。\n'
(REPORT/'plan.md').write_text(text,encoding='utf-8')
write_json(REPORT/'freeze-approval.json',{'approved_before_targets_and_returns':True,'parent_message':'父明确最终方向放行；采用原草案加历史主张澄清，先完成首账全复盘等待父反馈再执行其他四项。','parent_receipt_ref':reference(REPORT/'receipts/parent-final-direction-check.json'),'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'plan_ref':reference(REPORT/'plan.md'),'clarification_ref':reference(REPORT/'plan-clarification.md'),'targets_generated':False,'returns_observed':False})
for q in sorted(Path(__file__).parent.glob('*.py')):ast.parse(q.read_text(encoding='utf-8'),filename=str(q))
write_json(OUT/'phase-direction-wait-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-direction-wait.json')['span_id']))
write_json(OUT/'phase-target.json',stage_session(ledger(),phase='frozen_targets_and_preflight'))
print('FIRE75 parent direction accepted; all private AST passed; real target phase begins',flush=True)
