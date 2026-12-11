"""Freeze a stateful service rerun replacing each largest normal excess event with its control."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.core.lookahead_diagnostics import c1_trigger_census
from quant_research_backtest_service.protocol import canonical_bytes


def states(grid, sessions):
    last={}
    result={}
    for day in sessions:
        last=grid.get(day,last)
        result[day]=last
    return result


def freeze(root):
    source=root/'phase2b-service/continuous_2020/verified.json'
    receipt=json.loads(source.read_bytes())
    targets=json.loads((root/'formation-targets/continuous_2020.json').read_bytes())
    rows={r['role']:r for r in receipt['accounts'] if r['scenario']=='normal'}
    def returns(role):
        ref,=[t for t in rows[role]['tables'] if t['name']=='daily_equity.parquet']
        frame=pd.read_parquet(ref['path'])
        return pd.Series(frame.daily_return.to_numpy(),index=pd.DatetimeIndex(frame.trade_date))
    outputs,events={},{}
    for role in [f'TS89-{i:02}' for i in range(1,6)]:
        peer=role+'-control'
        a,b=returns(role),returns(peer)
        sessions=a.index.strftime('%Y-%m-%d').tolist()
        ca,cb=states(targets[role],sessions[:-1]),states(targets[peer],sessions[:-1])
        def effective(weights):
            frame=pd.DataFrame(list(weights.values()),index=a.index[1:]).fillna(0)
            return frame.reindex(a.index,fill_value=0)
        wa,wb=effective(ca).align(effective(cb),axis=1,fill_value=0)
        delta=wa-wb
        census=c1_trigger_census(a,b,candidate_weights=wa,baseline_weights=wb)
        event=max(census['events'],key=lambda e:e['drop'])
        start=a.index.get_loc(pd.Timestamp(event['start']))
        changes=np.flatnonzero(delta.ne(delta.shift()).any(axis=1))
        stop=next((int(i) for i in changes if i>start),len(sessions))
        first=sessions[start-1]
        resume=sessions[stop-1] if stop<len(sessions) else None
        rerun=dict(targets[role])
        for day in sessions[start-1:stop-1]:
            rerun.pop(day,None)
            if day==first or day in targets[peer]:
                rerun[day]=cb[day]
        if resume is not None:
            rerun[resume]=ca[resume]
        outputs[role+'-LOO']=rerun
        events[role]=dict(**event,control=peer,formation_start=first,original_policy_restored=resume,
                          trigger_count=census['trigger_count'])
    dest=root/'phase2b-exclusion'
    dest.mkdir(exist_ok=True)
    (dest/'declaration.json').write_bytes(canonical_bytes(dict(run_id=receipt['run_id'],artifact=receipt['artifact'],
        method='Largest drop in paired C1 census. Use direct control target during that event, then restore candidate.',
        events=events)))
    (dest/'continuous_2020.json').write_bytes(canonical_bytes(outputs))
    print(events,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    freeze(parser.parse_args().root)
