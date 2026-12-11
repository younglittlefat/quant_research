"""Post-return source-only02 reverse tie difference; no new account/return trial."""
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import read_json,write_json
import policy_v3 as policy

a=FIRERound6(Context(policy.old.Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
f,e=policy.sources(a);proof=read_json(policy.OUT/'target-preflight-v2.json')['FIRE69-02']['formation_states']['reverse']
rows=[]
for state in proof:
    day=pd.Timestamp(state['formation']);p,_=policy.pool('capital_cash_sleeves',f,day,e,a.market,None,None,score=False)
    names=[];industry={}
    for row in p.sort_values(['cash_season','cash_mean','ts_code'],ascending=[True,False,True]).itertuples():
        if industry.get(row.industry,0)>=2:continue
        names.append(row.ts_code);industry[row.industry]=industry.get(row.industry,0)+1
        if len(names)==6:break
    current=state['cash_names'];floor=state['floor_names']
    current_weight={c:((c in floor)+(c in current))/24. for c in set(floor+current)}
    alt_weight={c:((c in floor)+(c in names))/24. for c in set(floor+names)}
    rows.append({'formation':str(day.date()),'actual_low_low_cash_names':current,'old_style_low_primary_high_tie_cash_names':names,'list_differs':set(current)!=set(names),'only_actual':sorted(set(current)-set(names)),'only_old_style':sorted(set(names)-set(current)),'combined_l1_target_weight_difference':sum(abs(current_weight.get(c,0)-alt_weight.get(c,0)) for c in set(current_weight)|set(alt_weight))})
write_json(policy.OUT/'reverse-tie-diagnostic-v1.json',{'item_id':'FIRE69-02','after_returns':True,'new_accounts':0,'rows':rows,'different_formations':sum(r['list_differs'] for r in rows),'scope':'Pure source-based six-name reverse target tie diagnostic; no returns calculated for the alternative, no candidate count. Actual frozen reverse still low primary/low cash_mean, normal candidate and controls unaffected.'})
print('Post-return reverse tie source diagnostic; differing formations',sum(r['list_differs'] for r in rows),flush=True)
