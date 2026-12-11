from common import *
import json
old=ROOT/'tools/research/research-82363f2af56c47d2acab6975598d0ac5/mechanism_audit.py';s=old.read_text(encoding='utf-8').replace('research-82363f2af56c47d2acab6975598d0ac5',RUN).replace("for role in ('information', 'matched'):","for role in required:")
s=s.replace("'style_fixed_reference'):","'style_fixed_reference','sector_cost_acceptance','style_error_cost','commodity_rc_balance','sector_stress_loss','trend_single_jump'):")
s=s.replace("if definition['kind']=='sector_diagonal_shrinkage':","if definition['kind'] in ('sector_diagonal_shrinkage','sector_cost_acceptance','sector_stress_loss'):")
s=s.replace("'risk_scale','target_gross'):","'risk_scale','target_gross','risk_utility_proxy','nominal_update_cost','opportunity_proxy','rc_squared_residual','bound_hits','market_negative_days','log_total63','log_max63','log_without_max63'):")
s=s.replace("path = REPORT / 'candidates'",'''import ast,numpy as np
role_states={}
for role in required:
 rr=pd.read_parquet(folder/('target-receipt-'+role+'.parquet'));valid=rr.loc[rr.risk_ready]
 states={'ready_days':len(valid),'fallback_days':int(rr.base_fallback.sum()),'selected':{str(k):int(v) for k,v in valid.selected.value_counts().items()}}
 if 'updated' in valid:states['internal_update_days']=int(valid.updated.fillna(False).sum())
 if 'internal_weights' in valid:
  vv=np.array([list(ast.literal_eval(x).values()) for x in valid.internal_weights]);states['internal_proportion_day_l1_mean']=float(np.abs(np.diff(vv,axis=0)).sum(axis=1).mean());states['internal_proportion_day_l1_max']=float(np.abs(np.diff(vv,axis=0)).sum(axis=1).max())
 if 'rc_squared_residual' in valid:states.update(rc_residual_mean=float(valid.rc_squared_residual.mean()),rc_residual_max=float(valid.rc_squared_residual.max()),boundary_days=int(valid.bound_hits.gt(0).sum()),boundary_day_share=float(valid.bound_hits.gt(0).mean()))
 role_states[role]=states
raw['role_states']=role_states
path = REPORT / 'candidates' ''')
(CODE/'mechanism_audit.py').write_text(s,encoding='utf-8',newline='\n')
print('mechanism ledger auditor prepared')