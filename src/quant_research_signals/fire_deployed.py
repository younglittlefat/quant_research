"""The deployed I9A3 decision subgraph, without historical experiment runners.

Inputs are already normalized, visible source tables; this module performs no
IO. The anchor starts in 2015 and carries monthly state across cohort boundaries.
Account cash, taxes, withdrawals and fills remain in the existing FIRE market.
"""
import math

import numpy as np
import pandas as pd

from quant_research_signals.model import require


BANK_CODES = ('601939.SH', '601288.SH', '601398.SH', '601077.SH', '601988.SH', '601229.SH')
LEGACY_CODES = tuple(code for code in BANK_CODES if code != '601077.SH')
ETF_CODES = {'bond_5y': '511010.SH', 'bond_10y': '511260.SH',
             'gold': '518880.SH', 'bond_coupon': '511270.SH'}
BASE_WEIGHTS = {'cash': .15, 'bond_5y': .175, 'bond_10y': .075, 'gold': .20,
                'bank': .40, 'bond_coupon': 0., 'satellite': 0.}


def cross_section_z(series):
    values = pd.to_numeric(series, errors='coerce')
    std = values.std(ddof=0)
    if not math.isfinite(float(std)) or std <= 1e-12:
        return pd.Series(0., index=series.index)
    return ((values-values.mean())/std).replace([np.inf, -np.inf], np.nan).fillna(0.)


def margin_pressure(series, calendar):
    """63-session financing growth against the preceding 252 observations."""
    values = pd.to_numeric(series.reindex(calendar).ffill().pct_change(63), errors='coerce').astype(float)
    shifted = values.shift(1)
    mean = shifted.rolling(252, min_periods=60).mean()
    std = shifted.rolling(252, min_periods=60).std(ddof=0)
    return ((values-mean)/std.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.)


def _max_drawdown(values):
    clean = pd.Series(values).dropna()
    if clean.empty:
        return 0.
    nav = (1.+clean).cumprod()
    return float((nav/nav.cummax()-1.).min())


def bank_risk_features(returns):
    """Only the three history features consumed by the deployed anchor."""
    aligned = returns.reindex(columns=BANK_CODES).fillna(0.)
    vol = aligned.rolling(126, min_periods=40).std()*math.sqrt(252.)
    return {
        'maxdd126': aligned.rolling(126, min_periods=40).apply(_max_drawdown, raw=False),
        'maxdd252': aligned.rolling(252, min_periods=80).apply(_max_drawdown, raw=False),
        'downside_capture': vol.div(vol.mean(axis=1).replace(0., np.nan), axis=0)}


def _column(frame, name):
    if name not in frame:
        return pd.Series(np.nan, index=BANK_CODES, dtype=float)
    return pd.to_numeric(frame[name], errors='coerce').reindex(BANK_CODES)


def anchor_score(current, finance, risk, listed_age):
    roe = _column(finance, 'roe').fillna(_column(finance, 'roe_yearly'))
    cash = _column(finance, 'ocfps').fillna(_column(finance, 'roa'))
    profit = _column(finance, 'netprofit_yoy')
    debt = _column(finance, 'debt_to_assets')
    capital = _column(finance, 'eqt_to_talcapital').fillna(-debt)
    quality = (.35*cross_section_z(roe)+.20*cross_section_z(cash)
               +.15*cross_section_z(profit)+.10*cross_section_z(capital)-.20*cross_section_z(debt))
    downside = (-.35*cross_section_z(risk['maxdd126'].abs())
                -.25*cross_section_z(risk['maxdd252'].abs())
                -.40*cross_section_z(risk['downside_capture']))
    score = (.20*cross_section_z(np.log(_column(current, 'total_mv')))
             +.25*-cross_section_z(_column(current, 'pb'))
             +.25*cross_section_z(_column(current, 'dv_ttm'))
             +.20*quality.fillna(0.)+.10*downside.fillna(0.))
    return score.where(listed_age.reindex(score.index).fillna(0.) >= 1260., -999.).reindex(BANK_CODES).fillna(-999.)


def capped_anchor(score):
    """Retain the deployed five-bank softmax/cap arithmetic, including order.

    Set traversal was part of the frozen implementation; replay must use its
    declared PYTHONHASHSEED. Changing summation order is a separate change.
    """
    score = score.reindex(LEGACY_CODES).fillna(0.)
    raw = pd.Series(np.exp(score.clip(-3., 3.)-score.max()), index=score.index, dtype=float)
    values = pd.to_numeric(raw, errors='coerce').replace([np.inf, -np.inf], np.nan).clip(lower=0.).fillna(0.)
    if values.sum() <= 0:
        values = pd.Series(1., index=LEGACY_CODES, dtype=float)
    values = values.reindex(LEGACY_CODES).fillna(0.)
    values = values/values.sum()
    capped = pd.Series(0., index=values.index, dtype=float)
    remaining, remaining_weight = set(values.index), 1.
    for _ in range(len(values)+2):
        if not remaining:
            break
        current = values.loc[list(remaining)]
        alloc = (pd.Series(remaining_weight/len(remaining), index=list(remaining))
                 if current.sum() <= 0 else current/current.sum()*remaining_weight)
        over = [code for code, value in alloc.items() if value > .35]
        if not over:
            capped.loc[alloc.index] = alloc
            break
        for code in over:
            capped.loc[code] = .35
            remaining_weight -= capped.loc[code]
            remaining.discard(code)
    if capped.sum() > 0:
        capped = capped/capped.sum()
    # The old function discarded zeros before its caller reindexed six banks.
    return pd.Series({str(code): float(w) for code, w in capped.items() if w > 0}, dtype=float).reindex(BANK_CODES).fillna(0.)


