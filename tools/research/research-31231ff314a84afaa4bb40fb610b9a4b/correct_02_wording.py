from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
f=REPORT/'candidates/FIRE76-02';j=read_json(f/'judgment.json');j['findings']=j['findings'].replace('三年内混合P规模','来源中的混合P规模')
write_json(f/'judgment-v2.json',j);write_json(f/'explanation-correction.json',{'previous_judgment_ref':reference(f/'judgment.json'),'previous_review_ref':reference(f/'review.md'),'correction':'Remove erroneous incidental three-year wording. Native comparison is four calendar years 2022-2025; annual source labels/availability remain as frozen actual rows. Mixed P amount is not account received cash.','accounts_recomputed':0,'definitions_changed':False})
print('FIRE76-02 incidental calendar wording corrected, originals retained',flush=True)
