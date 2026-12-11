from common import *
from quant_research.adapters.storage import read_json,write_json
import pandas as pd,numpy as np
proof=read_json(OUT/'target-preflight.json')
for item,z in proof.items():
 rows=[]
 for role,states in z['formation_states'].items():
  for st in states:
   p=pd.DataFrame(st['selected_source']);r={'role':role,'formation':st['formation'],'warmup':st['warmup'],'industry_counts':p.industry_name.value_counts().to_dict(),'selected_main_score_min':min(st['selected_main_scores'].values()),'selected_main_score_max':max(st['selected_main_scores'].values())}
   if item=='FIRE76-02':
    P=p.cash76_c_pay_dist_dpcp_int_exp;M=p.cash76_incl_dvd_profit_paid_sc_ms;r.update(minority_zero=int(M.eq(0).sum()),minority_ratio_mean=float((M/P).mean()),minority_paid_total=float(M.sum()),mixed_payment_total=float(P.sum()))
   elif item=='FIRE76-03':
    parts=p[['cash76_decr_inventories','cash76_decr_oper_payable','cash76_incr_oper_payable']];W=parts.sum(axis=1);F=p.cash76_im_net_cashflow_oper_act;r.update(working_components_total=parts.sum().to_dict(),W_negative=int(W.lt(0).sum()),imCFO_total=float(F.sum()),remaining_partial_total=float((F-W).sum()),partial_negative=int((F-W).lt(0).sum()))
   elif item=='FIRE76-04':
    D=p.cash76_decr_def_inc_tax_assets;L=p.cash76_incr_def_inc_tax_liab;net=(D+L).abs();gross=D.abs()+L.abs();r.update(opposite_sign=int((D*L).lt(0).sum()),exact_nonzero_cancellation=int((net.eq(0)&gross.gt(0)).sum()),both_zero=int(gross.eq(0).sum()),net_abs_total=float(net.sum()),gross_abs_total=float(gross.sum()),net_to_gross_median=float((net/gross.replace(0,np.nan)).median()),asset_component_total=float(D.sum()),liability_component_total=float(L.sum()))
   elif item=='FIRE76-05':
    M=p.cash76_n_disp_subs_oth_biz;F=p.cash76_n_cashflow_act;r.update(acquisition_negative=int(M.lt(0).sum()),acquisition_zero=int(M.eq(0).sum()),acquisition_total=float(M.sum()),directCFO_total=float(F.sum()),remaining_partial_total=float((F-M).sum()),fixed_asset_payment_total=float(p.cash76_c_pay_acq_const_fiolta.sum()))
   rows.append(r)
 d=OUT/'analysis'/item/'selected-source-counts.json';write_json(d,{'item':item,'rows':rows,'scope':'Read frozen formationstates only; totals across ten selected companies are source diagnostics, no paidcash/return/independent count or causality. Annualcomponents are signed and sourcevintage conditional.'})
 print(item,'selected frozen component diagnostics saved',flush=True)
