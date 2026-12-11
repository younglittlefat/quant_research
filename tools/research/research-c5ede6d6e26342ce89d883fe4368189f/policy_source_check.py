"""Pretarget source/score check for FIRE68 draft; never calls choose or targets."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

import policy_draft_v2 as policy

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'


def main():
    adapter = FIRERound6(Context(policy.f64.SNAPSHOTS, initial_cash=1e6))
    events = policy.actions(adapter.market)
    frame = policy.source_frame(adapter, events)
    adjusted, sampled = policy.adjusted_prices(adapter)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    assert len(days) == 17
    out = []
    for day in days:
        row = {'formation': str(day.date()), 'keys': {}}
        for key in policy.KEYS:
            p, state = policy.pool(key, frame, day, adjusted, sampled,
                                   adapter.market, events)
            cols = (['joint_score'] if key in policy.KEYS[2::2] else
                    ['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw'])
            assert len(p) >= 40 and policy._capacity(p) >= 10
            assert p[cols].notna().all().all() and np.isfinite(p[cols].to_numpy()).all()
            row['keys'][key] = {'stocks': len(p), 'industry_capacity_two': policy._capacity(p),
                                'warmup': bool(state.get('warmup', False)),
                                'source_state': state}
        out.append(row)
        print(row['formation'], {k: v['stocks'] for k,v in row['keys'].items()}, flush=True)
    result = {'schema': 'fire68_policy_pretarget_source_check_v1', 'run_id': RUN,
              'formations': len(out), 'rows': out,
              'target_generation_called': False, 'returns_observed': False}
    target = ROOT/'artifacts/research-sessions'/RUN/'policy-source-check-v1.json'
    assert not target.exists()
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n',encoding='utf8')
    print(target, flush=True)


if __name__ == '__main__':
    main()
