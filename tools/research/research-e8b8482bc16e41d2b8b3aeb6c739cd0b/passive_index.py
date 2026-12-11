"""Calculate a frictionless indicative index for comparison with the funded full-pool ETF account."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def index(closes,opens,grid):
    # This indicative index deliberately permits fractional weights and has no cash account or commissions.
    prev=np.zeros(closes.shape[1])
    cash=1.
    shares=np.zeros_like(prev)
    values=[]
    fallback=0
    grid_columns={s:i for i,s in enumerate(closes.columns)}
    for i,(day,prices,opening) in enumerate(zip(closes.index,closes.to_numpy(),opens.to_numpy())):
        good=np.isfinite(prices)&(prices>0)
        valid=np.isfinite(opening)&(opening>0)
        mark=np.where(good,prices,prev)
        mark_open=np.where(valid,opening,prev)
        prior=str(closes.index[i-1].date()) if i else None
        if prior in grid:
            weights=grid[prior]
            nav=cash+shares@mark_open
            positions=np.array([grid_columns[s] for s in weights],dtype=int)
            eligible=valid[positions]
            fallback+=int((~eligible).sum())
            desired=np.array(list(weights.values()),dtype=float)[eligible]
            shares.fill(0.)
            shares[positions[eligible]]=nav*desired/opening[positions[eligible]]
            cash=nav*(1-desired.sum())
        values.append(float(cash+shares@mark))
        prev=mark
    nav=np.asarray(values)
    return dict(index_total_return=nav[-1]-1,calendar_cagr=nav[-1]**(365.25/(closes.index[-1]-closes.index[0]).days)-1,
                max_drawdown=float((nav/np.maximum.accumulate(nav)-1).min()),unpriced_target_occurrences=fallback)


def main(root):
    source=root/'phase2b-formation'
    price=pd.read_parquet(source/'price.parquet')
    opening=pd.read_parquet(source/'open.parquet')*(price/pd.read_parquet(source/'close.parquet'))
    result={}
    for folder in sorted((root/'phase2b-service').iterdir()):
        cohort=folder.name
        sessions=pd.DatetimeIndex(json.loads((root/'phase2b-studies'/(cohort+'-market.json')).read_bytes())['sessions'])
        grids=json.loads((root/'formation-targets'/(cohort+'.json')).read_bytes())
        result[cohort]={role:index(price.loc[sessions],opening.loc[sessions],grid)
                        for role,grid in grids.items() if role.startswith('Passive-Full-Equal')}
    (root/'phase2b-diagnostics/passive-index.json').write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    main(cli.parse_args().root)
