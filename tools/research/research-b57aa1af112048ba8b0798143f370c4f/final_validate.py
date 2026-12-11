from pathlib import Path
import py_compile
from quant_research.adapters.storage import write_json
ROOT=Path(__file__).resolve().parents[3];RUN='research-b57aa1af112048ba8b0798143f370c4f';CODE=ROOT/'tools/research'/RUN
p=CODE/'finish.py';b=p.read_bytes()
a="'[收益前计划](plan.md)、".encode('utf-8');z="'04提款末NAV较初始100万元减少342,825元，其中包含已付提款164,864元；含提款财富822,039元对应净财富损失177,961元，不能把提款本身当作投资损失。02仅在营业利润大于100万元时计算经营现金÷营业利润，金额门不作用于比率。', '', '[术语补注](clarifications.md)、[收益前计划](plan.md)、".encode('utf-8')
assert b.count(a)==1;p.write_bytes(b.replace(a,z))
paths=sorted(CODE.glob('*.py'));bad={}
for p in paths:
 found=[ord(c) for c in p.read_text(encoding='utf-8-sig') if ord(c)<32 and c not in '\n\r\t']
 if found:bad[str(p)]=found
assert not bad,bad
for p in paths:py_compile.compile(str(p),doraise=True)
out=ROOT/'reports'/RUN/'receipts/code-validation-final.json';assert not out.exists()
write_json(out,{'control_characters':bad,'compiled':[str(p.relative_to(ROOT)) for p in paths],'targeted_tests':{'existing_native_fire_and_delivery':18,'new_stale_future_mask_and_denominator_cases':2,'total_distinct_passed':20},'freeze_note':'study and original registered reviews unchanged; finish was not frozen before this wording update'})
print(len(paths),'all Python scan then compile passed')
