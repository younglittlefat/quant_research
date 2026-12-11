"""Exercise the R89 functions on the opening weeks of the early cohort without computing P&L."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import directory, read_pages
from quant_research_signals.dynamic_etf import eligibility
from quant_research_signal_runtime.dynamic_etf_trend import form_targets, orders_for_close


def inputs(root):
    rights=json.loads((root/'readback-split-rights/events.json').read_bytes())
    digest=rights['parent_source_sha256']
    raw=CentralStore().resolve(digest).read_bytes()
    if sha256(raw).hexdigest()!=digest:
        raise ValueError('invalid original packet')
    with ZipFile(BytesIO(raw)) as packet:
        versions=json.loads(packet.read('metadata.json'))['source_versions']
        def member(name):
            data=packet.read('raw/'+name)
            if sha256(data).hexdigest()!=versions[name]['sha256']:
                raise ValueError('instrument bytes differ')
            return BytesIO(data)
        master=member('master.zip')
        full=pd.Index(sorted(r['cal_date'] for p,rows in read_pages(master)
                    if p['api']=='trade_cal' and p['params']['exchange']=='SSE' for r in rows))
        sessions=full[(full>='20150105') & (full<='20150123')]
        days=full[full.get_loc(sessions[0])-63:full.get_loc(sessions[-1])+1]
        for event in rights['events']:
            if days[0]<=event['first_observed_post_record_open'].replace('-','')<=days[-1]:
                raise ValueError('probe window contains a unit change')
        columns=[{} for _ in range(5)]
        for identity in directory(master):
            code=identity['ts_code']
            bars=[]
            cash={}
            for page,rows in read_pages(member(code+'.zip')):
                if page['api']=='fund_daily':
                    bars.extend(r for r in rows if days[0]<=r['trade_date']<=days[-1])
                if page['api']=='fund_div':
                    for row in rows:
                        ex=row['ex_date']
                        if row['div_proc']!='实施' or ex not in days:
                            continue
                        if row['imp_anndate']>ex or cash.setdefault(ex,row['div_cash'])!=row['div_cash']:
                            raise ValueError('ambiguous or later cash fact in probe')
            df=pd.DataFrame(bars,columns=['trade_date','close','open','amount','vol']).set_index('trade_date').reindex(days).astype(float)
            rawclose=df.close.where(df.close>0)
            distributions=pd.Series(cash,dtype=float).reindex(days,fill_value=0.)
            if (rawclose.isna() & distributions.ne(0)).any():
                raise ValueError('unpriced dividend in probe')
            scale=(1+distributions/rawclose).fillna(1.).cumprod()
            price=rawclose*scale
            # Maturity refers to the full exchange grid rather than the shortened feature window.
            returns=np.log(price/price.shift())
            mask,_=eligibility(full,identity['list_date'],identity['delist_date'],df.vol.reindex(full),
                               df.amount.reindex(full),returns.reindex(full))
            for column,series in zip(columns,(price,df.open,rawclose,df.amount,mask.loc[days])):
                column[code]=series
    frames=[pd.DataFrame(c) for c in columns]
    for frame in frames:
        frame.index=pd.to_datetime(frame.index)
    return pd.to_datetime(sessions),frames


def probe(root):
    sessions,frames=inputs(root)
    names={c:f'anon_{i}' for i,c in enumerate(reversed(frames[0].columns))}
    delta=pd.Timedelta(days=811)
    swapped=[f.iloc[:,::-1].rename(columns=names).set_axis(f.index+delta) for f in frames]
    results=[]
    for mechanism in ('compression_breakout','intraday_pressure','volume_confirmation','acceleration','pullback_restart'):
        for control in (False,True):
            def form(data,grid):
                return form_targets(mechanism,grid,*data,control=control)
            orders=form(frames,sessions)
            assert any(orders.values()),(mechanism,control,'no active observations')
            for j in range(1,len(sessions)):
                end=sessions[j]
                prefix={d:w for d,w in orders.items() if d<end}
                assert form([f.loc[:end] for f in frames],sessions[:j+1])==prefix
            altered=form(swapped,sessions+delta)
            assert altered=={d+delta:{names[c]:v for c,v in w.items()} for d,w in orders.items()}
            mark=next(d for d,w in orders.items() if w)
            state={'holdings':{},'total_value':100000.}
            buys=orders_for_close(orders,mark,state,frames[2])
            assert buys and buys==orders_for_close(orders,mark,state,frames[2].loc[:mark])
            results.append(dict(mechanism=mechanism,control=control,updates=len(orders),
                                nonempty=sum(bool(w) for w in orders.values()),prefixes=len(sessions)-1))
    out=root/'early-formation-probe.json'
    out.write_text(json.dumps(dict(results=results,source_columns=len(names),cohort_sessions=len(sessions),
                                   eligible_range=[int(v) for v in (frames[-1].loc[sessions].sum(axis=1).min(),
                                   frames[-1].loc[sessions].sum(axis=1).max())])),encoding='utf8')
    print(out.read_text(),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    probe(cli.parse_args().root)
