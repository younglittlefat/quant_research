"""Read frozen source/target states; no re-ranking and no new accounts."""
from study import OUT,policy
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import pandas as pd
import argparse
def main(item):
    proof=read_json(OUT/'target-preflight.json')[item];raw=pd.read_parquet(OUT/'source-signal-diagnostics.parquet');rows={}
    key=policy.KEYS[int(item[-2:])-1]
    for role,states in proof['formation_states'].items():
        active=[s for s in states if not s['warmup']];names=[c for s in active for c in s['selected']]
        chosen=pd.DataFrame([dict(v,formation=s['formation']) for s in active for v in s['selected_source_values']]);rd=[]
        for s in active:
            z=raw[raw.key.eq(key)&pd.to_datetime(raw.formation).eq(pd.Timestamp(s['formation']))&raw.ts_code.isin(s['selected'])]
            if len(z):rd.extend(z.to_dict('records'))
        rows[role]={'new_rule_formations':len(active),'selected_stock_seats':len(names),'distinct_selected_names':len(set(names)),'seats_are_not_independent_events':True,'selected_component_min_max':{c:[float(chosen[c].min()),float(chosen[c].max())] for c in chosen.columns if c.endswith('_raw')},'raw_source_components':rd,'frozen_selected_values':chosen.to_dict('records')}
    write_json(OUT/'analysis'/item/'selected-source-counts.json',{'item_id':item,'key':key,'source_diagnostics_ref':reference(OUT/'source-signal-diagnostics.parquet'),'frozen_targets_ref':reference(OUT/'target-preflight.json'),'roles':rows,'run_boundary_ties':proof['run_boundary_ties'],'limits':'selected seats repeat source years/windows; descriptive selected component ranges do not certify independent power or causality'})
    print(item,'frozen selection source components read',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
