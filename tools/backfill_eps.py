"""Resumable, bounded Tushare 5000-point VIP annual EPS repair, local files only."""
from pathlib import Path
import hashlib,json,os,time
import pandas as pd
import tushare as ts
from common.research_mysql_profile import apply_research_mysql_profile

root=Path(__file__).resolve().parents[1]
out=root/'artifacts/preparation/eps_provider'
out.mkdir(parents=True,exist_ok=True)
apply_research_mysql_profile('local-defaults')
token=os.environ.get('TUSHARE_TOKEN')
if not token:
    from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
    token=read_token()
if not token: raise RuntimeError('Existing Tushare credential is unavailable')
pro=ts.pro_api(token,timeout=25)
fields='ts_code,ann_date,end_date,eps,dt_eps,profit_dedt,dtprofit_to_profit,debt_to_assets,update_flag'
calls=0;receipts=[]
codes=sorted(set(pd.read_parquet(root/'artifacts/snapshots/stocks/formation_features.parquet',columns=['ts_code']).ts_code))
def fetch(period,first,last,selected):
    global calls
    key=hashlib.sha256(','.join(selected).encode()).hexdigest()[:12]
    target=out/f'period_v3_{period}_{key}.parquet'
    if target.exists(): f=pd.read_parquet(target)
    else:
        if calls>=64: raise RuntimeError('Bounded provider request budget exhausted')
        calls+=1
        # Never print provider exceptions, which may echo authenticated payloads.
        for attempt in range(3):
            try:
                f=pro.fina_indicator_vip(period=period,ts_code=','.join(selected),fields=fields,limit=10000)
                break
            except Exception:
                if attempt==2: raise RuntimeError('EPS provider request failed after three attempts') from None
                time.sleep(2)
        f.to_parquet(target,index=False)
    if len(f)>=10000: raise RuntimeError('Provider response cap reached; instrument partition required')
    if not len(f) or not f.end_date.eq(period).all() or not f.ts_code.isin(selected).all():
        raise RuntimeError('Provider missing requested fiscal partition')
    receipts.append({'file':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'rows':len(f),'period':period,'first':first,'last':last})
    return f
frames=[]
for year in range(2019,2026):
    f=pd.concat([fetch(f'{year}1231',f'{year+1}0101','20260909',codes[i:i+500]) for i in range(0,len(codes),500)],ignore_index=True)
    frames.append(f)
    print(json.dumps({'period':year,'rows':len(f),'recurring_profit_nonnull':int(f.profit_dedt.notna().sum()),'requests':calls}),flush=True)
all_rows=pd.concat(frames,ignore_index=True).drop_duplicates()
all_rows=all_rows[all_rows.ts_code.isin(codes)].reset_index(drop=True)
target=root/'artifacts/snapshots/stocks/eps_supplement.parquet'
all_rows.to_parquet(target,index=False)
pd.testing.assert_frame_equal(all_rows,pd.read_parquet(target))
manifest_path=target.parent/'manifest.json'
manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
manifest['entries']['eps_supplement']={'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'rows':len(all_rows),'source':'Tushare fina_indicator_vip','minimum_points':5000,'additional_permission':False,'partition_receipts':receipts,'provider_requests':calls,'vintage':'2026-09-09 current provider version; not first-vintage PIT'}
manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
