"""AER242 frozen formation-close targets for the exposed 609-session cohort."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
MID = '510500.SH'
HK = '159920.SZ'
TEN = '511260.SH'
GOLD = '518880.SH'
BANK = '512800.SH'
BROKER = '512880.SH'
CONSUMER = '159928.SZ'
HEALTH = '512170.SH'
SOURCE_CODES = {
    'bond_drawdown_gold': (TEN, GOLD),
    'size_hysteresis': (CN, MID),
    'financial_attention': (BANK, BROKER),
    'regional_correlation': (CN, HK),
    'sector_close_pressure': (CONSUMER, HEALTH),
}
REQUIRED = {
    'bond_drawdown_gold': {
        'information': {TEN: 'holding', GOLD: 'new_trade'},
        'matched': {TEN: 'holding', GOLD: 'new_trade'}},
    'size_hysteresis': {
        'information': {CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'new_trade', MID: 'new_trade'}},
    'financial_attention': {
        'information': {BANK: 'new_trade', BROKER: 'new_trade'},
        'matched': {BANK: 'new_trade', BROKER: 'new_trade'}},
    'regional_correlation': {
        'information': {CN: 'holding', HK: 'new_trade'},
        'matched': {CN: 'holding'}},
    'sector_close_pressure': {
        'information': {CONSUMER: 'new_trade', HEALTH: 'new_trade'},
        'matched': {CONSUMER: 'new_trade', HEALTH: 'new_trade'}},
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
    amounts = quote.pivot(index='trade_date', columns='ts_code', values='raw_amount')
    ranges = quote.assign(range_fraction=(quote.raw_high - quote.raw_low) / quote.raw_close).pivot(
        index='trade_date', columns='ts_code', values='range_fraction')
    spread = (quote.raw_high - quote.raw_low).clip(lower=1e-8)
    locations = quote.assign(close_location=(quote.raw_close - quote.raw_low) / spread).pivot(
        index='trade_date', columns='ts_code', values='close_location')
    for frame in (amounts, ranges, locations):
        frame.index = pd.to_datetime(frame.index)
        frame.sort_index(inplace=True)
    return amounts, ranges, locations


def generate(base, returns, observed, kind, role='information', amounts=None, ranges=None,
             locations=None):
    """Generate targets from retained T-close prefixes; no candidate return is consulted."""
    require(kind in SOURCE_CODES and role in REQUIRED[kind], 'unregistered candidate role')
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
        amount_window = None
        location_window = None
        if kind == 'financial_attention':
            amount_window = amounts.loc[:date, [BANK, BROKER]].tail(63) if amounts is not None else None
            ready = ready and amount_window is not None and len(amount_window) == 63 and \
                np.isfinite(amount_window.to_numpy()).all() and (amount_window.to_numpy() > 0).all()
        if kind == 'sector_close_pressure':
            location_window = locations.loc[:date, [CONSUMER, HEALTH]].tail(20) if locations is not None else None
            ready = ready and location_window is not None and len(location_window) == 20 and \
                np.isfinite(location_window.to_numpy()).all() and \
                (location_window.to_numpy() >= -1e-10).all() and \
                (location_window.to_numpy() <= 1 + 1e-10).all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(b.sum()), 'kind': kind, 'role': role}
        if not ready:
            out.loc[date] = b
            rows.append(row)
            continue
        raw = b.copy()
        if kind == 'bond_drawdown_gold':
            bond20 = float(np.prod(1.0 + risk[TEN].tail(20).to_numpy(float)) - 1.0)
            gold20 = float(np.prod(1.0 + risk[GOLD].tail(20).to_numpy(float)) - 1.0)
            defend = bool(bond20 < 0 and gold20 > 0)
            substitute = defend if role == 'information' else True
            core = b[columns.index(TEN)]
            if substitute:
                raw[columns.index(TEN)] = core * 0.7
                raw[columns.index(GOLD)] += core * 0.3
            row.update(bond20=bond20, gold20=gold20, core=core,
                       selected='bond_loss_gold_gain' if substitute else 'base_core')
        elif kind == 'size_hysteresis':
            cn20 = float(np.prod(1.0 + risk[CN].tail(20).to_numpy(float)) - 1.0)
            mid20 = float(np.prod(1.0 + risk[MID].tail(20).to_numpy(float)) - 1.0)
            sign = 1 if cn20 > mid20 else -1 if mid20 > cn20 else 0
            if role == 'information':
                style_signs.append(sign)
                if len(style_signs) >= 5 and all(x == 1 for x in style_signs[-5:]):
                    previous_style = MID
                elif len(style_signs) >= 5 and all(x == -1 for x in style_signs[-5:]):
                    previous_style = CN
                chosen = previous_style
            else:
                chosen = MID if cn20 > mid20 else CN
            raw[:] = 0.0
            raw[columns.index(chosen)] = float(b.sum())
            row.update(cn20=cn20, mid20=mid20, observed_sign=sign, selected=chosen)
        elif kind == 'financial_attention':
            recent_ratio = float(amount_window[BROKER].tail(20).mean() / amount_window[BANK].tail(20).mean())
            prior_ratio = float(amount_window[BROKER].iloc[:43].mean() / amount_window[BANK].iloc[:43].mean())
            acceleration = recent_ratio / prior_ratio
            broker_share = (0.7 if acceleration > 1 else 0.3) if role == 'information' else 0.5
            raw[:] = 0.0
            raw[columns.index(BROKER)] = float(b.sum()) * broker_share
            raw[columns.index(BANK)] = float(b.sum()) * (1.0 - broker_share)
            row.update(broker_bank_amount_acceleration=acceleration, broker_share=broker_share,
                       selected='attention_broker' if broker_share > 0.5 else
                                'attention_bank' if broker_share < 0.5 else 'equal_financial')
        elif kind == 'regional_correlation':
            correlation = float(risk[[CN, HK]].corr().iloc[0, 1])
            require(np.isfinite(correlation), 'regional correlation unavailable')
            diversify = role == 'information' and correlation < 0.5
            raw[:] = 0.0
            raw[columns.index(CN)] = float(b.sum()) * (0.5 if diversify else 1.0)
            if diversify:
                raw[columns.index(HK)] = float(b.sum()) * 0.5
            row.update(cn_hk_correlation=correlation,
                       selected='regional_diversification' if diversify else 'domestic_core')
        elif kind == 'sector_close_pressure':
            consumer_location = float(location_window[CONSUMER].mean())
            health_location = float(location_window[HEALTH].mean())
            consumer_share = (0.7 if consumer_location > health_location else 0.3) if role == 'information' else 0.5
            raw[:] = 0.0
            raw[columns.index(CONSUMER)] = float(b.sum()) * consumer_share
            raw[columns.index(HEALTH)] = float(b.sum()) * (1.0 - consumer_share)
            row.update(consumer_close_location=consumer_location, health_close_location=health_location,
                       consumer_share=consumer_share,
                       selected='consumer_close_demand' if consumer_share > 0.5 else
                                'health_close_demand' if consumer_share < 0.5 else 'equal_defensive')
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
    amounts, ranges, locations = quote_panels(quote)
    target, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                               panel('observed_ref'), config['kind'], config['role'], amounts, ranges, locations)
    receipt['information_clock'] = 'retained T close; first-vintage PIT and exact opening depth uncertified'
    first = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(first) > 0, 'no source-ready formation')
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=target, details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': pd.Timestamp(first.iloc[0]).date().isoformat(),
                           'required_instruments': list(participation), 'participation': participation}})
    return prepared