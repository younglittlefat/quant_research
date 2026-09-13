"""Exercise every recovered early parameter set on deterministic synthetic bars."""
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from trend_early_account import replay_native
from trend_early_definitions import file_ref


def main():
    from strategies.catalog import load_strategy_class
    parser=argparse.ArgumentParser()
    parser.add_argument('--prepared',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    start=time.perf_counter()
    prepared=json.loads(Path(args.prepared).read_text(encoding='utf-8'))
    assert not prepared['failures'] and len(prepared['records'])==prepared['selected']
    specs={json.dumps([c['strategy'],c['parameters']],sort_keys=True):c
        for d in prepared['records'] for c in d['components']}
    dates=pd.bdate_range('2000-01-03',periods=450)
    t=np.arange(len(dates));price=10*np.exp(.0005*t+.10*np.sin(t/15)+.015*np.sin(t/2))
    opening=np.r_[price[0],price[:-1]]
    quotes=pd.DataFrame(dict(trade_date=dates,ts_code='SYNTHETIC.SZ',open=opening,close=price,
        high=np.maximum(opening,price)*1.001,low=np.minimum(opening,price)*.999,
        pre_close=opening,volume_shares=1000000.))
    signal=quotes.rename(columns={s:s.title() for s in ['open','high','low','close']}).set_index('trade_date')
    signal['Volume']=quotes.volume_shares.to_numpy()
    signal=signal[['Open','High','Low','Close','Volume']]
    results=[]
    for i,spec in enumerate(specs.values()):
        cls=load_strategy_class(spec['strategy'])
        tables,audit=replay_native(cls,spec['parameters'],signal,quotes,[],dates,
            initial_cash=spec['subaccount_initial_cash'],exclusive_orders=spec['native_exclusive_orders'])
        prefix,prefix_audit=replay_native(cls,spec['parameters'],signal.iloc[:300],quotes.iloc[:300],[],dates[:300],
            initial_cash=spec['subaccount_initial_cash'],exclusive_orders=spec['native_exclusive_orders'])
        pd.testing.assert_frame_equal(tables['daily_account'].iloc[:300].reset_index(drop=True),prefix['daily_account'])
        results.append(dict(strategy=spec['strategy'],parameters=spec['parameters'],
            synthetic_initial_cash=spec['subaccount_initial_cash'],audit=audit,prefix_audit=prefix_audit,
            prefix_equal=True))
        if (i+1)%10==0:print(f'Synthetic parameter fixtures {i+1}/{len(specs)}',flush=True)
    output=dict(schema='early_native_fixture_check.v1',prepared_ref=file_ref(args.prepared),
        tool_ref=file_ref(__file__),account_code_ref=file_ref(Path(__file__).with_name('trend_early_account.py')),
        status='passed',unique_parameter_sets=len(results),records=results,
        synthetic_data=True,real_candidate_returns_computed=0,seconds=time.perf_counter()-start)
    path=Path(args.out);assert not path.exists()
    path.write_text(json.dumps(output,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k not in ('records','prepared_ref','tool_ref','account_code_ref')},indent=2))


if __name__=='__main__':
    main()
