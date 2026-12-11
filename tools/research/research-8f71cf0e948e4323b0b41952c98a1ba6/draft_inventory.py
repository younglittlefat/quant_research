from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
files=[REPORT/'plan-draft-v2.md',*[Path(__file__).with_name(x)for x in ('study.py','policy.py','sources.py','common.py')],*[OUT/x for x in ('ast-before-freeze.json','source-audit-v2.json','input-detail-v1.json','tax-source-audit-v1.json','tax-source-row-matches-v1.parquet','source-common-pool-v2.parquet','source-frame-v4.parquet','source-supplement-v1.json','history-focused-originals.json','history-previous-campaign-originals.json')]]
rows=[]
for i in range(1,6):
 p=OUT/'history/previous-campaign'/f'FIRE76-{i:02}'
 plan=read_json(p/'plan.json');r=read_json(p/'result.json')
 rows.append({'item':r['item_id'],'design':r['design'],'plan_experiments':plan['experiments'],'comparison_protocol':plan['comparison_protocol'],'admission':plan['admission'],'interventions':r['interventions'],'inference':r['inference'],'qualification':r['qualification'],'native_main':r['comparison'],'status':r['status'],'deployment_allowed':r['deployment_allowed']})
write_json(OUT/'draft-original-inventory-v1.json',{'refs':[reference(p)for p in files],'previous_campaign_original_read':rows,'targets_generated':False,'returns_observed_for_current_round':False})
print('draft refs',[(p.name,reference(p)['sha256'])for p in files[:7]],flush=True)
