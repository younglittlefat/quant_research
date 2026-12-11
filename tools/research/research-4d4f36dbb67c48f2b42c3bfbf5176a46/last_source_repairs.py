from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
dst=Path(__file__).parent;s=CentralStore()
t=(dst/'policy_v3.py').read_text(encoding='utf8').replace("p['risk_raw']=np.nanmean(np.where(v&(delta[:-1]>=0),rn,np.nan),axis=0)","p['risk_raw']=-np.nanmean(np.where(v&(delta[:-1]>=0),rn,np.nan),axis=0)").replace("p['parent_raw']=-p.p_income_oper_cost/asset","p['parent_raw']=p.p_income_oper_cost/asset")
(dst/'policy_v4.py').write_text(t,encoding='utf8')
bundle=read_json(REPORT.parent/'research-eb07bfd254b7436fac6c1fef342cef2d/receipts/archive.json')['bundles']['artifacts'];manifest=read_json(s.resolve(bundle['sha256']));income_sha=manifest['files']['provider-income-manifest-v2.json']['sha256']
t=(dst/'provenance.py').read_text(encoding='utf8');a=t.index("source='quant-research:");b=t.index(";cash,cr=annual(",a);t=t[:a]+f"income,ir=annual('{income_sha}')"+t[b:]
t=t.replace("validate='many_to_one')","validate='many_to_one',suffixes=('_inherited',''))")
a=t.index('payment=[]');b=t.index("entry=a.context",a);t=t[:a]+"payment=[r for r in read_json(OUT/'source-audit.json')['rows'] if r['key']=='payment_delay_stability']\n"+t[b:]
(dst/'provenance_v3.py').write_text(t,encoding='utf8')
t=(REPORT/'plan-draft-v2.md').read_text(encoding='utf8').replace('方向草案 v2','方向草案 v3').replace('resid E(r_next\\|b_left≥0)|resid E','resid E(r_next\\|b_left≥0)|resid E')
t=t.replace('|resid E(r_next\\|b_left≥0)|FIRE72-03','|resid−E(r_next\\|b_left≥0)|FIRE72-03').replace('|raw−oper_cost/旧资产|raw供应商','|raw+oper_cost/旧资产|raw供应商').replace('`provenance_v2.py`','`provenance_v3.py`')
t+='\n父收益前补明：04正成本control按候选正分量取+oper_cost，差额可能只偏好高营业成本；01risk按spread减项取负非下降条件均值。最终实现policy_v4.py，旧v1/v2/v3保留；全部来源/公式最终诊断另见source-signal-diagnostics.json，未选名单/目标/账户。\n'
(REPORT/'plan-draft-v3.md').write_text(t,encoding='utf8')
write_json(OUT/'source-repair-errors.json',{'v1_error':'guessed normalized source path not actual oldworktree -> emptyversions','v2_error':'financial merge inherited oper_cost conflicted suffix_x/y -> KeyError','repairs':'actual archive identity and suffix declaration; old code/stdout preserved; no targets/accounts','old_refs':[{'path':str(dst/n),'sha256':file_hash(dst/n)} for n in ('provenance.py','provenance_v2.py')]})
print('sign-correct source/plan v3 created; old drafts remain',flush=True)
