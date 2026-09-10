"""Rebuild a versioned quote panel; never turn an unexplained gap into a suspension."""
from pathlib import Path
import shutil
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash

ROOT=Path(__file__).resolve().parents[1]


def main():
    old=Snapshot(ROOT/'artifacts/snapshots-fsta-v2/fsta')
    supplement=ROOT/'artifacts/fsta-preparation/supplements'
    sm=read_json(supplement/'manifest.json')
    def read(name):
        p=supplement/sm['entries'][name]['file']
        if file_hash(p)!=sm['entries'][name]['sha256']:raise ValueError(name+' hash')
        return pd.read_parquet(p)
    raw=read('raw_daily');raw.trade_date=pd.to_datetime(raw.trade_date)
    limits=read('limits');limits.trade_date=pd.to_datetime(limits.trade_date)
    susp=read('suspensions');susp.trade_date=pd.to_datetime(susp.trade_date)
    life=read('lifecycle');life['delist_date']=pd.to_datetime(life.delist_date,errors='coerce')
    calendar=pd.DatetimeIndex(sorted(old.table('prices').trade_date.unique()))
    symbols=sorted(set(old.table('financial_targets').ts_code)|set(old.table('base_targets').ts_code))
    rows=[];repairs=[];unknown=[]
    suspkeys=set(zip(susp.loc[susp.suspend_type.eq('S'),'trade_date'],susp.loc[susp.suspend_type.eq('S'),'ts_code']))
    for code in symbols:
        quoted=raw[raw.ts_code.eq(code)].sort_values('trade_date').set_index('trade_date')
        if quoted.empty:raise ValueError('No raw history: '+code)
        lim=limits[limits.ts_code.eq(code)].set_index('trade_date')
        history=quoted.reindex(quoted.index.union(calendar)).sort_index()
        history['adjusted_close']=history.close_price*history.adj_factor
        history['prior_mark']=history.adjusted_close.ffill().shift(1)
        history['adv20']=history.amount.rolling(20,min_periods=10).mean().shift(1)*1000
        history=history.reindex(calendar)
        delists=life.loc[life.ts_code.eq(code),'delist_date'].dropna()
        delist=delists.min() if len(delists) else pd.NaT
        first=quoted.index.min()
        for day,r in history.iterrows():
            if day<first:continue
            dead=pd.notna(delist) and day>=delist
            missing=not np.isfinite(r.open_price) or not np.isfinite(r.close_price)
            suspended=(day,code) in suspkeys
            if dead:
                op=cl=0.;suspended=True;up=down=0.
                reason='delisted_zero_recovery'
            elif missing and suspended:
                op=cl=float(r.prior_mark);up=float('inf');down=-float('inf')
                if not np.isfinite(op):raise ValueError('Suspension has no preceding mark: '+code)
                reason='documented_suspension_prior_mark'
            elif missing:
                unknown.append({'trade_date':str(day.date()),'ts_code':code,'last_raw_date':str(quoted.index.max().date()),'delist_date':str(delist)})
                continue
            else:
                op=float(r.open_price*r.adj_factor);cl=float(r.close_price*r.adj_factor)
                if day in lim.index:
                    up=float(lim.loc[day,'up_limit']*r.adj_factor);down=float(lim.loc[day,'down_limit']*r.adj_factor)
                else:
                    legacy=old.table('prices')
                    hit=legacy[legacy.ts_code.eq(code)&legacy.trade_date.eq(day)]
                    up=float(hit.up_limit.iloc[0]) if len(hit) else np.nan
                    down=float(hit.down_limit.iloc[0]) if len(hit) else np.nan
                suspended=suspended or not (np.isfinite(r.volume) and r.volume>0)
                reason='raw_daily'
            rows.append({'trade_date':day,'ts_code':code,'open':op,'close':cl,'is_suspended':suspended,
                         'up_limit':up,'down_limit':down,'adv20':float(r.adv20) if np.isfinite(r.adv20) else 0.,'is_delisted':bool(dead)})
            if reason!='raw_daily':repairs.append({'trade_date':day,'ts_code':code,'reason':reason,'mark':cl,'delist_date':delist})
    out=ROOT/'artifacts/fsta-preparation/quote-repair';out.mkdir(parents=True,exist_ok=True)
    write_json(out/'unknown_gaps.json',unknown)
    pd.DataFrame(repairs).to_parquet(out/'repairs.parquet',index=False)
    prices=pd.DataFrame(rows)
    prices.to_parquet(out/'prices.parquet',index=False)
    receipt={'unexplained_count':len(unknown),'known_repairs':len(repairs),'rows':len(prices),'symbols':len(symbols),'status':'blocked' if unknown else 'ready',
             'rule':'Only proven suspension carries last observable total-return mark; formal delisting assumes zero recovery, no sale or invented cash.'}
    write_json(out/'receipt.json',receipt)
    print(receipt,flush=True)
    print(unknown[:12],flush=True)
    if unknown:raise ValueError('Unexplained quote gaps require source repair before returns')
    dest=ROOT/'artifacts/snapshots-fsta-v3/fsta'
    if (dest/'manifest.json').exists():raise ValueError('Refuse overwriting frozen corrected snapshot')
    dest.mkdir(parents=True,exist_ok=True)
    entries=dict(old.manifest['entries'])
    for name,ref in entries.items():shutil.copy2(old.root/ref['file'],dest/ref['file'])
    for name in ['suspensions','limits','lifecycle']:
        ref=sm['entries'][name];shutil.copy2(supplement/ref['file'],dest/ref['file']);entries[name]=ref
    for name,file in [('prices','prices.parquet'),('quote_repairs','repairs.parquet')]:
        shutil.copy2(out/file,dest/file)
        frame=pd.read_parquet(dest/file)
        entries[name]={'file':file,'sha256':file_hash(dest/file),'rows':len(frame),'columns':list(frame),'source':'versioned source correction; '+receipt['rule']}
    write_json(dest/'manifest.json',{**old.manifest,'entries':entries,'parent_snapshot':old.identity,'quote_repair':receipt})
    print('Corrected snapshot',Snapshot(dest).identity,flush=True)


if __name__=='__main__':main()