def cost_aware_anchor(score, previous):
    raw = capped_anchor(score)
    gain = float((raw-previous).clip(lower=0.).mul(score).sum())
    turnover = float((raw-previous).abs().sum())
    return (raw if gain > .12 and turnover > .08 else previous).copy()


def exdiv_reentry(anchor, events, date):
    visible = events.loc[(events.ann_date_dt <= date) & events.ts_code.isin(BANK_CODES)]
    blocked = set(visible.loc[(visible.ex_date_dt < date)
                             & (visible.ex_date_dt >= date-pd.Timedelta(days=5)), 'ts_code'].astype(str))
    weights = anchor.copy()
    for code in blocked:
        if code in weights.index and weights.get(code, 0.) > 0:
            weights[code] = 0.
    # iter08 normalizes B1 once while creating it and once while publishing it.
    for _ in range(2):
        total = float(weights.clip(lower=0.).sum())
        weights = (pd.Series(1./len(BANK_CODES), index=BANK_CODES, dtype=float)
                   if total <= 0 else weights.clip(lower=0.)/total)
    return weights


def asset_allocation(pressure):
    weights = dict(BASE_WEIGHTS)
    if pressure < -1.:
        weights['bank'] = max(.35, weights['bank']-.03)
        weights['cash'] = max(weights['cash'], .12)
        weights['bond_5y'] += .02
        weights['gold'] += .01
        # A5 normalizes at its branch and iter06 frame construction.
        for _ in range(2):
            total = sum(weights.values())
            weights = {name: value/total for name, value in weights.items()}
    else:
        total = sum(weights.values())  # iter02 build_weight_frame
        weights = {name: value/total for name, value in weights.items()}
    total = sum(weights.values())  # iter09 target_frame_from_monthly
    return {name: value/total for name, value in weights.items()}


def i9a3_targets(*, calendar, monthly_basics, finance, listed_dates, bank_returns,
                 dividend_events, market_margin, bank_margin):
    """Generate the complete fixed-origin daily stream, then cohort it externally.

    Source tables must preserve the frozen source's availability limitations.
    In particular this is not a certificate of original-publication vintages.
    """
    calendar = pd.DatetimeIndex(calendar)
    require(len(calendar) > 0 and calendar.is_unique and calendar.is_monotonic_increasing,
            'invalid I9A3 source calendar')
    require(set(BANK_CODES) <= set(bank_returns.columns), 'I9A3 bank return source incomplete')
    history = bank_risk_features(bank_returns.reindex(calendar).fillna(0.))
    market = margin_pressure(market_margin, calendar)
    bank = margin_pressure(bank_margin, calendar)
    months = pd.Series(calendar, index=calendar).groupby(calendar.to_period('M')).first()
    previous = pd.Series(1./len(BANK_CODES), index=BANK_CODES, dtype=float)
    monthly, decisions = {}, []
    for date in months:
        available = monthly_basics.loc[monthly_basics.date <= date]
        current = available.loc[available.groupby('ts_code').date.idxmax()].set_index('ts_code').reindex(BANK_CODES)
        visible_finance = finance.loc[finance.ann_date_dt <= date]
        fin = visible_finance.sort_values(['ts_code', 'ann_date_dt']).groupby('ts_code').tail(1).set_index('ts_code').reindex(BANK_CODES)
        ages = (date-listed_dates).dt.days.astype(float).reindex(BANK_CODES).fillna(9999.)
        risk = {name: frame.loc[:date].iloc[-1] for name, frame in history.items()}
        score = anchor_score(current, fin, risk, ages)
        previous = cost_aware_anchor(score, previous)
        pressure = float(market.loc[date])+float(bank.loc[date])
        weights = previous.copy() if pressure < -1. else exdiv_reentry(previous, dividend_events, date)
        weights = weights.replace([np.inf, -np.inf], np.nan).fillna(0.).clip(lower=0.)
        weights = weights/max(float(weights.sum()), 1e-12)
        allocation = asset_allocation(pressure)
        expanded = {code: allocation['bank']*float(w) for code, w in weights.items()
                    if allocation['bank']*float(w) > 1e-10}
        for asset, code in ETF_CODES.items():
            if allocation[asset] > 1e-10:
                expanded[code] = expanded.get(code, 0.)+allocation[asset]
        monthly[date] = {code: round(float(w), 10) for code, w in sorted(expanded.items())}
        decisions.append({'formation_date': date, 'margin_pressure': pressure,
                          'margin_veto': pressure < -1., 'target_gross': sum(expanded.values())})
    wide = pd.DataFrame.from_dict(monthly, orient='index').fillna(0.).reindex(calendar).ffill().fillna(0.)
    wide.index.name, wide.columns.name = 'formation_date', 'ts_code'
    targets = wide.stack().rename('target_weight').reset_index()
    return targets.loc[targets.target_weight > 1e-10].reset_index(drop=True), pd.DataFrame(decisions)
