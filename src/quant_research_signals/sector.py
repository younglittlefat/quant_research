"""Monthly sector recipes over admitted source panels."""
from dataclasses import replace
import numpy as np
import pandas as pd


def source_score(values, key):
    from quant_research_signals.model import require
    close, returns, residual = values['close'], values['returns'], values['residual']
    amount = values['amount']
    if key == 'underwater_persistence':
        high = close.rolling(63, min_periods=40).max()
        return -close.lt(high).astype(float).where(close.notna() & high.notna()).rolling(126, min_periods=84).mean()
    if key == 'signed_amount_pressure':
        return (np.sign(returns)*amount).rolling(63, min_periods=42).sum()/amount.where(returns.notna()).rolling(63, min_periods=42).sum()
    if key == 'residual_predictable_pressure':
        return residual.rolling(63, min_periods=42).corr(residual.shift(1))*residual.rolling(21, min_periods=15).sum()
    if key in ('downside_impact_asymmetry', 'relative_downside_impact'):
        impact = returns.abs()/amount.where(amount.gt(0))
        down = impact.where(returns.lt(0)).rolling(126, min_periods=30).mean()
        up = impact.where(returns.gt(0)).rolling(126, min_periods=30).mean()
        return -(down-up) if key == 'downside_impact_asymmetry' else -(down-up)/(down+up).where((down+up).gt(0))
    if key == 'residual_downside_semideviation':
        return -np.sqrt(residual.clip(upper=0).pow(2).rolling(63, min_periods=40).mean())
    require(key == 'positive_session_breadth', 'unknown sector price score')
    return returns.gt(0).astype(float).where(returns.notna()).rolling(126, min_periods=84).mean()


def annual_profitability(values):
    financial, formed, calendar = values['financial'].copy(), values['features'], values['close'].index
    for name in ('ann_date', 'end_date'):
        financial[name] = pd.to_datetime(financial[name], format='%Y%m%d', errors='coerce')
    financial = financial[financial.end_date.dt.month.eq(12) & financial.end_date.dt.day.eq(31) & financial.ann_date.notna()].copy()
    financial['available_at'] = financial.ann_date.map(
        lambda d: calendar[calendar.searchsorted(d, side='right')] if calendar.searchsorted(d, side='right') < len(calendar) else pd.NaT)
    groups, result = {code: g for code, g in financial.groupby('ts_code')}, []
    for day, code in zip(formed.formation_date, formed.ts_code):
        group = groups.get(code)
        visible = group[group.available_at.le(day)].sort_values(['end_date', 'ann_date']).drop_duplicates('end_date', keep='last') if group is not None else pd.DataFrame()
        result.append(np.nan if visible.empty or (day-visible.iloc[-1].end_date).days > 550 else pd.to_numeric(visible.iloc[-1].roe, errors='coerce'))
    return result


def turnover_stability(values):
    """Monthly turnover persistence, with the original formation-wise clipping."""
    from quant_research_signals.operators import panel_at_rows
    from quant_research_signals.sector import ranked_monthly_result

    turnover = values['turnover']
    score = (turnover.rolling(63, min_periods=40).mean() /
             (turnover.rolling(63, min_periods=40).std() + 1e-12)).shift(1)
    formed = values['features']
    score = pd.Series(panel_at_rows(score, formed), index=formed.index)
    score = score.groupby(formed.formation_date).transform(
        lambda values: values.clip(values.quantile(.01), values.quantile(.99)))
    # The frozen FSTA05 target function returned no implementation declaration.
    # Do not infer one from later versions of FSTAResearch.
    return ranked_monthly_result(values, key='turnover_stability', score=score)


def close_location_demand(values):
    from quant_research_signals.operators import panel_at_rows
    high, low, close = values['high'], values['low'], values['close']
    spread = high-low
    score = ((2*close-high-low)/spread.where(spread > 0)).rolling(63, min_periods=40).mean().shift(1)
    return ranked_monthly_result(values, key='close_location_demand', score=panel_at_rows(score, values['features']))


def market_cap_resilience(values):
    from quant_research_signals.operators import panel_at_rows
    score = np.log(values['total_mv'].where(lambda frame: frame > 0)).shift(1)
    return ranked_monthly_result(values, key='market_cap_resilience', score=panel_at_rows(score, values['features']))


