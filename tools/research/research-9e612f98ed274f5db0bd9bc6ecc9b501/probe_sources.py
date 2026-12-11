from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
import pandas as pd
ev=pd.read_parquet(OUT/'source-actions-v1.parquet');print('ACTIONCOLS',list(ev.columns),flush=True);print(ev[ev.ts_code.isin(['511010.SH','511260.SH'])].to_dict('records'),flush=True)
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));print('NATIVEACTION',a.market.actions[:2],flush=True)
prev=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-09/artifacts/research-sessions/research-8f71cf0e948e4323b0b41952c98a1ba6');store=CentralStore();refs=[]
for i in range(1,6):
    item=f'FIRE77-{i:02}';root=prev/'campaign'/item/'bank_fire_cashflow';plan=root/'plan.json';result=root/'items'/item/'result.json'
    for kind,fp in [('plan',plan),('result',result)]:
        sha=file_hash(fp);raw=store.resolve(sha);assert file_hash(raw)==sha;dest=OUT/'history/previous/campaigns'/item/f'{kind}.json';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());r=read_json(raw)
        refs.append({'item':item,'kind':kind,'original':str(fp),'sha256':sha,'readback':str(dest)})
        print(item,kind,'keys',list(r),flush=True)
write_json(OUT/'history-previous-campaign-originals-v2.json',{'refs':refs,'no_separate_trials':True,'corrects':'v1walkemptybecausecompactcomparisonscontainidsnotrefs; actualpreserved campaignplan/result allNASverified'})
