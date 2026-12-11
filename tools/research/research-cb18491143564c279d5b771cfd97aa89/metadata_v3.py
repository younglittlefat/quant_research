from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash,write_json
p=Path(__file__).with_name('policy_v2.py');sha=file_hash(p);dest=OUT/'policy-v2-preserved'/sha/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());CentralStore().stage_object(p,expected=sha)
t=p.read_text(encoding='utf8').replace("available_at=r.available_at","available_at=day").replace("'annual_available':available_at","'annual_available':r.available_at")
t=t.replace("available_at=max(available_at,r.fin_available);used['financial_available']=r.fin_available", """used['financial_available']=r.fin_available
                ix=a.market.calendar.searchsorted(r.prior64_balance_visible,side='right');asset_available=a.market.calendar[ix]
                assert asset_available<=day
                used.update({'annual_fiscal_end':r.end_date,'fin_fiscal_end_exact':r.end_date,'prior_asset_fiscal_end':r.prior64_balance_fiscal_end,'prior_asset_visible':r.prior64_balance_visible,'prior_asset_available':asset_available,'financial_field_available':{c:r.fin_available for c in ('net_cashchange','disposal_longassets','disposal_business','CFO','invest_CF')}})""")
Path(__file__).with_name('policy_v3.py').write_text(t,encoding='utf8')
write_json(OUT/'metadata-source-revision.json',{'policy_v2_preserved_ref':{'path':str(dest),'sha256':sha},'policy_v3_ref':{'path':str(Path(__file__).with_name('policy_v3.py')),'sha256':file_hash(Path(__file__).with_name('policy_v3.py'))},'reason':'Conservative target available_at=formation close for all roles; every original annual/disposal/CFO/investment/priorasset source date separately recorded. Previousasset nextsession availability explicit. No target calls.'})
draft=REPORT/'direction-draft-v2.md';sha=file_hash(draft);dest=OUT/'direction-v2-preserved'/sha/draft.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(draft.read_bytes());CentralStore().stage_object(draft,expected=sha)
t=draft.read_text(encoding='utf8').replace('NASDAQ读回','NAS读回').replace('源脚本两个失败','源脚本失败').replace('前四价格问题','01/03/04/05价格来源池').replace('不调整、不删除、不归因于某公司强平或特定制度原因','原因未核实；margin-origin-audit.json逐异常date/code向上游原margin.parquet与NAS同哈希对象反查，确认字段/元单位/日期pivot/前日索引未改写。目标可用日统一保守记形成日，02另列每原财报字段和上一年资产实际nextsession日期。不调整、不删除、不归因于某公司强平或特定制度原因')
t += '\n最终收益前代码为policy_v3.py；policy_v2原字节保全，sources_v3.py不变。source-audit-v3.json先前\"Reported broker totals can differ\"只是笼统限制，并非异常原因查明；以margin-origin-audit.json的unknown原因及逐值证明为准，不将误差归因券商/清算。\n'
(REPORT/'direction-draft-v3.md').write_text(t,encoding='utf8');print('policy_v3 conservative metadata and draft-v3 ready; prior bytes preserved',flush=True)
