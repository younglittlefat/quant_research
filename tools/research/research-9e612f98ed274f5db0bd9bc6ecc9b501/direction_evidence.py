from common import *
import ast
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference,stage_session
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from sources import load
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));load(a)
names=['source-audit-v3.json','source-common-pool-v3.parquet','goodwill-source-audit-v1.json','asset-unit-ratios.json','input-formula-probe-v1.json','history-originals.json','history-focused-originals.json','history-exact-originals.json','history-entry-originals.json','history-previous-campaign-originals-v2.json','provider-goodwill-manifest.json','provider-goodwill-manifest-v2.json']
refs={n:reference(OUT/n)for n in names};refs.update({n:reference(Path(__file__).with_name(n))for n in ['sources.py','policy.py','common.py']});refs.update({'plan':reference(REPORT/'plan-draft-v1.md'),'source_efficiency':reference(REPORT/'receipts/source-efficiency-review.json'),'representative':reference(REPORT/'receipts/representative.json')})
write_json(REPORT/'receipts/direction-evidence-v1.json',{'refs':refs,'AST_latest_private_scripts_passed':True,'actual_latest_U_matches_native':True,'targets_generated':False,'returns_observed':False,'source_mask_v3_stable':'v3 then added bondreturns output used by policy25/15 and nativeUidentityassert; actualsource masks unchanged; no sourceaudit/targetrewrite','sourceonly_formula_receipt_summary':[{'key':k,'formations':len([x for x in read_json(OUT/'input-formula-probe-v1.json')['rows']if x['key']==k])}for k in ['basket_covariance_selection','limit_up_opening_carry','own_state_variance_asymmetry','goodwill_balance_intensity','central_return_kurtosis']]})
print('directionevidence',reference(REPORT/'receipts/direction-evidence-v1.json'),flush=True)
r=stage_session(ledger(),phase='waiting_parent_direction');write_json(REPORT/'receipts/direction-wait-stage.json',r);print(r,flush=True)
