"""Check restored native incumbent decisions and collect the original R88 six annual benchmarks."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from types import ModuleType
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import read_pages
from quant_research_signal_runtime.trend_deployed import FrozenFamilyMix
from search_score import table


def check(root):
    archive=Path(CentralStore().archive_root)
    historical=archive/'quant_research/research/research-af3f761c0f4346edb98aad5b39f22a04/round88'
    provider=json.loads((historical/'provider.json').read_bytes())
    sources={}
    for row in provider['dependencies']:
        path=Path(row['path'])
        if (path.parent.name,path.stem) not in {('quant_research_signal_runtime','trend_deployed'),
            *(('quant_research_signals',name) for name in ('trend_deployed','trend_components','trend_orders','trend','model','trend_spiral'))}:
            continue
        local=Path('src')/path.parent.name/path.name
        if path.parent.name=='quant_research_signals' and path.stem=='trend_spiral':
            raw=(historical/'provider'/path.parent.name/path.name).read_bytes()
            if sha256(raw).hexdigest()!=row['sha256']:
                raise ValueError('archived T43 program differs')
            original=ModuleType('archived_t43')
            exec(compile(raw,str(path),'exec'),original.__dict__)
        elif sha256(local.read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError('prior registered signal dependencies differ '+str(local))
        sources[str(local)]=row['sha256']
    folder=root/'phase2b-incumbents'
    config=json.loads((folder/'family-mix.json').read_bytes())
    store=CentralStore()
    runtime=json.loads(store.resolve(config['original_runtime']['sha256']).read_bytes())
    quoted=pd.read_parquet(store.resolve(runtime['sources']['quotes']['sha256']))
    days=pd.DatetimeIndex(json.loads((root/'phase2b-studies/continuous_2020-market.json').read_bytes())['sessions'])
    tail=days[days>pd.Timestamp(runtime['dates'][-1])]
    extension=[]
    with ZipFile(store.resolve(config['tail_source']['sha256'])) as packet:
        for s in original.SYMBOLS:
            raw=packet.read('raw/'+s+'.zip')
            bars,adj={},{}
            for page,entries in read_pages(BytesIO(raw)):
                if page['api']=='fund_daily':
                    bars.update({e['trade_date']:e for e in entries})
                elif page['api']=='fund_adj':
                    adj.update({e['trade_date']:e['adj_factor'] for e in entries})
            for d in tail:
                k=d.strftime('%Y%m%d')
                extension.append(dict(trade_date=d,ts_code=s,adjusted_close=adj[k]*bars[k]['close'],
                                      amount_cny=bars[k]['amount']*1000))
    t43=pd.concat([quoted[quoted.ts_code.isin(original.SYMBOLS)],pd.DataFrame(extension)],ignore_index=True)
    prices=t43.pivot(index='trade_date',columns='ts_code',values='adjusted_close')[list(original.SYMBOLS)]
    amount=t43.pivot(index='trade_date',columns='ts_code',values='amount_cny').reindex_like(prices)
    policy=FrozenFamilyMix(pd.read_parquet(folder/'family-mix-signal-market.parquet'),config['symbols'],config['config'])
    sel={}
    for c in ('continuous','cash_start_2026'):
        span=days if c=='continuous' else days[days.year==2026]
        strategy=original.t43_reference(dict(sessions=span,decision_dates=span[:-1:20],prices=prices,
                                             amount=amount,observed=prices.gt(0)),role='t43')
        expected_grid={str(d.date()):{s:float(v) for s,v in strategy.targets['t43'].loc[d].items() if v>0}
                       for d in strategy.decisions}
        if expected_grid!=json.loads((folder/(c+'-t43.json')).read_bytes()):
            raise ValueError('archived T43 formula differs from the full extended target clock')
        receipt=json.loads((root/('phase2b-incumbent-verified-'+c+'.json')).read_bytes())
        account,=[a for a in receipt['accounts'] if a['role']=='family_mix' and a['scenario']=='normal']
        decisions=table(account,'decisions',archive)
        chosen=sorted(set(np.linspace(0,len(decisions)-1,9,dtype=int)))
        sel[c]=[]
        for pos in chosen:
            row=decisions.iloc[pos]
            day=str(row.formation_date)
            actual=policy.decision(day,json.loads(row.portfolio_json))
            expected=json.loads(row.result_json)
            for field in ('orders','target_portfolio','signals'):
                if actual[field]!=expected[field]:
                    raise ValueError(f'restored family_mix {field} differs at {day}')
            sel[c].append(day)
    years={}
    for year in range(2020,2026):
        name='cash_start_'+str(year)
        receipt=json.loads((root/('phase2b-incumbent-verified-'+name+'.json')).read_bytes())
        entries={}
        for a in receipt['accounts']:
            if a['role'] not in ('family_mix','t43'):
                continue
            b=table(a,'daily_account',archive)
            dates=pd.DatetimeIndex(b.trade_date)
            nav=b.reported_nav
            if b.cash_before.iloc[0]!=100000. or nav.iloc[0]!=100000. or dates.year.unique().tolist()!=[year]:
                raise ValueError('incorrect incumbent annual funding')
            entries[a['role']+'/'+a['scenario']]=dict(sessions=len(b),net_return=float(nav.iloc[-1]/100000.-1),
                session_annual=float((nav.iloc[-1]/100000.)**(252/len(b))-1),max_drawdown=float((nav/nav.cummax()-1).min()))
        if len(entries)!=6:
            raise ValueError('incomplete historical benchmark accounts')
        years[name]=dict(run_id=receipt['run_id'],artifact=receipt['artifact'],metrics=entries)
    (folder/'readback.json').write_text(json.dumps(dict(provider_sources=sources,decision_dates=sel,years=years),
                                                   indent=2,allow_nan=False),encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    check(cli.parse_args().root)
