"""Preserve the registered first explanation and bind its factual wording correction."""
from study import OUT,REPORT
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
p=REPORT/'candidates/FIRE77-01';old=read_json(p/'judgment.json')
new=dict(old);before='最终leave-one-out行业中性未做残差的peer池';after='最终全共同池leave-one-out中位数peer池，非行业中性、未做残差，'
assert before in old['mechanism'];new['mechanism']=old['mechanism'].replace(before,after)
write_json(p/'judgment-v2.json',new)
write_json(p/'explanation-correction.json',{'item':'FIRE77-01','original_judgment_ref':reference(p/'judgment.json'),
 'original_human_ref':reference(p/'review.md'),'original_economic_ref':reference(OUT/'reviews/FIRE77-01/economic-review.json'),
 'corrected_judgment_ref':reference(p/'judgment-v2.json'),'change':'All common-pool leave-one-out median peers; no industry neutralization or residualization. Industry cap2 in final basket is distinct.',
 'scope':'Explanation only, no change to frozen formula/code/targets/accounts/metrics; old original retained.'})
print('First explanation correction preserved and prepared',flush=True)
