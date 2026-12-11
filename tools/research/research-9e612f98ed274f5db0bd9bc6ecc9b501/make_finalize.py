"""Adapt tested original book inventory/readback mechanics; no inherited conclusions."""
from common import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
import ast
src=ROOT/'tools/research/research-8f71cf0e948e4323b0b41952c98a1ba6/finalize.py'
text=src.read_text(encoding='utf-8').replace('FIRE77','FIRE78').replace("'round':77","'round':78")
old="    assert all((OUT/('phase-'+n+'-ended.json')).exists() for n in ('history','parent_direction_wait','target','parent_target_wait','first-campaign','first-review','parent_first_wait','campaign-02','review-02','campaign-03','review-03','campaign-04','review-04','campaign-05','review-05','closeout-preparation','parent_final_wait'))"
assert old in text
text=text.replace(old,"    assert read_json(REPORT/'receipts/parent-final-feedback.json')['status']=='passed'\n    for item in ITEMS[1:]:assert(REPORT/'receipts'/(item+'-stage-ended.json')).exists()\n    assert read_json(REPORT/'receipts/all-self-stages-ended.json')['all_known_self_stages_ended']")
text=text.replace("    write_json(REPORT/'receipts/account-inventory.json',result);print", "    full=OUT/'account-inventory-full.json';write_json(full,result)\n    small={k:v for k,v in result.items()if k not in ('roles','physical','actual_positive_slot_maxima')};small['detail_ref']=reference(full);write_json(REPORT/'receipts/account-inventory.json',small);print")
text=text.replace('实际来源/时点/同分、直接强控制、五项公共Holm','实际来源/时点/同分、原生可投资基数、直接强控制、五项公共Holm')
dest=Path(__file__).with_name('finalize.py');ast.parse(text,filename=str(dest));assert not dest.exists();dest.write_text(text,encoding='utf-8')
write_json(OUT/'finalize-adaptation.json',{'original_ref':reference(src),'adapted_ref':reference(dest),'changed_fields':['round78 actual135dynamicjobs','knownownstageclosure+parentfinalgate','largeaccountinventorytoartifacts withsummarySHA','currentcashsemanticnextaction'],'scope':'Generic original account inventory and SHA restore reused; actual field checks retained; no source or account replay and no old economic conclusions.'})
print('FIRE78 inventory/closeout/readback helper adapted and ASTparsed',flush=True)
