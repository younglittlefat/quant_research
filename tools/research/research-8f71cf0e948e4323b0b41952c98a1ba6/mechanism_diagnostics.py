"""Frozen-target/source interpretation only, no selection or account recomputation."""
from common import *
from study import policy,directions
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import pandas as pd
import argparse
def main(item):
 key=policy.KEYS[int(item[-2:])-1];proof=read_json(OUT/'target-preflight.json')[item];records={};summary={}
 for role,states in proof['formation_states'].items():
  rows=[]
  for st in states:
   z={'formation':st['formation'],'warmup':st['warmup'],'selected':st['selected'],'selected_main_scores':st['selected_main_scores']}
   p=pd.DataFrame(st['selected_source'])
   if key==policy.KEYS[0]and not st['warmup']:
    z.update(own_tail_frequency=(p.own_tail_count/p.valid_count).tolist(),peer_tail_frequency=(p.peer_tail_count/p.valid_count).tolist(),valid_counts=p.valid_count.tolist())
   elif key==policy.KEYS[1]:
    c=p.cash76_c_recp_return_invest;s=p.cash76_invest_loss
    z.update(bothzero=int((c.eq(0)&s.eq(0)).sum()),net_zero=int(c.add(s).eq(0).sum()),opposite_sign=int(c.mul(s).lt(0).sum()),gross_values=(c.abs()+s.abs()).tolist())
   elif key==policy.KEYS[2]:
    c=p.cash76_loss_fv_chg;prev=p.prior77_cash76_loss_fv_chg
    z.update(bothzero=int((c.eq(0)&prev.eq(0)).sum()),unchanged=int(c.eq(prev).sum()),opposite_sign=int(c.mul(prev).lt(0).sum()),signed_change=(c-prev).tolist())
   elif key==policy.KEYS[3]:
    c=p.p_cash_c_paid_for_taxes;prev=p.prior_p_cash_c_paid_for_taxes
    z.update(current_zero=int(c.eq(0).sum()),previous_zero=int(prev.eq(0).sum()),unchanged=int(c.eq(prev).sum()),signed_change=(c-prev).tolist())
   elif key==policy.KEYS[4]:
    x=p[['annual0','annual1','annual2']].to_numpy(float);z.update(selected_annual_sum=x.sum(0).tolist(),selected_min_of_sum=float(x.sum(0).min()),selected_sum_of_min=float(x.min(1).sum()),weak_year_counts={str(i):int((x.argmin(1)==i).sum())for i in range(3)},greedy_trace=st['greedy_trace'],mean_tiebreak_changed_slots=sum(t['mean_changed_primary_tie']for t in st['greedy_trace']))
   rows.append(z)
  records[role]=rows
  summary[role]={'formations':len(rows),'mean_tiebreak_changed_slots':sum(r.get('mean_tiebreak_changed_slots',0)for r in rows),'selected_net_zero_rows':sum(r.get('net_zero',0)for r in rows),'selected_bothzero_rows':sum(r.get('bothzero',0)for r in rows),'unchanged_rows':sum(r.get('unchanged',0)for r in rows)}
 write_json(OUT/'analysis'/item/'selected-source-counts.json',{'item':item,'frozen_preflight_ref':reference(OUT/'target-preflight.json'),'summary':summary,'formation_rows':records,'method':'Frozen selected sources and trace read only; means/ties can confound portfolio increment. Publication/source rows, targets, fills and power remain different.'})
 print(item,'selected source/tie evidence',summary,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
