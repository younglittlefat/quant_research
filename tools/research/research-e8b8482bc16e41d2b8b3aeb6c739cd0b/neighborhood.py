"""Form two predeclared parameter neighbors per R89 mechanism without modifying the parent."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import FunctionType

import pandas as pd

from quant_research_signals import dynamic_etf_trend as signals
from quant_research_signals.dynamic_etf import cohort_sessions
from quant_research_signal_runtime.dynamic_etf_trend import form_targets
from quant_research_backtest_service.protocol import canonical_bytes


# Change exactly one parameter of the named score. The liquidity filter,
# comparison clock, number of seats, fees and decision code retain their original values.
CASES = [
    ('compression_breakout','prior.tail(5)','prior.tail(4)','prior.tail(6)'),
    ('intraday_pressure','closes.tail(20) / opens.tail(20)','closes.tail(18) / opens.tail(18)','closes.tail(22) / opens.tail(22)'),
    ('volume_confirmation','.clip(upper=3)','.clip(upper=2.7)','.clip(upper=3.3)'),
    ('acceleration','price.iloc[-21]) / 20','price.iloc[-19]) / 18','price.iloc[-23]) / 22'),
    ('pullback_restart','returns.iloc[-11:-1]','returns.iloc[-9:-1]','returns.iloc[-13:-1]'),
]


def form(root):
    dest = root/'phase2b-neighborhood'
    dest.mkdir(exist_ok=True)
    src = Path(signals.__file__).read_bytes()
    if sha256(src).hexdigest() != 'c9ed3160867bae5fcb844fc18fc7946dcf5c985e463e58d1299b1f8a8ac899b7':
        raise ValueError('frozen signal implementation differs')
    policy = src.decode()
    declaration = dict(parent_sha256=sha256(src).hexdigest(),cohort='continuous_2020',
                       assessment='all five candidates; both lower and upper neighbors',cases=CASES)
    declaration_path = dest/'declaration.json'
    if declaration_path.exists() and declaration_path.read_bytes()!=canonical_bytes(declaration):
        raise ValueError('neighborhood declaration differs')
    declaration_path.write_bytes(canonical_bytes(declaration))
    market = root/'phase2b-formation'
    frames=[pd.read_parquet(market/(name+'.parquet')) for name in ('price','open','close','amount','eligible')]
    dates=cohort_sessions(frames[0].index)['continuous_2020']
    baseline=json.loads((market/'formation-targets/continuous_2020.json').read_bytes())
    outputs={}
    for i,(name,old,lower,upper) in enumerate(CASES,1):
        role=f'TS89-{i:02}'
        start=policy.index('def '+name+'(')
        end=policy.index('\ndef ',start+1)
        fragment=policy[start:end]
        if fragment.count(old)!=1:
            raise ValueError('unexpected parent expression '+name)
        for label,value in [('original',old),('lower',lower),('upper',upper)]:
            local=dict(vars(signals))
            exec(compile(fragment.replace(old,value),signals.__file__,'exec'),local)
            select=FunctionType(signals.select_seats.__code__,local)
            select.__kwdefaults__=signals.select_seats.__kwdefaults__
            fn=FunctionType(form_targets.__code__,dict(form_targets.__globals__,select_seats=select))
            fn.__kwdefaults__=form_targets.__kwdefaults__
            grid={str(d.date()):weights for d,weights in fn(name,dates,*frames).items()}
            if label=='original':
                if grid!=baseline[role]:
                    raise ValueError('unperturbed parent does not match frozen grid')
            else:
                outputs[role+'-'+label]=grid
            print(role,label,len(grid),flush=True)
    (dest/'continuous_2020.json').write_bytes(canonical_bytes(outputs))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    form(cli.parse_args().root)
