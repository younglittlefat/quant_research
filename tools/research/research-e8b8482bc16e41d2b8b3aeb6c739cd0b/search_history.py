"""Recover the archived R63–R88 behavior representatives for the R89 search denominator."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from quant_research_backtest_service.daily import daily_release


def recover(dest):
    config=json.loads((daily_release()/'installation.json').read_bytes())
    root=Path(config['archive_root']).parents[2]
    history=root/'quant_research/tests/trend-ts88-09-debiased-20261207'
    report=history/'history-c5.json'
    score=json.loads(report.read_bytes())
    refs={}
    series={}
    receipts={}
    for rep in score['representatives']:
        if rep in score['constant_columns_counted_only']:
            continue
        batch,role=rep.split('/')
        if batch not in receipts:
            receipt=json.loads((history/'verified'/(batch+'-continuous.json')).read_bytes())
            pin=score['verified_rounds'][batch[1:]]
            if receipt['run_id']!=pin['run_id'] or receipt['artifact']['sha256']!=pin['archive_sha256']:
                raise ValueError('historical run differs '+batch)
            receipts[batch]=receipt
        row,=[a for a in receipts[batch]['accounts'] if a['role']==role and a['scenario']=='normal']
        ref,=[t for t in row['tables'] if t['name']=='daily_equity.parquet']
        path=Path(ref['path'])
        if not path.is_file():
            original=path.parts
            if original[0].lower()!=r'\\fnos\backtesting_archive'+'\\':
                raise FileNotFoundError(path)
            path=root.joinpath(*original[1:])
        if sha256(path.read_bytes()).hexdigest()!=ref['sha256']:
            raise ValueError('historical account table changed '+rep)
        frame=pd.read_parquet(path)
        series[rep]=pd.Series(frame.daily_return.to_numpy(),index=pd.DatetimeIndex(frame.trade_date))
        refs[rep]=dict(run_id=receipts[batch]['run_id'],account_id=row['computation_id'],equity_sha256=ref['sha256'])
    panel=pd.DataFrame(series)
    if panel.isna().any().any():
        raise ValueError('historical R63–R88 common calendars differ')
    dest.mkdir(exist_ok=True)
    panel.to_parquet(dest/'returns.parquet')
    (dest/'sources.json').write_text(json.dumps(dict(parent_sha256=sha256(report.read_bytes()).hexdigest(),
        effective_n=score['effective_n'],columns=refs,constant_counted=score['constant_columns_counted_only'])),encoding='utf8')
    print(panel.shape,score['effective_n'],panel.index[[0,-1]].tolist(),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('destination',type=Path)
    recover(cli.parse_args().destination)
