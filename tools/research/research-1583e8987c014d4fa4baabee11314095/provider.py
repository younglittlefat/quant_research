"""AER235 prespecified T-close ETF allocation and implementation mechanisms."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
TWIN = '510300.SH'
DIV = '510880.SH'
BOND5 = '511010.SH'
BOND10 = '511260.SH'
SECTORS = (
    '512480.SH',  # semiconductor
    '512880.SH',  # brokerage
    '512800.SH',  # bank
    '512660.SH',  # defense
    '159928.SZ',  # consumption
    '512170.SH',  # medical
)
CODES = (CN, TWIN, DIV, BOND5, BOND10, *SECTORS)
REQUIRED = {
    'range_dividend_substitution': {
        'information': {CN: 'new_trade', DIV: 'new_trade'},
        'matched': {CN: 'new_trade'},
    },
    'duration_cost_hurdle': {
        'information': {BOND5: 'new_trade', BOND10: 'new_trade'},
        'matched': {BOND5: 'new_trade', BOND10: 'new_trade'},
    },
    'same_index_quote_range_routing': {
        'information': {CN: 'new_trade', TWIN: 'new_trade'},
        'matched': {CN: 'holding'},
    },
    'sector_correlation_defense': {
        'information': {CN: 'new_trade', DIV: 'new_trade'},
        'matched': {DIV: 'holding'},
    },
    'low_open_intraday_recovery': {
        'information': {CN: 'new_trade', DIV: 'new_trade'},
        'matched': {CN: 'new_trade', DIV: 'new_trade'},
    },
}


def drawdown(frame, code, n):
    wealth = (1.0 + frame[code].tail(n)).cumprod()
    return float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)


def mean_pair_correlation(frame, n):
    values = frame.loc[:, list(SECTORS)].tail(n).to_numpy(float)
    matrix = np.corrcoef(values, rowvar=False)
    upper = matrix[np.triu_indices(len(SECTORS), k=1)]
    require(np.isfinite(upper).all(), 'sector pair correlation undefined')
    return float(upper.mean())


def quote_by_code(quotes):
    return {code: quotes.loc[quotes.ts_code == code].sort_index()
            for code in (CN, TWIN)}


def generate(base, returns, observed, quotes, kind):
    """Return native formation targets and an auditable return-blind signal receipt."""
    outputs = {role: base * 0.0 for role in ('information', 'matched')}
    q = quote_by_code(quotes)
    rows = []
    current_bond = BOND10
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
        if kind == 'range_dividend_substitution':
            past = q[CN].loc[:date].tail(21)
            require(len(past) == 21, 'CSI300 range lookback incomplete')
            ranges = past.raw_high / past.raw_low - 1.0
            limit = 2.0 * float(ranges.iloc[:-1].median())
            shock = float(ranges.iloc[-1]) > limit
            weights = {CN: 0.5, DIV: 0.5} if shock else {CN: 1.0}
            parent = {CN: 0.5 if shock else 1.0}
            row.update(today_range=float(ranges.iloc[-1]), prior_range_median=float(ranges.iloc[:-1].median()),
                       range_shock=bool(shock), selected='dividend_substitution',
                       parent='AER234-04_cash_reduction')
        elif kind == 'duration_cost_hurdle':
            dd5, dd10 = drawdown(risk, BOND5, 63), drawdown(risk, BOND10, 63)
            direct_parent = BOND5 if dd10 < dd5 else BOND10
            other = BOND5 if current_bond == BOND10 else BOND10
            current_dd = dd5 if current_bond == BOND5 else dd10
            other_dd = dd5 if other == BOND5 else dd10
            hurdle = 2.0 * (0.0017 + max(0.0003, 5.0 / (50000.0 * gross))) if gross > 0 else float('inf')
            switch = other_dd - current_dd > hurdle
            if switch:
                current_bond = other
            weights, parent = {current_bond: 1.0}, {direct_parent: 1.0}
            row.update(bond5_drawdown63=dd5, bond10_drawdown63=dd10,
                       cost_hurdle=hurdle, switch=bool(switch),
                       selected=current_bond, parent=direct_parent)
        elif kind == 'same_index_quote_range_routing':
            spread = {}
            for code in (CN, TWIN):
                x = q[code].loc[:date].tail(20)
                require(len(x) == 20, 'same-index quote lookback incomplete')
                spread[code] = float((x.raw_high / x.raw_low - 1.0).median())
            selected = TWIN if spread[TWIN] < spread[CN] else CN
            weights, parent = {selected: 1.0}, {CN: 1.0}
            row.update(cn_median_range20=spread[CN], twin_median_range20=spread[TWIN],
                       selected=selected, parent=CN)
        elif kind == 'sector_correlation_defense':
            recent_corr = mean_pair_correlation(risk, 20)
            background_corr = mean_pair_correlation(risk, 63)
            concentration = recent_corr > background_corr
            selected = DIV if concentration else CN
            weights, parent = {selected: 1.0}, {DIV: 1.0}
            row.update(sector_mean_corr20=recent_corr, sector_mean_corr63=background_corr,
                       concentration=bool(concentration), selected=selected, parent=DIV)
        elif kind == 'low_open_intraday_recovery':
            x = q[CN].loc[date]
            require(isinstance(x, pd.Series), 'duplicate CSI300 quote date')
            low_open = float(x.raw_open / x.raw_pre_close) < 1.0
            intraday_recovery = float(x.raw_close / x.raw_open) > 1.0
            full_day_positive = float(x.raw_close / x.raw_pre_close) > 1.0
            selected = CN if low_open and intraday_recovery else DIV
            direct_parent = CN if full_day_positive else DIV
            weights, parent = {selected: 1.0}, {direct_parent: 1.0}
            row.update(raw_gap=float(x.raw_open / x.raw_pre_close - 1.0),
                       raw_intraday=float(x.raw_close / x.raw_open - 1.0),
                       low_open=bool(low_open), intraday_recovery=bool(intraday_recovery),
                       full_day_positive=bool(full_day_positive),
                       selected=selected, parent=direct_parent)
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
                        role + '_gross': float(target.sum()),
                        role + '_raw': str(raw)})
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