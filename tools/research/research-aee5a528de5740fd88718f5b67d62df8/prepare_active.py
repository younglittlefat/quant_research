from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN
rows=read_json(ART/'frozen-extension.json')['definitions']+read_json(ART/'frozen-designs.json')['definitions'][1:]
assert [x['item_id'] for x in rows]==['AER224-06','AER224-02','AER224-03','AER224-04','AER224-05']
for d in rows:assert (ART/'candidates'/d['item_id']/'plan-input.json').exists()
write_json(ART/'active-designs.json',{'definitions':rows,'original_prefilter':session.reference(ART/'candidates/AER224-01/pre-return-no-difference.json'),'allocation':'two historical improvements:06 and02; independent03/04;flexible05. No candidate account computed before all formulas fixed.'})
(REPORT/'pre-return-clarification.md').write_text('# AER224 收益前预筛与追加计划\n\n原01下行不对称门在本609日窗口没有删除任何quiet父目标，最大目标差为0。原probe.py以断言发现，随后保留真实目标形成原件及pre-return-no-difference.json；原01无试验登记、无账户、不计五项。\n\n原02—05及追加06均在收益前冻结并通过独立prefix/风险上限/必需载体首正目标100份整手检查。06是对quiet直接父的国债机会成本检验，属于原历史改进名额；不是修改01阈值，原provider、计划和失败不改。执行顺序06→02→03→04→05，每个完整结果立即复盘。\n\n历史检索I29/I38的部分JSON保存于中央内联字段，直接NAS blob查找I38曾未命中；随后读取中央原内容并保存带原document SHA的提取件，提取JSON自身SHA另列，不称原序列化字节相同。原CSV及AER223报告均逐SHA回读。\n',encoding='utf-8')
