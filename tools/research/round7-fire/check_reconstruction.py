"""Explain original-to-current target differences without inspecting returns."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import write_json

ROOT=Path(__file__).resolve().parents[3]
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
base=pd.read_parquet(R6/'reference-snapshot-v2/fire/base_targets.parquet')
base['trade_date']=base.formation_date.dt.strftime('%Y%m%d')
b=base[base.trade_date.le('20260605')].set_index(['trade_date','ts_code']).target_weight
out=[]
for number in (33,34):
    p=next((ROOT/'artifacts/round7-fire/history').glob(f'*iter{number}_*/target_weight_ledger.csv'))
    old=pd.read_csv(p,dtype={'trade_date':str})
    oldbase=old[old.method_id.str.contains('after_tax_base_reproduction')].set_index(['trade_date','ts_code']).target_weight
    ix=oldbase.index.union(b.index);difference=(oldbase.reindex(ix,fill_value=0)-b.reindex(ix,fill_value=0))
    changed=difference[difference.abs()>1e-10]
    f=changed.reset_index(name='old_minus_current_weight')
    f.to_parquet(ROOT/f'artifacts/round7-fire/base-reconstruction-differences-{number}.parquet')
    out.append({'iteration':number,'original_base_rows':len(oldbase),'current_base_rows':len(b),
        'changed_rows':len(changed),'max_abs_weight_difference':float(changed.abs().max()),
        'changed_dates':sorted(f.trade_date.unique().tolist()),'head':f.head(10).to_dict('records'),
        'old_dates':oldbase.index.get_level_values(0).nunique(),'new_dates':b.index.get_level_values(0).nunique()})
write_json(ROOT/'artifacts/round7-fire/reconstruction-audit.json',out)
print(out)