def monthly_ranking(values, *, key, direct_parent=False, parent=None, implementation=None):
    from quant_research_signals.sector import source_score, annual_profitability, ranked_monthly_result
    from quant_research_signals.operators import panel_at_rows
    score = (annual_profitability(values) if key == 'annual_profitability_level' else
             panel_at_rows(source_score(values, key).replace([np.inf, -np.inf], np.nan).shift(1), values['features']))
    return ranked_monthly_result(values, key=key, score=score, direct_parent=direct_parent,
                                 parent=parent, implementation=implementation)


def ranked_monthly_result(values, *, key, score, direct_parent=False, parent=None, implementation=None,
                          parent_score=None):
    from quant_research_signals import native
    from quant_research_signals.sector import source_score
    from quant_research_signals.operators import panel_at_rows
    features = values['features'].copy()
    features[key] = score
    if parent_score is not None:
        from quant_research_signals.model import require
        require(direct_parent and parent is not None, 'parent score needs an explicit direct-parent role')
        features[parent] = parent_score
    elif parent == 'downside_impact_asymmetry':
        features[parent] = panel_at_rows(source_score(values, parent).replace([np.inf, -np.inf], np.nan).shift(1), features)
    result = native.sector_rank({**values, 'features': features, 'implementation': implementation or {}}, key=key)
    targets, receipts, traces = dict(result.targets), dict(result.receipts), dict(result.explanation['trace'])
    if direct_parent:
        comparator = native.sector_rank({**values, 'features': features}, key=parent or key)
        role = 'candidate' if parent else 'control'
        targets['direct_parent'], receipts['direct_parent'] = comparator.targets[role], comparator.receipts[role]
        traces['direct_parent'] = comparator.explanation['trace'][role]
    return replace(result, targets=targets, receipts=receipts, explanation={**result.explanation, 'trace': traces},
                   details={role: {'trace': trace.copy()} for role, trace in traces.items()})


def conditional_downside_severity(values):
    """Conditional loss size, separating negative frequency from semideviation."""
    residual = values['residual']
    score = -np.sqrt(residual.pow(2).where(residual.lt(0)).rolling(63, min_periods=20).mean())
    return _price_comparison(values, 'conditional_downside_severity', score,
                             parent='residual_downside_semideviation')


def stress_turnover_retention(values):
    """Relative participation on bad peer days, without price-impact magnitude."""
    amount, peers = values['amount'], values['peers']
    normal = amount.rolling(20, min_periods=10).mean().shift(1)
    relative = amount/normal.where(normal.gt(0))
    down = relative.where(peers.lt(0)).rolling(126, min_periods=30).mean()
    up = relative.where(peers.ge(0)).rolling(126, min_periods=30).mean()
    return _price_comparison(values, 'stress_turnover_retention', down/up.where(up.gt(0)),
                             parent='relative_downside_impact')


def turnover_event_concentration(values):
    """Avoid participation concentrated in a single observed daily event."""
    amount = values['amount'].where(values['amount'].ge(0))
    total = amount.rolling(63, min_periods=40).sum()
    score = -amount.rolling(63, min_periods=40).max()/total.where(total.gt(0))
    return _price_comparison(values, 'turnover_event_concentration', score)


def overnight_variance_share(values):
    """Prefer less overnight risk within total separate-session variances."""
    close, opening = values['close'], values['opening']
    overnight = opening/close.shift(1)-1
    intraday = close/opening-1
    a = overnight.rolling(63, min_periods=40).var()
    b = intraday.rolling(63, min_periods=40).var()
    return _price_comparison(values, 'overnight_variance_share', -a/(a+b).where((a+b).gt(0)))


def signed_path_efficiency(values):
    """Net direction relative to travelled distance, instead of up-day count."""
    returns = values['returns']
    distance = returns.abs().rolling(126, min_periods=84).sum()
    score = returns.rolling(126, min_periods=84).sum()/distance.where(distance.gt(0))
    return _price_comparison(values, 'signed_path_efficiency', score, parent='positive_session_breadth')


def _price_comparison(values, key, score, *, parent=None):
    from quant_research_signals.operators import panel_at_rows
    def formed(panel):
        return panel_at_rows(panel.replace([np.inf, -np.inf], np.nan).shift(1), values['features'])
    return ranked_monthly_result(values, key=key, score=formed(score), direct_parent=parent is not None,
        parent=parent, parent_score=formed(source_score(values, parent)) if parent else None)
