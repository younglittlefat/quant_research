"""Evaluate the R89 return panel with the archived R63–R88 search on their common dates."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.core import lookahead_diagnostics as diag
from quant_research_backtest_service.daily import daily_release


def table(row, name, archive=None):
    ref, = [t for t in row['tables'] if t['name'] == name+'.parquet']
    path = Path(ref['path'])
    if not path.exists() and archive and path.anchor.lower().rstrip('\\') == r'\\fnos\backtesting_archive':
        path = archive.joinpath(*path.parts[1:])
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('service object differs '+name)
    return pd.read_parquet(BytesIO(raw))


def run(root):
    read = lambda path: json.loads(path.read_bytes())
    history_dir = root/'phase2b-c5'
    prior = pd.read_parquet(history_dir/'returns.parquet')
    evidence = read(history_dir/'sources.json')
    archive = Path(read(daily_release()/'installation.json')['archive_root']).parents[2]
    history = archive/'quant_research/tests/trend-ts88-09-debiased-20261207'
    parent = history/'history-c5.json'
    if sha256(parent.read_bytes()).hexdigest() != evidence['parent_sha256']:
        raise ValueError('historical search scope differs')
    historic = read(parent)
    receipts, legacy_assets = {}, set()
    for key in historic['representatives']:
        batch, role = key.split('/')
        if batch not in receipts:
            receipt = read(history/'verified'/(batch+'-continuous.json'))
            if receipt['artifact']['sha256'] != historic['verified_rounds'][batch[1:]]['archive_sha256']:
                raise ValueError('archived receipts differ '+batch)
            receipts[batch] = receipt
        row, = [a for a in receipts[batch]['accounts'] if a['role']==role and a['scenario']=='normal']
        names = {t['name'] for t in row['tables']}
        if role+'-targets.parquet' in names and role!='family_mix':
            legacy_assets.update(table(row, role+'-targets',archive).drop(columns='index').columns)
        else:
            legacy_assets.update(table(row,'targets',archive).ts_code.unique())
    receipt = read(root/'phase2b-service/continuous_2020/verified.json')
    grids = read(root/'formation-targets/continuous_2020.json')
    series, weights = {}, {}
    clock = prior.index[:-1:20]
    for row in receipt['accounts']:
        if row['scenario']!='normal':
            continue
        role = row['role']
        daily = table(row,'daily_equity')
        index = pd.DatetimeIndex(daily.trade_date)
        if not index[:len(prior)].equals(prior.index):
            raise ValueError('archived search calendar differs')
        series[role] = pd.Series(daily.daily_return.to_numpy(), index=index)
        grid = grids[role]
        last = {}
        observed = []
        for day in index:
            last = grid.get(str(day.date()),last)
            if day in clock:
                observed.append(last)
        weights[role] = pd.DataFrame(observed,index=clock).fillna(0.)
    clusters = diag.deduplicate_behaviors(weights)['clusters']
    assets = sorted(set.union(legacy_assets, *(set(f.columns) for f in weights.values())))
    bounds = {}
    for role, frame in weights.items():
        values = frame.reindex(columns=assets,fill_value=0.)
        outside = values.drop(columns=sorted(legacy_assets)).to_numpy().ravel()
        # Centered historical weights have identical entries on all outside coordinates.
        # Projection onto this larger subspace bounds their Pearson correlation.
        residual = np.square(outside-outside.mean()).sum()
        values = values.to_numpy()
        bounds[role] = float(np.sqrt(max(0., 1-residual/np.square(values-values.mean()).sum())))
    if max(bounds.values())>.98:
        raise ValueError('cross-round correlation needs a direct representative comparison')
    representatives = list(clusters)
    candidates = [f'TS89-{i:02}' for i in range(1,6)]
    if not set(candidates)<=set(representatives):
        raise ValueError('a registered candidate aliases a retained comparison')
    full = pd.DataFrame({k:series[k] for k in representatives})
    common = prior.join(full,how='left',validate='one_to_one')
    count = historic['effective_n']+len(clusters)
    if common.isna().any().any():
        raise ValueError('missing trial returns')
    dest = dict(prior_effective_n=historic['effective_n'],effective_n=count,prior_sha256=evidence['parent_sha256'],
                historical_representatives=historic['representatives'],historical_instruments=sorted(legacy_assets),
                correlation_upper_bounds=bounds,clusters=clusters,common_sessions=len(common),full_sessions=len(full),
                common_end=str(common.index[-1].date()),full_end=str(full.index[-1].date()),
                common=diag._c5_family(common,candidates,count,None,None,8,20,1000,1964053),
                full_current_observed=diag._c5_family(full,candidates,count,None,None,8,20,1000,1964053))
    (history_dir/'score.json').write_text(json.dumps(dest,indent=2,allow_nan=False),encoding='utf8')
    print(count,clusters,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    run(cli.parse_args().root)
