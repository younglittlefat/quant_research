"""Read the two specifically registered target originals and record exact bytes."""
from pathlib import Path
import json
import shutil
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire/history'
OLD=Path('D:/git/quant-research/artifacts/research-efficiency-round6/top10-evidence/top10-independent-review-v3.json')
store=CentralStore(); rows=[]
for r in read_json(OLD)['minimal_replay_inputs_remaining']['exact_target_originals']:
    target=OUT/r['run_id']/'target_weight_ledger.csv'
    target.parent.mkdir(parents=True,exist_ok=True)
    source=store.resolve(r['sha256'])
    if not target.exists():shutil.copyfile(source,target)
    assert file_hash(target)==r['sha256']
    df=pd.read_csv(target)
    row={**r,'path':str(target),'rows':len(df),'columns':list(df),'head':df.head(3).to_dict('records')}
    for c in ('item_id','strategy_id','trade_date','date','formation_date','execution_date','ts_code'):
        if c in df:
            row[c]={'unique':int(df[c].nunique()),'min':str(df[c].min()),'max':str(df[c].max())}
            if df[c].nunique()<40:row[c]['values']=sorted(df[c].dropna().unique().tolist())
    rows.append(row)
write_json(OUT/'target-recovery.json',rows)
print(json.dumps(rows,ensure_ascii=False,default=str))
