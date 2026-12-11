"""AER234 prespecified ETF mechanisms using retained T-close observations."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
TWIN = '510300.SH'
HK = '159920.SZ'
GOLD = '518880.SH'
GROWTH = '159915.SZ'
DIV = '510880.SH'
BANK = '512800.SH'
BROKER = '512880.SH'
CODES = (CN, TWIN, HK, GOLD, GROWTH, DIV, BANK, BROKER)
REQUIRED = {
    'regional_gold_bridge': {'information': {CN: 'new_trade', GOLD: 'new_trade'},
                             'matched': {CN: 'new_trade'}},
    'style_trend_participation': {'information': {GROWTH: 'new_trade', DIV: 'new_trade'},
                                  'matched': {GROWTH: 'new_trade', DIV: 'new_trade'}},
    'same_index_weakness': {'information': {CN: 'new_trade'},
                            'matched': {CN: 'new_trade'}},
    'intraday_range_shock': {'information': {CN: 'new_trade'},
                             'matched': {CN: 'new_trade'}},
    'financial_sector_divergence': {'information': {CN: 'new_trade'},
                                    'matched': {CN: 'new_trade'}},
}


def compound(frame, code, n):
    return float((1.0 + frame[code].tail(n)).prod() - 1.0)


def generate(base, returns, observed, quotes, kind):
    outputs = {role: base * 0.0 for role in ('information', 'matched')}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {'formation_date': date, 'risk_ready': bool(ready),
               'base_fallback': not ready, 'base_gross': gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        r = risk.loc[:, list(CODES)]
        if kind == 'regional_gold_bridge':
            hk20, cn20 = compound(r, HK, 20), compound(r, CN, 20)
            warning = hk20 < 0.0 and cn20 >= 0.0
            weights = {CN: 0.5, GOLD: 0.5} if warning else {CN: 1.0}
            parent = {CN: 0.5 if warning else 1.0}
            row.update(hk_return20=hk20, cn_return20=cn20, early_warning=warning,
                       selected='regional_gold_bridge', parent='regional_cash_reduction')
        elif kind == 'style_trend_participation':
            growth63, dividend63 = compound(r, GROWTH, 63), compound(r, DIV, 63)
            participate = growth63 > dividend63 and growth63 > 0.0
            weights = {GROWTH: 0.5, DIV: 0.5} if participate else {DIV: 1.0}
            c = r[[GROWTH, DIV]].cov()
            vg, vd, cd = float(c.loc[GROWTH, GROWTH]), float(c.loc[DIV, DIV]), float(c.loc[GROWTH, DIV])
            denominator = vg + vd - 2.0 * cd
            w_growth = float(np.clip((vd - cd) / denominator, 0.1, 0.9)) if denominator > 1e-12 else 0.5
            parent = {GROWTH: w_growth, DIV: 1.0 - w_growth}
            row.update(growth_return63=growth63, dividend_return63=dividend63,
                       growth_participation=participate, parent_minvar_growth=w_growth,
                       selected='trend_conditional_style', parent='continuous_minvar_style')
        elif kind == 'same_index_weakness':
            own20, twin20 = compound(r, CN, 20), compound(r, TWIN, 20)
            relative_weakness = own20 < twin20
            own_stress = own20 < 0.0
            weights = {CN: 0.5 if relative_weakness else 1.0}
            parent = {CN: 0.5 if own_stress else 1.0}
            row.update(own_return20=own20, twin_return20=twin20,
                       own_relative_weakness=relative_weakness, own_stress=own_stress,
                       selected='same_index_relative_weakness', parent='own_price_stress')
        elif kind == 'intraday_range_shock':
            q = quotes.loc[:date].tail(21)
            require(len(q) == 21, 'raw quote lookback incomplete')
            ranges = q.raw_high / q.raw_low - 1.0
            closes = (q.raw_close / q.raw_pre_close - 1.0).abs()
            range_limit = 2.0 * float(ranges.iloc[:-1].median())
            close_limit = 2.0 * float(closes.iloc[:-1].median())
            range_shock = float(ranges.iloc[-1]) > range_limit
            close_shock = float(closes.iloc[-1]) > close_limit
            weights = {CN: 0.5 if range_shock else 1.0}
            parent = {CN: 0.5 if close_shock else 1.0}
            row.update(today_raw_range=float(ranges.iloc[-1]), prior_range_median=float(ranges.iloc[:-1].median()),
                       today_raw_close_move=float(closes.iloc[-1]), prior_close_move_median=float(closes.iloc[:-1].median()),
                       range_shock=range_shock, close_shock=close_shock,
                       selected='intraday_range_shock', parent='close_move_shock')
        elif kind == 'financial_sector_divergence':
            broker20, bank20, cn20 = (compound(r, code, 20) for code in (BROKER, BANK, CN))
            financial_stress = broker20 - bank20 < -0.02
            own_stress = cn20 < 0.0
            weights = {CN: 0.5 if financial_stress else 1.0}
            parent = {CN: 0.5 if own_stress else 1.0}
            row.update(broker_return20=broker20, bank_return20=bank20, cn_return20=cn20,
                       broker_lags_bank=financial_stress, own_stress=own_stress,
                       selected='financial_sector_divergence', parent='own_price_stress')
        else:
            raise ValueError(kind)
        cov = risk.cov().to_numpy()
        ceiling = max(0.0, float(b @ cov @ b))
        row['base_variance'] = ceiling
        for role, raw in {'information': weights, 'matched': parent}.items():
            w = np.zeros(len(b))
            for code, value in raw.items():
                w[base.columns.get_loc(code)] = gross * float(value)
            variance = max(0.0, float(w @ cov @ w))
            factor = min(1.0, np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.0
            target = w * factor
            require(np.isfinite(target).all() and target.min() >= 0 and
                    target.sum() <= gross + 1e-10, 'invalid allocation')
            require(float(target @ cov @ target) <= ceiling + 1e-12,
                    'Base covariance ceiling violated')
            outputs[role].loc[date] = target
            row.update({role + '_scale': float(factor),
                        role + '_variance': float(target @ cov @ target),
                        role + '_gross': float(target.sum()), role + '_raw': str(raw)})
        rows.append(row)
    return outputs, pd.DataFrame(rows)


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

    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                                panel('observed_ref'), panel('quote_ref'), config['kind'])
    receipt['role'] = config['role']
    receipt['kind'] = config['kind']
    receipt['information_clock'] = 'T close observed prefix; first vintage and opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared