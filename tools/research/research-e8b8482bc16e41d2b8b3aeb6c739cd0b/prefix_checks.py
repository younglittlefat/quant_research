"""Check every R89 formation against a prefix-only update of the frozen target state."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import read_pages
from quant_research_signals.dynamic_etf import cohort_sessions, passive_weights
from quant_research_signals.dynamic_etf_trend import select_seats


def run(root):
    source=root/'phase2b-formation'
    frames=[pd.read_parquet(source/(s+'.parquet')) for s in ('price','open','close','amount')]
    masks=pd.read_parquet(source/'eligible.parquet')
    days=masks.index
    positions={d:i for i,d in enumerate(days.strftime('%Y%m%d'))}
    cohorts=cohort_sessions(days)
    relevant=np.unique(np.concatenate([days.get_indexer(d[:-1]) for d in cohorts.values()]))
    refs=json.loads((root/'phase2b-studies/continuous_2020-market.json').read_bytes())
    mature=np.full(masks.shape[1],len(days),dtype=int)
    end=np.full_like(mature,len(days))
    volume=np.zeros(masks.shape,dtype=bool)
    with ZipFile(CentralStore().resolve(refs['packet']['sha256'])) as packet:
        master={e['ts_code']:e for e in json.loads(packet.read('directory.json'))}
        for j,s in enumerate(masks.columns):
            row=master[s]
            if row['list_date']:
                mature[j]=days.searchsorted(pd.Timestamp(row['list_date']))+62
            if row['delist_date']:
                end[j]=days.searchsorted(pd.Timestamp(row['delist_date']))
            for page,records in read_pages(BytesIO(packet.read('raw/'+s+'.zip'))):
                if page['api']=='fund_daily':
                    for bar in records:
                        if bar['trade_date'] in positions:
                            volume[positions[bar['trade_date']],j]=bool(bar['vol'] and bar['vol']>0)
    logs=np.log(frames[0]/frames[0].shift()).to_numpy()
    amt=frames[-1].to_numpy()
    liquidity={}
    for i in relevant:
        median=np.median(amt[i-19:i+1],axis=0)
        active=(i>=mature)&(i<end)&volume[i]&(median>=10000)&(logs[i-59:i+1].std(axis=0)>=.003)
        if not np.array_equal(active,masks.iloc[i].to_numpy()):
            raise ValueError('independent prefix membership differs '+str(days[i]))
        liquidity[days[i]]=pd.Series(median[active],index=masks.columns[active])
    names=('compression_breakout','intraday_pressure','volume_confirmation','acceleration','pullback_restart')
    summaries={}
    for cohort,dates in cohorts.items():
        grids=json.loads((root/'formation-targets'/(cohort+'.json')).read_bytes())
        cases={}
        for num,name in enumerate(names,1):
            step=1 if num==1 else 5
            for direct in (False,True):
                role=f'TS89-{num:02}'+('-control' if direct else '')
                previous=frozenset()
                compared=set()
                for day in dates[:-1:step]:
                    active=liquidity[day].index
                    available=masks.columns[masks.columns.isin(active.union(list(previous)))]
                    prefix=[f.loc[:day].tail(61).loc[:,available] for f in frames]
                    chosen=select_seats(name,*prefix,pd.Series(available.isin(active),index=available),control=direct,prior=previous)
                    key=str(day.date())
                    rebalance=step!=1 or previous!=chosen
                    if ((key in grids[role]) != rebalance or
                        rebalance and grids[role][key]!={s:1/len(chosen) for s in chosen}):
                        raise ValueError(('prefix target differs',cohort,role,day))
                    if rebalance:
                        compared.add(key)
                    previous=chosen
                if compared!=set(grids[role]):
                    raise ValueError('unexpected formation outside the cohort clock')
                cases[role]=len(dates[:-1:step])
        for step in (1,5):
            for top in (20,None):
                role=('Passive-Full-Equal' if top is None else 'Passive-Top20-Liq')+'-'+str(step)
                for day in dates[:-1:step]:
                    liq=liquidity[day]
                    expected=({s:1/len(liq) for s in liq.index} if top is None else passive_weights(liq,top=top))
                    if grids[role][str(day.date())]!=expected:
                        raise ValueError(('prefix passive differs',cohort,role,day))
                cases[role]=len(dates[:-1:step])
        print(cohort,sum(cases.values()),flush=True)
        summaries[cohort]=cases
    (root/'phase2b-diagnostics/prefixes.json').write_text(json.dumps(dict(instruments=len(masks.columns),
        distinct_membership_dates=len(relevant),formation_role_checks=summaries,directory_vintage='retrospective',
        prior_state='induction from empty per independent cohort'),indent=2),encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    run(cli.parse_args().root)
