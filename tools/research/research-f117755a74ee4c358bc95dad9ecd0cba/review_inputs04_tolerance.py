"""Linked raw-close tolerance clarification; preserve prior registered text and all books."""
from common import REPORT,OUT
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
folder=REPORT/'candidates/FIRE71-04';j=read_json(folder/'judgment.json')
assert '两个raw close端点逐值一致' in j['mechanism']
j['mechanism']=j['mechanism'].replace('两个raw close端点逐值一致','两个raw close端点按收益前源审计预定abs/rel 1e-6容差逐值核验通过；这是容差校验，不是逐bit一致')
j['minimum_evidence']=j['minimum_evidence'].replace('准确raw close只用于直接总股数变化控制','按abs/rel 1e-6容差验证的raw close只用于直接总股数变化控制')
write_json(folder/'judgment-close-tolerance-v2.json',j)
write_json(folder/'explanation-correction.json',{'kind':'linked source precision explanation only','original_review_ref':reference(folder/'review.md'),'original_judgment_ref':reference(folder/'judgment.json'),'replacement_judgment_ref':reference(folder/'judgment-close-tolerance-v2.json'),'source_audit_ref':reference(OUT/'float-close-audit.json'),'reason':'Parent requested that original phrase value agreement not be read as bit-exact agreement. Source audit used predeclared abs/rel 1e-6 tolerance. Same-day two-cap ratio cancels price algebraically; raw-close validation serves share-growth control. Formulas/ranks/targets/books/economic closing and qualification unchanged.','new_account_runs':0})
with (REPORT/'process-deviations.md').open('a',encoding='utf-8') as f:f.write('\n第四项登记后父指出raw close端点“逐值一致”容易误解为逐bit一致，按收益前源审计预定abs/rel 1e-6容差通过才是准确表述；close-tolerance-v2解释关联保留原review/judgment和审计SHA，经济结果/公式/目标/账户不变。同日两市值比的价格在代数上约掉，close用于总股数变化控制。\n')
print('04 tolerance explanation linked; original registered text preserved',flush=True)
