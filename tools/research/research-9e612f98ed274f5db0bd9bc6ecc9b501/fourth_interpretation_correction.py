"""Preserve FIRE78-04 review originals, correct explanation only, register v2."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import ast

code=Path(__file__).parent
for path in code.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
folder=REPORT/'candidates/FIRE78-04'
writer=code/'review.py';summary=code/'summary.py';judgment=folder/'judgment.json'
for source,dest in ((writer,code/'review-before-fourth-interpretation-correction.py'),(summary,code/'summary-before-fourth-interpretation-correction.py'),(judgment,folder/'judgment-before-interpretation-correction.json')):
    assert not dest.exists()
    dest.write_bytes(source.read_bytes())
original_human=reference(folder/'review.md')
original_machine=reference(OUT/'reviews/FIRE78-04/economic-review.json')
body=writer.read_text(encoding='utf-8')
anchor=" analysis['cost_and_exposure']=analysis['cost_and_exposure'].replace"
assert body.count(anchor)==1
body=body.replace(anchor," if item=='FIRE78-04':\n  analysis['risk_and_regimes']=analysis['risk_and_regimes'].replace('预热持仓带入，不是新起账或独立样本外。','本项无共同预热、同cohort空仓起账；新规则切片只去掉首个尚未执行日。切片不是新起账或独立样本外。')\n"+anchor)
anchor=" l=ledger();er=economic_review"
assert body.count(anchor)==1
body=body.replace(anchor," correction=REPORT/'receipts'/(item+'-interpretation-correction.json')\n if correction.exists():evid.append(reference(correction))\n"+anchor)
ast.parse(body,filename=str(writer));writer.write_text(body,encoding='utf-8')
body=summary.read_text(encoding='utf-8')
assert body.count("if item=='FIRE78-01' else")==1
body=body.replace("if item=='FIRE78-01' else","if (REPORT/'candidates'/item/'review-v2.md').exists() else")
ast.parse(body,filename=str(summary));summary.write_text(body,encoding='utf-8')
body=judgment.read_text(encoding='utf-8')
assert body.count('正商誉工业非金融共同池')==1 and body.count('本批当前已完成候选')==1
body=body.replace('正商誉工业非金融共同池','正商誉工商业非金融共同池').replace('本批当前已完成候选','本轮前四个已完成候选')
judgment.write_text(body,encoding='utf-8')
write_json(REPORT/'receipts/FIRE78-04-interpretation-correction.json',{
 'scope':'Parent identified three human explanation details. No target, formula, input or account change; original public review retained, v2 linked to originals.',
 'corrections':['FIRE78-04 has no common price warmup; empty initial account and new-rule slice only removes the first unexecuted day.','Actual balance comp_type 1 and nonfinancial industry screen mean 工商业非金融, including real estate, not industrial-only.','Best completed candidate refers only to the first four candidates in FIRE78, not the ten-round 50-candidate batch.'],
 'original_human_ref':original_human,'original_machine_ref':original_machine,
 'original_judgment_ref':reference(folder/'judgment-before-interpretation-correction.json'),
 'corrected_judgment_ref':reference(judgment),
 'old_writer_ref':reference(code/'review-before-fourth-interpretation-correction.py'),
 'new_writer_ref':reference(writer),
 'old_summary_ref':reference(code/'summary-before-fourth-interpretation-correction.py'),
 'new_summary_ref':reference(summary),
 'account_replays':0
})
deviations=REPORT/'process-deviations.md'
with deviations.open('a',encoding='utf-8') as f:
    f.write('\n04首版人读已登记后，父指出通用“预热持仓带入”不适用于首形成即生效的04；池名称改为实际工商业非金融，较好候选范围明确本轮前四项。旧人读、公共复盘、judgment和writer原字节保留，解释v2关联原件并同步公共登记，目标/账户未改且重跑0。见receipts/FIRE78-04-interpretation-correction.json。\n')
import review
review.register('FIRE78-04','v2')
