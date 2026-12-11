"""Supplement exact peer counts and fiscal source pairs, before targets or returns."""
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
RUN = 'research-0938b891320f4b1d9956864889b27917'
OUT = ROOT / 'artifacts/research-sessions' / RUN / 'source-audit-peer-v1.json'


def main():
    a = FIRERound6(Context(policy.f64.SNAPSHOTS, initial_cash=1e6))
    events = policy.actions(a.market)
    frame = policy.source_frame(a, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    assert len(days) == 17
    rows = []
    for day in days:
        p = policy._base_pool(frame, day, events)
        _, _, valid, _, _, daily = policy._history(a.market, p, day, 240,
                                                    policy._exclusions(events))
        members = np.isfinite(daily).sum(axis=1)
        min_peers = int(np.where(valid, members[:, None] - 1, np.inf).min())
        assert min_peers >= 20
        eligible = policy._inventory_pool(frame, day, events)
        fiscal = bool((eligible.prior_p_cash_fiscal_end.dt.year ==
                       eligible.end_date.dt.year - 1).all())
        rows.append({'formation': str(day.date()),
                     'minimum_other_valid_peers_on_scored_stock_days': min_peers,
                     'minimum_valid_pool_members_on_240_days': int(members.min()),
                     'inventory_receipts_prior_cash_fiscal_one_year_before': fiscal})
        print(rows[-1], flush=True)
    result = {'schema': 'fire67_source_audit_peer_v1', 'run_id': RUN,
              'policy_sha256': hashlib.sha256(Path(policy.__file__).read_bytes()).hexdigest(),
              'rows': rows, 'targets_generated': False, 'returns_observed': False}
    assert not OUT.exists()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('wrote', OUT, flush=True)


if __name__ == '__main__':
    main()
