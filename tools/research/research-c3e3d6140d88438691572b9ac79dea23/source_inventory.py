"""FIRE66 shared source-only inventory. Does not form targets or inspect returns."""
from pathlib import Path
import hashlib
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-c3e3d6140d88438691572b9ac79dea23'
OUT = ROOT / 'artifacts/research-sessions' / RUN
PRIOR = ROOT / 'tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py'
spec = importlib.util.spec_from_file_location('fire65_source_only', PRIOR)
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def main():
    adapter = FIRERound6(Context(source.f64.SNAPSHOTS, initial_cash=1e6))
    events = source.actions(adapter.market)
    frame = source.source_frame(adapter, events)
    adjusted, sample_days = source.adjusted_prices(adapter)
    formations = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    formations = formations[(formations >= '2022-01-04') & (formations <= '2025-12-31')][::12]
    assert len(formations) == 17, len(formations)
    rows = []
    for day in formations:
        p = source.f64._common_pool(frame, day)
        undated = events[events.share_ratio.ne(0) & events.ex_date.isna() &
                         (events.record_date.lt(day) | events.pay_date.lt(day) |
                          events.share_available_date.le(day))]
        today = events[events.share_ratio.ne(0) & events.ex_date.eq(day)]
        p = p[~p.ts_code.isin(set(undated.ts_code) | set(today.ts_code))]
        p = p[p.close_price.gt(0) & p.close_price.mul(100).le(49000.)].copy()
        paid = source._annual_cash(p, day, events)
        split_grid = source._price_grid(paid, day, adjusted, sample_days, events, split_only=True)
        total_grid = source._price_grid(paid, day, adjusted, sample_days, events, split_only=False)
        recent_events = events[events.cash_per_share.gt(0) & events.pay_date.lt(day) &
                               events.pay_date.ge(day-pd.Timedelta(days=365)) &
                               events.ts_code.isin(p.ts_code)]
        due_fields = [c for c in p if any(z in c for z in ('cashflow_', 'balance_', 'income_'))]
        rows.append({
            'formation': str(day.date()),
            'common_paid_legal_pool': int(len(p)),
            'industry_capacity': int(p.groupby('industry').size().clip(upper=2).sum()),
            'three_positive_calendar_years': int(len(paid)),
            'three_year_industry_capacity': int(paid.groupby('industry').size().clip(upper=2).sum()),
            'split_only_25_grid': int(len(split_grid)) if split_grid is not None else None,
            'adjusted_25_grid': int(len(total_grid)) if total_grid is not None else None,
            'recent_positive_action_events': int(len(recent_events)),
            'recent_action_issuers': int(recent_events.ts_code.nunique()),
            'current_report_visible': bool(p.available_at.le(day).all()),
            'report_age_days_min': int((day-p.end_date).dt.days.min()),
            'report_age_days_max': int((day-p.end_date).dt.days.max()),
            'initial_board_lot_max_cny': float(p.close_price.mul(100).max()),
            'positive_paid_yield_count': int(p.paid_yield_1y.gt(0).sum()),
            'action_quarter_positive_issuers': {str(q): int(paid['q'+str(q)].gt(0).sum()) for q in range(1,5)},
            'complete_cashflow_field_count': int(len(due_fields)),
        })
        print(day.date(), rows[-1]['common_paid_legal_pool'],
              rows[-1]['three_positive_calendar_years'],
              rows[-1]['split_only_25_grid'], flush=True)
    result = {
        'schema': 'fire66_source_inventory_v1', 'run_id': RUN,
        'prior_source_policy_sha256': hashlib.sha256(PRIOR.read_bytes()).hexdigest(),
        'frame_sha256': source.f64.FRAME_SHA,
        'action_event_count': int(len(events)),
        'frame_rows': int(len(frame)), 'frame_columns': list(frame.columns),
        'formations': rows, 'returns_observed': False, 'targets_generated': False,
        'timing': 'Formation close known 23:59 Asia/Shanghai, next session 09:30 orders; statement available_at by formation, paid cash pay_date strictly earlier; current vendor vintage cannot certify first-publication PIT.',
        'scope': 'Source availability and legal pool only; no ranking, selection, targets, account execution or power. Shared source functions do compute unranked features and no returns.'
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'source-inventory-v1.json'
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(path, flush=True)


if __name__ == '__main__':
    main()
