"""AER243 additional frozen equity-bond hedge-tenor quality mechanism."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
MID = '510500.SH'
TEN = '511260.SH'
FIVE = '511010.SH'
BANK = '512800.SH'
BROKER = '512880.SH'
CONSUMER = '159928.SZ'
HEALTH = '512170.SH'
SOURCE_CODES = {
    'style_with_bond_core': (CN, MID, TEN),
    'financial_unpriced_attention': (BANK, BROKER),
    'equity_session_repricing': (CN, MID),
    'equity_shock_duration': (CN, FIVE, TEN),
    'sector_downside_budget': (CONSUMER, HEALTH),
    'equity_bond_hedge_tenor_low_equity': (CN, FIVE, TEN),
}
REQUIRED = {
    'style_with_bond_core': {
        'information': {TEN: 'holding', CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'new_trade', MID: 'new_trade'}},
    'financial_unpriced_attention': {
        'information': {BANK: 'new_trade', BROKER: 'new_trade'},
        'matched': {BANK: 'new_trade', BROKER: 'new_trade'}},
    'equity_session_repricing': {
        'information': {CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'holding'}},
    'equity_shock_duration': {
        'information': {FIVE: 'new_trade', TEN: 'new_trade'},
        'matched': {FIVE: 'new_trade', TEN: 'new_trade'}},
    'sector_downside_budget': {
        'information': {CONSUMER: 'new_trade', HEALTH: 'new_trade'},
        'matched': {CONSUMER: 'new_trade', HEALTH: 'new_trade'}},
    'equity_bond_hedge_tenor_low_equity': {
        'information': {CN: 'holding', FIVE: 'new_trade', TEN: 'new_trade'},
        'matched': {CN: 'holding', FIVE: 'holding'}},
}


def _risk_cap(base_row, raw, covariance):
    ceiling = max(0.0, float(base_row @ covariance @ base_row))
    variance = max(0.0, float(raw @ covariance @ raw))
    factor = min(1.0, np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.0
    target = raw * factor
    require(np.isfinite(target).all() and target.min() >= -1e-12, 'invalid target')
    require(target.sum() <= base_row.sum() + 1e-10, 'gross expanded')
    require(float(target @ covariance @ target) <= ceiling + 1e-12, 'Base covariance cap broken')
    return target, float(factor), ceiling


def quote_panels(quote):
    q = quote.copy()
    q['gap'] = np.log(q.raw_open / q.raw_pre_close)
    q['intraday'] = np.log(q.raw_close / q.raw_open)
    frames = {
        'amount': q.pivot(index='trade_date', columns='ts_code', values='raw_amount'),
        'gap': q.pivot(index='trade_date', columns='ts_code', values='gap'),
        'intraday': q.pivot(index='trade_date', columns='ts_code', values='intraday'),
    }
    for frame in frames.values():
        frame.index = pd.to_datetime(frame.index)
        frame.sort_index(inplace=True)
    return frames


def generate(base, returns, observed, kind, role='information', panels=None):
    """Return target and trace using only T-close prefixes; no candidate PnL."""
    require(kind in SOURCE_CODES and role in REQUIRED[kind], 'unregistered role')
    panels = panels or {}
    out = base * 0.0
    rows = []
    columns = list(base.columns)
    previous_style = CN
    style_signs = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        needed = set(SOURCE_CODES[kind]) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        if kind == 'financial_unpriced_attention':
            a = panels['amount'].loc[:date, [BANK, BROKER]].tail(63)
            ready = ready and len(a) == 63 and np.isfinite(a.to_numpy()).all() and (a.to_numpy() > 0).all()
        if kind == 'equity_session_repricing':
            gap = panels['gap'].loc[:date, [CN, MID]].tail(20)
            intraday = panels['intraday'].loc[:date, [CN, MID]].tail(20)
            ready = ready and len(gap) == len(intraday) == 20 and \
                np.isfinite(gap.to_numpy()).all() and np.isfinite(intraday.to_numpy()).all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(b.sum()), 'kind': kind, 'role': role}
        if not ready:
            out.loc[date] = b
            rows.append(row)
            continue
        raw = b.copy()
        if kind == 'style_with_bond_core':
            cn20 = float(np.prod(1.0 + risk[CN].tail(20).to_numpy(float)) - 1.0)
            mid20 = float(np.prod(1.0 + risk[MID].tail(20).to_numpy(float)) - 1.0)
            sign = 1 if cn20 > mid20 else -1 if mid20 > cn20 else 0
            style_signs.append(sign)
            if len(style_signs) >= 5 and all(x == 1 for x in style_signs[-5:]):
                previous_style = MID
            elif len(style_signs) >= 5 and all(x == -1 for x in style_signs[-5:]):
                previous_style = CN
            chosen = previous_style
            core = float(b[columns.index(TEN)]) if role == 'information' else 0.0
            raw[:] = 0.0
            raw[columns.index(TEN)] = core
            raw[columns.index(chosen)] = float(b.sum()) - core
            row.update(cn20=cn20, mid20=mid20, selected=chosen, bond_core=core)
        elif kind == 'financial_unpriced_attention':
            amount = panels['amount'].loc[:date, [BANK, BROKER]].tail(63)
            recent = float(amount[BROKER].tail(20).mean() / amount[BANK].tail(20).mean())
            prior = float(amount[BROKER].iloc[:43].mean() / amount[BANK].iloc[:43].mean())
            acceleration = recent / prior
            bank20 = float(np.prod(1.0 + risk[BANK].tail(20).to_numpy(float)) - 1.0)
            broker20 = float(np.prod(1.0 + risk[BROKER].tail(20).to_numpy(float)) - 1.0)
            if role == 'information':
                broker_share = 0.7 if acceleration > 1.0 and broker20 < bank20 else 0.3
            else:
                broker_share = 0.7 if acceleration > 1.0 else 0.3
            raw[:] = 0.0
            raw[columns.index(BROKER)] = float(b.sum()) * broker_share
            raw[columns.index(BANK)] = float(b.sum()) * (1.0 - broker_share)
            row.update(attention_acceleration=acceleration, bank20=bank20,
                       broker20=broker20, broker_share=broker_share,
                       selected='broker' if broker_share > 0.5 else 'bank')
        elif kind == 'equity_session_repricing':
            gap = panels['gap'].loc[:date, [CN, MID]].tail(20)
            intraday = panels['intraday'].loc[:date, [CN, MID]].tail(20)
            score = (intraday - gap).mean()
            chosen = (CN if score[CN] >= score[MID] else MID) if role == 'information' else CN
            raw[:] = 0.0
            raw[columns.index(chosen)] = float(b.sum())
            row.update(cn_gap_repricing=float(score[CN]), mid_gap_repricing=float(score[MID]),
                       selected=chosen)
        elif kind == 'equity_shock_duration':
            equity20 = float(np.prod(1.0 + risk[CN].tail(20).to_numpy(float)) - 1.0)
            ten_share = (0.7 if equity20 < 0 else 0.3) if role == 'information' else 0.5
            raw[:] = 0.0
            raw[columns.index(TEN)] = float(b.sum()) * ten_share
            raw[columns.index(FIVE)] = float(b.sum()) * (1.0 - ten_share)
            row.update(equity20=equity20, ten_share=ten_share,
                       selected='shock_duration' if ten_share > 0.5 else
                                'shorter_duration' if ten_share < 0.5 else 'fixed_curve')
        elif kind == 'equity_bond_hedge_tenor_low_equity':
            cov_five = float(risk[[CN, FIVE]].cov().loc[CN, FIVE])
            cov_ten = float(risk[[CN, TEN]].cov().loc[CN, TEN])
            require(np.isfinite([cov_five, cov_ten]).all(), 'hedge covariance unavailable')
            chosen = (TEN if cov_ten < cov_five else FIVE) if role == 'information' else FIVE
            raw[:] = 0.0
            raw[columns.index(CN)] = float(b.sum()) * 0.1
            raw[columns.index(chosen)] = float(b.sum()) * 0.9
            row.update(cn_five_cov=cov_five, cn_ten_cov=cov_ten, selected=chosen)
        elif kind == 'sector_downside_budget':
            downside = risk[[CONSUMER, HEALTH]].clip(upper=0).pow(2).mean()
            require((downside > 0).all(), 'sector downside risk unavailable')
            inv = 1.0 / np.sqrt(downside)
            consumer_share = float(inv[CONSUMER] / inv.sum()) if role == 'information' else 0.5
            raw[:] = 0.0
            raw[columns.index(CONSUMER)] = float(b.sum()) * consumer_share
            raw[columns.index(HEALTH)] = float(b.sum()) * (1.0 - consumer_share)
            row.update(consumer_downside=float(downside[CONSUMER]),
                       health_downside=float(downside[HEALTH]), consumer_share=consumer_share,
                       selected='consumer_lower_tail' if consumer_share > 0.5 else
                                'health_lower_tail' if consumer_share < 0.5 else 'equal_sector')
        covariance = risk.cov().to_numpy(float)
        target, factor, ceiling = _risk_cap(b, raw, covariance)
        out.loc[date] = target
        row.update(risk_scale=factor, base_variance=ceiling,
                   target_gross=float(target.sum()), raw_gross=float(raw.sum()))
        rows.append(row)
    return out, pd.DataFrame(rows)


def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request['config']

    def panel(key):
        frame = pd.read_parquet(verify_ref(config[key], request['workspace']))
        if 'trade_date' in frame.columns:
            frame.trade_date = pd.to_datetime(frame.trade_date)
            frame = frame.set_index('trade_date')
        frame.index = pd.to_datetime(frame.index)
        return frame

    quote = pd.read_parquet(verify_ref(config['quote_ref'], request['workspace']))
    target, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                               panel('observed_ref'), config['kind'], config['role'], quote_panels(quote))
    receipt['information_clock'] = 'retained T close; first-vintage PIT and exact opening depth uncertified'
    first = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(first) > 0, 'no source-ready formation')
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=target, details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': pd.Timestamp(first.iloc[0]).date().isoformat(),
                           'required_instruments': list(participation), 'participation': participation}})
    return prepared
