"""Read back the first completed item and compare its Base to the pre-candidate correction."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash

ROOT=Path(__file__).resolve().parents[1]
run=ROOT/'artifacts/runs/fsta-round02'
item=read_json(run/'financial_sector_tactical_allocation/items/FSTA02-01/result.json')
store=RunStore(run/'_accounts')
rows={}
for role,ref in item['accounts'].items():
    tables,manifest=store.load_account(ref['account_id'],ref['identity'],required=True)
    assert file_hash(store.root/'accounts'/ref['account_id']/'manifest.json')==ref['manifest_sha256']
    rows[role]={'tables':len(tables),'rows':sum(len(f) for f in tables.values()),'audit':ref['audit']['status']}
    if role=='control':
        for name in ['daily_equity','holdings','trade_ledger']:
            prior=pd.read_parquet(ROOT/'artifacts/fsta-preparation/corrected-base'/(name+'.parquet'))
            pd.testing.assert_frame_equal(prior,tables[name],check_exact=True)
write_json(ROOT/'reports/fsta-round02/first_item_readback.json',{'status':'passed','roles':rows,'corrected_base_exact_match':True,
           'source_version':'v4 adds only balance-sheet inputs to v3; corrected Base quote bytes unchanged',
           'comparison':item['comparison'],'inference':item['inference']})
print({'status':'passed','roles':len(rows),'base_exact':True,'comparison':item['comparison']})
