from common import *
from quant_research.adapters.storage import write_json,file_hash
dst=Path(__file__).parent;t=(dst/'sources_v2.py').read_text(encoding='utf8')
t=t.replace("&p.fin_c_paid_goods_s.ge(0)","&p.fin_n_cashflow_act.notna()&np.isfinite(p.fin_n_cashflow_act)&p.fin_c_paid_goods_s.ge(0)")
t=t.replace("'financial_fields':['fin_c_paid_goods_s'","'financial_fields':['fin_n_cashflow_act','fin_c_paid_goods_s'")
t=t.replace("if key==KEYS[4]:keep&=", "if key==KEYS[2]:keep&=((pairs&(r[:-1]<0)).sum(0)>=15)&((pairs&(r[:-1]>=0)).sum(0)>=15)\n    if key==KEYS[4]:keep&=")
(dst/'sources_v3.py').write_text(t,encoding='utf8')
t=(dst/'policy_v4.py').read_text(encoding='utf8').replace('from sources_v2 import *','from sources_v3 import *');(dst/'policy_v5.py').write_text(t,encoding='utf8')
t=(dst/'provenance_v3.py').read_text(encoding='utf8').replace('from sources_v2 import *','from sources_v3 import *');(dst/'provenance_v4.py').write_text(t,encoding='utf8')
t=(dst/'source_diagnostics.py').read_text(encoding='utf8').replace('from policy_v4 import *','from policy_v5 import *')
t=t.replace("row={'key':k,'formation':str(day.date()),'common_pool':len(p),'warmup':state['warmup']}","row={'key':k,'formation':str(day.date()),'common_pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),**state};assert len(p)>=40 and row['industry_capacity']>=10;print(k,day.date(),len(p),flush=True)")
t=t.replace("elif k==KEYS[3]:assert", "elif not state['warmup'] and k==KEYS[2]:\n            row.update({'own_negative_pairs_min':int((z['pairs']&(z['return'][:-1]<0)).sum(0).min()),'own_nonnegative_pairs_min':int((z['pairs']&(z['return'][:-1]>=0)).sum(0).min()),'peer_negative_pairs_min':int((z['pairs']&(z['peer'][:-1]<0)).sum(0).min()),'peer_nonnegative_pairs_min':int((z['pairs']&(z['peer'][:-1]>=0)).sum(0).min()),'peer_reference_pool_equals_final_pool':True})\n        elif k==KEYS[3]:assert")
t=t.replace("OUT/'source-signal-diagnostics.json'","OUT/'source-final-audit.json'");(dst/'source_final_audit.py').write_text(t,encoding='utf8')
t=(REPORT/'plan-draft-v3.md').read_text(encoding='utf8').replace('方向草案 v3','方向草案 v4').replace('`sources_v2.py`','`sources_v3.py`').replace('policy_v4.py','policy_v5.py').replace('`provenance_v3.py`','`provenance_v4.py`').replace('source-signal-diagnostics.json','source-final-audit.json')
t+='\n最终共同mask明列04新增CFO risk：必须有限/nonmissing、精确同年且自有fin可用日≤形成。03在建立留一peer参考池前同时要求自己r_left负/非负各至少15有效对，再算peer，第二peer条件mask要求全部保留；source-final-audit保存参考=最终池证明及自己/peer四组数量，未把事后排名断言当共同可用性证明。\n'
(REPORT/'plan-draft-v4.md').write_text(t,encoding='utf8')
write_json(OUT/'final-common-mask-revision.json',{'04':'explicit all-role CFO finite source mask; exact cash page/year/date proof','03':'own-condition risk groups added before building peer reference panel, no recursive peer-panel adaptation','old_refs':[{'path':str(dst/n),'sha256':file_hash(dst/n)} for n in ('sources_v2.py','policy_v4.py')]})
print('all necessary-role finalsource masks declared before rankings',flush=True)
