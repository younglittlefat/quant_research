"""Extend the incumbent signal market by the three sessions beyond its verified R88 receipt."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import read_pages
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signals.trend_spiral import SYMBOLS, t43_reference


def extend(root):
    dest=root/'phase2b-incumbents'
    dest.mkdir(exist_ok=True)
    store=CentralStore()
    source=json.loads((root/'phase2b-studies/continuous_2020-market.json').read_bytes())
    original=Path(store.archive_root)/'quant_research/research/research-af3f761c0f4346edb98aad5b39f22a04/round88'
    provider=json.loads((original/'provider.json').read_bytes())
    runtime_ref=provider['config']['runtime_ref']
    runtime=json.loads(store.resolve(runtime_ref['sha256']).read_bytes())
    quotes=pd.read_parquet(store.resolve(runtime['sources']['quotes']['sha256']))
    dates=pd.DatetimeIndex(source['sessions'])
    prior=pd.DatetimeIndex(runtime['dates'])
    if not prior.equals(dates[:len(prior)]) or prior[-1]!=pd.Timestamp('2026-12-02'):
        raise ValueError('incumbent prefix dates differ')
    tail=dates[len(prior):]
    symbols=set(runtime['base_symbols'])|set(SYMBOLS)
    rows=[]
    with ZipFile(store.resolve(source['packet']['sha256'])) as packet:
        versions=json.loads(packet.read('metadata.json'))['source_versions']
        for symbol in sorted(symbols):
            data=packet.read('raw/'+symbol+'.zip')
            if sha256(data).hexdigest()!=versions[symbol+'.zip']['sha256']:
                raise ValueError('incumbent tail member changed')
            bars,factors={},{}
            for page,values in read_pages(BytesIO(data)):
                if page['api']=='fund_daily':
                    bars.update({r['trade_date']:r for r in values})
                elif page['api']=='fund_adj':
                    factors.update({r['trade_date']:r['adj_factor'] for r in values})
            for day in tail:
                compact=day.strftime('%Y%m%d')
                bar=bars[compact]
                factor=factors[compact]
                row={**bar,'adj_factor':factor,'trade_date':day,'adjusted_close':bar['close']*factor,
                     'amount_cny':bar['amount']*1000}
                row.update({'observed_'+k:row[k] for k in ('pre_close','open','high','low','close','vol','amount','adj_factor')})
                rows.append(row)
    frame=pd.concat([quotes[quotes.ts_code.isin(symbols)],pd.DataFrame(rows)],ignore_index=True)
    native=frame[frame.ts_code.isin(runtime['base_symbols'])]
    native.to_parquet(dest/'family-mix-signal-market.parquet',index=False)
    (dest/'family-mix.json').write_bytes(canonical_bytes(dict(config=runtime['configuration'],symbols=runtime['base_symbols'],
                                                original_runtime=runtime_ref,tail_source=source['packet'])))
    target_source=frame[frame.ts_code.isin(SYMBOLS)]
    prices=target_source.pivot(index='trade_date',columns='ts_code',values='adjusted_close').reindex(columns=list(SYMBOLS))
    amount=target_source.pivot(index='trade_date',columns='ts_code',values='amount_cny').reindex_like(prices)
    for name,sessions in [('continuous',dates),('cash_start_2026',dates[dates.year==2026])]:
        former=json.loads((root/('phase2b-incumbent-verified-'+name+'.json')).read_bytes())
        row,=[r for r in former['accounts'] if r['role']=='t43' and r['scenario']=='normal']
        ref,=[t for t in row['tables'] if t['name']=='t43-targets.parquet']
        path=Path(ref['path'])
        if sha256(path.read_bytes()).hexdigest()!=ref['sha256']:
            raise ValueError('registered prior T43 table changed')
        old=pd.read_parquet(path).set_index('index')
        values=dict(prices=prices,amount=amount,observed=prices.gt(0),sessions=sessions,decision_dates=sessions[:-1:20])
        calc=t43_reference(values,role='t43')
        new=calc.targets['t43']
        comparable=old.index[:-1]
        pd.testing.assert_frame_equal(new.loc[comparable],old.loc[comparable],check_exact=True,check_names=False,check_freq=False)
        grid={str(d.date()):{s:float(v) for s,v in new.loc[d].items() if v>0} for d in calc.decisions}
        (dest/(name+'-t43.json')).write_bytes(canonical_bytes(grid))
        print(name,former['run_id'],len(comparable),len(grid),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    extend(cli.parse_args().root)
