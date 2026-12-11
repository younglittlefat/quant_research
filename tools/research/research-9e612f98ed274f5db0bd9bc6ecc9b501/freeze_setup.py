from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,stage_session,session_scope,record_review
from quant_research.core.experiment import canonical_hash
import ast
l=ledger();parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
refs=[]
for name,p in [('parent-feedback.md',parent/'round-10-direction-review.md'),('receipts/parent-direction-check.json',parent/'receipts/round-10/direction-check.json')]:
 sha=file_hash(p);raw=l.store.resolve(sha);assert file_hash(raw)==sha;dest=REPORT/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());refs.append(reference(dest))
text=(REPORT/'plan-draft-v2.md').read_text(encoding='utf-8')
text=text.replace('# FIRE78收益前方向草案v2：','# FIRE78收益前冻结计划：',1)
text+='\n\n父最终方向核验已通过，按v2定义及study必要控制文字更正冻结；允许prepare全部角色，未允许候选收益。原本source-actions债分红ledger共4条，实际signal feature只有两条9/23事件，且仅2025-12-19形成用到；12/26两条在最后形成后，未参与任何特征。25/15固定债参考依实际bondreturns算，source旧35/15 bondproxy未使用。父源读账计数错误原件保留，未变候选来源或公式。实际冻结study SHA '+reference(Path(__file__).with_name('study.py'))['sha256']+'。\n'
(REPORT/'plan.md').write_text(text,encoding='utf-8')
write_json(REPORT/'freeze-approval.json',{'approved_before_targets_and_returns':True,'scope':'v2 definitions+necessarycontrols metadata supplement; freeze/prepare all135rolepaths only; no candidate returns permitted untiltargetapproval','parent_refs':refs,'plan_ref':reference(REPORT/'plan.md'),'packet_ref':reference(REPORT/'receipts/direction-evidence-v2.json'),'metadata_ref':reference(REPORT/'receipts/study-metadata-correction.json'),'targets_generated':False,'returns_observed':False})
for span in ['4357575205d0469cac8fe35ad821ce48','e6556f4f83384c34b3ae852b1e9d84e2']:
 r=stage_session(l,span_id=span);print('finished',r,flush=True)
 for alert in r['alerts']:record_review(l,trigger=canonical_hash(alert),reason='方向来源逐值核验已完成；当前准备冻结目标并进入首经济比较，继续有具体价值。',gap='实际目标/同分/参与与完整账户未生成；原首发PIT及独立确认缺口保持。',alternative='若预检失败保全只修实际路径或替换问题，不重算参考或缩小5项。')
write_json(REPORT/'receipts/freeze-prepare-stage.json',stage_session(l,phase='frozen_target_prepare'))
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
import study
with session_scope(l):study.freeze()
print('approved v2 frozen; targetprepare next',flush=True)
