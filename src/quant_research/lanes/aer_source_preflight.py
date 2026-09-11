"""Read-only AER coverage receipts and source-backed session projections."""
from datetime import time
import numpy as np
import pandas as pd

from ..adapters.storage import read_json
from ..continuity.contracts import require, verify_ref
from ..core.experiment import canonical_hash


def quote_preflight(quotes, *, sources, clock='first_tradable_print', permissions=None, session=None):
    missing = []
    for field in ['open', 'close', 'pre_close', 'volume']:
        frame = quotes[field]
        invalid = ~np.isfinite(frame) | (frame < 0 if field == 'volume' else frame <= 0)
        for code in frame.columns:
            dates = frame.index[invalid[code]]
            if len(dates): missing.append({'code': code, 'field': field,
                'dates': [str(d.date()) for d in dates], 'count': len(dates)})
    permissions = permissions or []
    from ..markets.etf_session import session_quotes
    projected, eligible = session_quotes(quotes, session)
    unresolved = 0
    for field, frame in projected.items():
        invalid = ~np.isfinite(frame) | (frame < 0 if field == 'volume' else frame <= 0)
        if field == 'volume' and eligible is not None: invalid &= eligible
        unresolved += int(invalid.to_numpy().sum())
    permission_ready = bool(permissions) and all(r.get('status') == 'verified' and
        type(r.get('points')) is int and 0 <= r['points'] <= 8000 and r.get('evidence_ref') for r in permissions)
    return {'schema': 1, 'sources_sha256': canonical_hash(sources), 'clock': clock,
        'quote_complete': not missing, 'missing': missing, 'execution_inputs_ready': unresolved == 0,
        'unresolved_input_cells': unresolved,
        'backtest_readiness': 'currently_replayable' if unresolved == 0 else
            ('backfillable_after_verified_requests' if permission_ready else 'source_blocked'),
        'history_vintage': 'historical_first_publication_unproven',
        'opening_capacity': 'unproven', 'permission_receipts': permissions}


def load_session(quotes, ref, workspace):
    policy = read_json(verify_ref(ref, workspace))
    require(policy.get('clock') in ['first_tradable_print', 'scheduled_0930'], 'source execution clock missing')
    eligible = pd.DataFrame(False, index=quotes['open'].index, columns=quotes['open'].columns)
    opening = quotes['pre_close'].copy()  # prior observable mark, never a later reopening print
    closing = quotes['close'].copy()
    seen = set()
    for row in sorted(policy['rows'], key=lambda r: (r['date'], r['code'])):
        day, code = pd.Timestamp(row['date']), row['code']
        require((day, code) not in seen, 'duplicate session source row')
        seen.add((day, code))
        require(row.get('evidence_refs'), 'session row lacks original source evidence')
        for evidence in row['evidence_refs']: verify_ref(evidence, workspace)
        require(row['state'] in ['available', 'full_session', 'opening_hour', 'unknown'], 'unknown source session state')
        if day not in eligible.index or code not in eligible.columns: continue
        available = row['state'] == 'available'
        if available:
            stamp = pd.Timestamp(row['price_time'])
            require(stamp.tzinfo is not None, 'execution print needs an explicit timezone')
            local = stamp.tz_convert('Asia/Shanghai')
            require(local.date() == day.date(), 'execution print has the wrong session date')
            if policy['clock'] == 'scheduled_0930':
                available = local.time() == time(9, 30)
            require(np.isfinite(quotes['open'].at[day, code]) and quotes['open'].at[day, code] > 0,
                    'available session has no raw print')
        eligible.at[day, code] = available
        if available: opening.at[day, code] = quotes['open'].at[day, code]
        if row['state'] == 'full_session':
            require(pd.isna(closing.at[day, code]), 'full suspension conflicts with observed close')
            position = closing.index.get_loc(day)
            require(position > 0, 'suspension valuation needs a prior session')
            prior = closing.iloc[position-1][code]
            require(np.isfinite(prior) and prior > 0, 'suspension valuation lacks prior observed mark')
            opening.at[day, code] = prior
            closing.at[day, code] = opening.at[day, code]
    return {'clock': policy['clock'], 'eligible': eligible,
            'valuation_open': opening, 'valuation_close': closing}
