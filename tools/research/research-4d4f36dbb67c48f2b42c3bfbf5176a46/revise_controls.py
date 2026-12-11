from common import *
from quant_research.adapters.storage import write_json,file_hash
dst=Path(__file__).parent;t=(dst/'policy_v2.py').read_text(encoding='utf8')
t=t.replace("3:'extra',-1:'reverse'","3:'extra',4:'risk',-1:'reverse'")
t=t.replace("('candidate','control','parent','extra')","('candidate','control','parent','extra','risk')")
t=t.replace("p['extra_score']=p.extra_raw", "p['extra_score']=p.extra_raw;p['risk_raw']=np.nanmean(np.where(v&(delta[:-1]>=0),rn,np.nan),axis=0);p['risk_score']=stocks.residual_score(p,p.risk_raw)")
t=t.replace("p['extra_raw']=-np.nanvar(r,axis=0)","p['extra_raw']=-np.nanvar(h+gn,axis=0);p['risk_raw']=-np.nanvar(r,axis=0)")
t=t.replace("('candidate','control','extra')","('candidate','control','extra','risk')")
t=t.replace("p['parent_raw']=difference(r,condition,v);p['extra_raw']=-np.nanvar(np.where(v,rn,np.nan),axis=0)","p['parent_raw']=difference(r,condition,v);p['extra_raw']=-np.nanvar(np.where(v,rn,np.nan),axis=0);p['risk_raw']=difference(rn,r<0,v)")
t=t.replace("p['extra_raw']=p.supplier_payable/asset", "p['extra_raw']=p.supplier_payable/asset;p['risk_raw']=p.fin_n_cashflow_act/asset")
t=t.replace("p['extra_raw']=-np.nanvar(np.where(v,z['return'],np.nan),axis=0)","p['extra_raw']=-np.nanvar(np.where(v,z['return'],np.nan),axis=0);p['risk_raw']=-np.nanmean(np.where(v,np.abs(delta),np.nan),axis=0)")
(dst/'policy_v3.py').write_text(t,encoding='utf8')
write_json(OUT/'control-revision-v3.json',{'risk_role':'fourth necessary control for each candidate, all five cases, no new mechanism count','02':'extra is raw -Var(h_t+g_next), risk raw-Var(r_next); control same-day raw -Cov(g,h), parent same-day original residual cov adaptation. No full-day serial-account control, limited temporal question; original component/bridge variances reported.','01':'risk is residual nonnegative-balance-condition next mean, both sides reported','05':'control cumulative valid daily log balance ratio; parent decline frequency; risk meanabs balance daily change','source_v2':'peer keep2 all assertion prevents post-reference mask removal; reference pool final eligible pool only when unchanged'})
print('v3 fourth necessary controls drafted before targets',flush=True)
