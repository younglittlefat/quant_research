"""Compare completed single-stock responses with preserved VIP conflicts."""
from pathlib import Path
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter();folder=PREP/'financial-single-stock-crosscheck-v1'
    require(not folder.exists(),'Financial crosscheck already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name)
    pointer_ref=ref(OUT/'index-financial-sources-latest.json')
    capture=Path(read_json(verify_ref(pointer_ref,ROOT))['root'])
    leaves_ref=ref(capture/'leaf-coverage.json');receipts_ref=ref(capture/'receipts.json')
    leaves=read_json(verify_ref(leaves_ref,ROOT));receipts=read_json(verify_ref(receipts_ref,ROOT))
    prior_ref=ref(PREP/'financial-captured-conflicts-v1/debt-conflicts.parquet')
    prior=pd.read_parquet(verify_ref(prior_ref,ROOT))
    keys=['ts_code','ann_date','f_ann_date','end_date','report_type','update_flag']
    fields=[c for c in prior if c not in keys];records=[]
    for code in sorted(prior.ts_code.unique()):
        selected=[r for r in leaves if r['endpoint']=='balancesheet' and r['params']['ts_code']==code]
        require(len(selected)==1 and selected[0]['coverage']=='complete_pagination','Individual crosscheck incomplete')
        leaf=selected[0];pages=[r for r in receipts if r['number'] in leaf['completed_page_numbers']]
        require(len(pages)==len(leaf['completed_page_numbers']),'Crosscheck page missing')
        current=pd.concat([pd.read_parquet(verify_ref(r['data_ref'],ROOT)) for r in pages],ignore_index=True)[keys+fields]
        old=prior[prior.ts_code.eq(code)].copy()
        for frame in [current,old]:
            for key in keys:frame[key]=frame[key].fillna('').astype(str).str.strip()
        unique=current.drop_duplicates(keys+fields)
        conflicts=unique[unique.duplicated(keys,keep=False)].sort_values(keys+fields).reset_index(drop=True)
        pd.testing.assert_frame_equal(conflicts,old.sort_values(keys+fields).reset_index(drop=True),check_dtype=False,check_exact=True)
        path=folder/(code+'-conflicts.parquet');conflicts.to_parquet(path,index=False)
        records.append(dict(symbol=code,query_id=leaf['query_id'],source_refs=[r['data_ref'] for r in pages],
            conflicting_rows=len(conflicts),conflict_ref=ref(path),status='same_conflicting_values_reproduced_by_single_stock_endpoint'))
    require(len(records)==4,'Financial conflict inventory changed')
    write_json(folder/'crosscheck.json',dict(status='source_conflict_confirmed_unresolved',records=records,
        blocked_recent_definitions=['I38-10','I39-04','I39-12'],prior_conflicts_ref=prior_ref,
        source_refs=[pointer_ref,leaves_ref,receipts_ref],code_ref=ref(folder/Path(__file__).name),
        seconds=time.perf_counter()-started,mysql_queries=0,provider_calls=0,candidate_returns_computed=0,
        boundary='All four single-stock queries completed and reproduce the original same-key numeric-versus-null money_cap ambiguity exactly. No arbitrary non-null preference, update-flag tie break, averaging or fabricated value is introduced. Historical frozen accounts retain their own source identity; the three consuming definitions remain explicitly blocked for recent source admission.'))
    print(dict(confirmed_conflicting_symbols=len(records),recent_blocked_definitions=3),flush=True)


if __name__=='__main__':main()
