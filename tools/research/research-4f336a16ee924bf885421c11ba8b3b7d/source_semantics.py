from common import *
from urllib.request import urlopen
import re,ast
from quant_research.adapters.storage import write_json,file_hash,read_json
from quant_research.continuity.session import reference
url='https://tushare.pro/document/2?doc_id=44';dest=OUT/'documentation/tushare-cashflow44.html';dest.parent.mkdir(parents=True,exist_ok=True)
if not dest.exists():dest.write_bytes(urlopen(url,timeout=60).read())
raw=dest.read_text(encoding='utf-8');text=re.sub('<[^>]+>',' ',raw)
fields=['comp_type','net_profit','prov_depr_assets','depr_fa_coga_dpba','amort_intang_assets','lt_amort_deferred_exp','im_net_cashflow_oper_act','credit_impa_loss','oth_loss_asset','use_right_asset_dep']
rows={}
for field in fields:
    at=text.find(field);assert at>=0,field;rows[field]=text[max(0,at-40):at+300]
for path in Path(__file__).parent.glob('*.py'):ast.parse(path.read_text(encoding='utf-8-sig'))
write_json(OUT/'source-semantics.json',{'official_url':url,'raw_ref':reference(dest),'field_contexts':rows,'three_consumption_columns':'specified disjoint labelled fixed/oilgas/biological depreciation, intangible amortization, longtermdeferredamortization. Neither first column nor sum includes every depreciationtype. use_right_asset_dep notcaptured and neverfilledzero.','prov_depr_assets':'reported indirectcashflow adjustment, not certified allimpairmentexpense or closing balance; maysignednegative and preserved; other credit/otherassetloss fields absent, notzero.','CFO_gap':'05 uses actualsamecashflow imCFO andnet_profit; onlyspecifiedpartial reconciliation, not complete bridge/workingcapital/freecash. directCFO consistency counted separately.','source_vintage':'current vendor 20261002 annual reportedtype1, first PIT unverified','rankings_generated':False,'targets_generated':False,'returns_observed':False,'syntax_checked':True})
print('official field semantics andprivateAST checked',flush=True)
