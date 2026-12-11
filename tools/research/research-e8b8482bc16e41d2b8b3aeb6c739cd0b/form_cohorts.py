"""Form frozen dynamic targets without replaying capital. Each cohort starts with empty seats."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

import pandas as pd

from quant_research_signals.dynamic_etf import cohort_sessions, passive_decisions
from quant_research_signal_runtime.dynamic_etf_trend import form_targets


def serialize(targets):
    return {str(day.date()):weights for day,weights in targets.items()}


def form(root):
    frames=[pd.read_parquet(root/(name+'.parquet')) for name in ('price','open','close','amount','eligible')]
    liq=pd.read_parquet(root/'liquidity.parquet')
    names={c:f'blind_{i}' for i,c in enumerate(reversed(frames[0].columns))}
    shift=pd.Timedelta(days=863)
    blind=[f.iloc[:,::-1].rename(columns=names).set_axis(f.index+shift) for f in frames]
    dest=root/'formation-targets'
    dest.mkdir(exist_ok=True)
    summary=[]
    for cohort,dates in cohort_sessions(frames[0].index).items():
        start=monotonic()
        files={}
        for i,mechanism in enumerate(('compression_breakout','intraday_pressure','volume_confirmation',
                                      'acceleration','pullback_restart'),1):
            for control in (False,True):
                role=f'TS89-{i:02}'+('-control' if control else '')
                result=form_targets(mechanism,dates,*frames,control=control)
                other=form_targets(mechanism,dates+shift,*blind,control=control)
                if other!={d+shift:{names[c]:w for c,w in row.items()} for d,row in result.items()}:
                    raise ValueError(f'blind comparison differs: {cohort}/{role}')
                files[role]=result
        for step in (1,5):
            for role,top in [('Passive-Top20-Liq',20),('Passive-Full-Equal',None)]:
                files[f'{role}-{step}']=passive_decisions(liq,dates,step,top=top)
        path=dest/(cohort+'.json')
        raw=json.dumps({role:serialize(targets) for role,targets in files.items()},
                       sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        if path.exists() and path.read_bytes()!=raw:
            raise ValueError('existing cohort target bytes differ')
        path.write_bytes(raw)
        summary.append(dict(cohort=cohort,sha256=sha256(raw).hexdigest(),bytes=len(raw),
                            sessions=len(dates),roles=len(files),seconds=monotonic()-start))
        print(summary[-1],flush=True)
    (root/'formation-target-inventory.json').write_text(json.dumps(summary),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    form(parser.parse_args().root)
