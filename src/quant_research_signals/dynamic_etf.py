"""Session-aligned ETF formation operators. Prices supplied here must share a unit basis."""
from math import fsum, isfinite
from itertools import groupby

import numpy as np
import pandas as pd

from quant_research_signals.model import Calculation


def eligibility(sessions, listing, delisting, volume, amount_thousands, log_returns):
    """One asset, one row per exchange session. Missing bars never count as zero."""
    if any(not s.index.equals(sessions) for s in (volume, amount_thousands, log_returns)):
        raise ValueError('input index differs from exchange calendar')
    if not sessions.is_unique or not sessions.is_monotonic_increasing:
        raise ValueError('unordered calendar')
    mature = np.zeros(len(sessions), dtype=bool)
    if listing:
        mature[sessions.searchsorted(listing)+62:] = True
    active = (sessions < delisting) if delisting else True
    liquidity = amount_thousands.rolling(20, min_periods=20).median()
    sigma = log_returns.rolling(60, min_periods=60).std(ddof=0)
    return mature & active & volume.gt(0) & liquidity.ge(10000) & sigma.ge(.003), liquidity


def cohort_sessions(sessions):
    """Nine independent grids cut from a shared exchange calendar, with warmup outside."""
    periods = {'early_2015_2019': ('2015-01-05','2019-12-31'),
               'continuous_2020': ('2020-01-02','2026-12-07')}
    periods.update({f'cash_start_{y}': (f'{y}-01-01', f'{y}-12-31') for y in range(2020,2027)})
    return {name: sessions[(sessions>=pd.Timestamp(start)) & (sessions<=min(pd.Timestamp(end),
            pd.Timestamp('2026-12-07')))] for name, (start,end) in periods.items()}


def formation_days(sessions, step):
    if step not in (1,3,5,20):
        raise ValueError('unsupported formation step')
    return sessions[:-1:step]


def ranked_seats(scores, returns, seats, retained=()):
    """Greedy correlation exclusion with simultaneous treatment of indistinguishable ties."""
    chosen = list(retained)
    if len(set(chosen)) != len(chosen) or not 0 <= len(chosen) <= seats or len(returns) != 20:
        raise ValueError('invalid retained seats or return window')
    ordered = sorted(((score, code) for code, score in scores.items() if isfinite(score)
                      and code not in chosen), key=lambda item: item[0], reverse=True)
    def compatible(a,b):
        x,y = returns[a].to_numpy(), returns[b].to_numpy()
        if not np.isfinite(x).all() or not np.isfinite(y).all() or np.ptp(x)==0 or np.ptp(y)==0:
            return False
        return np.corrcoef(x, y)[0,1] <= .90
    for _, group in groupby(ordered, key=lambda item:item[0]):
        if len(chosen) == seats:
            break
        eligible = [code for _,code in group if returns[code].notna().all()
                    and all(compatible(code, old) for old in chosen)]
        if len(eligible) > seats-len(chosen):
            continue
        # Within a tie a correlated pair has no price-score priority. Drop both.
        chosen.extend(c for c in eligible if all(compatible(c,b) for b in eligible if c!=b))
    return frozenset(chosen)


def channel_seats(prices, returns, scores, prior, seats):
    """Retain rule-state across dates. Missing marks cannot manufacture an exit."""
    if len(prices) != 11:
        raise ValueError('need current and preceding ten session marks')
    retained = []
    for code in prior:
        series = prices[code]
        if series.isna().any() or series.iloc[-1] >= series.iloc[:-1].min():
            retained.append(code)
    return ranked_seats(scores, returns, seats, retained)


def passive_weights(liquidity, *, top=20):
    """Full equal or liquidity-ranked equal, splitting the boundary weight across ties."""
    if top is not None and top < 1:
        raise ValueError('positive top required')
    scores = liquidity.dropna().sort_values(ascending=False)
    seats = len(scores) if top is None else min(top, len(scores))
    weights = {}
    remaining = seats
    for _, group in scores.groupby(scores, sort=False):
        if remaining == 0:
            break
        used = min(remaining, len(group))
        weights.update(dict.fromkeys(group.index, used/(len(group)*seats)))
        remaining -= used
    return weights


def passive_decisions(liquidity, sessions, step, *, top=20):
    return {day: passive_weights(liquidity.loc[day], top=top)
            for day in formation_days(sessions, step)}


def passive_signal(values, *, role, step):
    """SignalSpec entry for the two passive series, using the full eligibility panel."""
    limits = {'Passive-Top20-Liq':20, 'Passive-Full-Equal':None}
    dates = values['sessions']
    panel = values['eligible_liquidity']
    formed = passive_decisions(panel, dates, step, top=limits[role])
    decisions = formation_days(dates, step)
    matrix = pd.DataFrame.from_records([formed[d] for d in decisions], index=decisions)
    targets = matrix.reindex(columns=panel.columns).fillna(0.).reindex(dates).ffill().fillna(0.)
    receipt = pd.DataFrame({'formation_date':decisions,'eligible_count':panel.loc[decisions].count(axis=1),
                            'selected_count': [len(formed[d]) for d in decisions]}).reset_index(drop=True)
    return Calculation({role:targets}, decisions, {role:receipt},
                       {'formation_step':step}, {'ranking':'trailing_median_amount'},
                       {role:{'decision_mode':'declared_target_policy'}})


def affordable_lots(requested, ceilings, cash, lot=100, minimum=500):
    """Scale simultaneous buy requests against pre-open price ceilings including commission."""
    if not isfinite(cash) or cash < 0 or any(not isfinite(ceilings[c]) or ceilings[c]<=0
            or type(q) is not int or q<0 or q%lot for c,q in requested.items()):
        raise ValueError('invalid buy basket')
    def cost(q,price):
        value = q*price
        return value + max(5., value*.0003) if q else 0.
    def basket(scale):
        quantities = {c:int((q//lot)*scale)*lot for c,q in requested.items()}
        return {c:q for c,q in quantities.items() if q*ceilings[c]>=minimum and q>0}
    def fits(orders):
        return fsum(cost(q,ceilings[c]) for c,q in orders.items()) <= cash
    full = basket(1.)
    if fits(full):
        return full
    lo,hi = 0.,1.
    for _ in range(54):
        mid = (lo+hi)/2
        if fits(basket(mid)):
            lo = mid
        else:
            hi = mid
    return basket(lo)

