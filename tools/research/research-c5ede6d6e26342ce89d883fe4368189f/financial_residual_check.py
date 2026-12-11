"""Pretarget FIRE68 02/04 residual-score finite check on final policy."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

import policy

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'


def main():
    adapter = FIRERound6(Context(policy.f64.SNAPSHOTS, initial_cash=1e6))
    events = policy.actions(adapter.market)
    frame = policy.source_frame(adapter, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    assert len(days) == 17
    rows = []
    for day in days:
        row = {'formation': str(day.date())}
        for key, fn in ((policy.KEYS[1], policy._pool_02),
                        (policy.KEYS[3], policy._pool_04)):
            p, _ = fn(frame, day, events)
            cols = [role+'_score' for role in ('candidate','control','parent','extra')]
            assert np.isfinite(p[cols].to_numpy()).all()
            row[key] = {'stocks': len(p), 'industry_capacity_two': policy._capacity(p),
                        'finite_score_cells': int(p[cols].size),
                        'raw_distinct_from_residual': int(sum(
                            not np.allclose(p[role+'_raw'].to_numpy(),p[role+'_score'].to_numpy())
                            for role in ('candidate','control','parent','extra')))}
        rows.append(row)
        print(row,flush=True)
    policy_file = Path(policy.__file__)
    result = {'schema':'fire68_financial_residual_source_check_v1',
              'policy_sha256':hashlib.sha256(policy_file.read_bytes()).hexdigest(),
              'formations':len(rows), 'rows':rows,
              'choose_called':False, 'targets_generated':False, 'returns_observed':False}
    target = ROOT/'artifacts/research-sessions'/RUN/'financial-residual-check-v1.json'
    assert not target.exists()
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(target,flush=True)


if __name__ == '__main__':
    main()
