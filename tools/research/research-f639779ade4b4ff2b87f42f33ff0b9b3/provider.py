"""AER236 prespecified T-close economic mechanisms; no return labels are used to design rules."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
DIV = '510880.SH'
BOND5 = '511010.SH'
BOND10 = '511260.SH'
GOLD = '518880.SH'
SECTORS = ('512480.SH', '512880.SH', '512800.SH',
           '512660.SH', '159928.SZ', '512170.SH')
CODES = (CN, DIV, BOND5, BOND10, GOLD, *SECTORS)
REQUIRED = {
    'correlation_bond_refuge': {
        'information': {CN: 'new_trade', BOND5: 'new_trade'},
        'matched': {CN: 'new_trade', DIV: 'new_trade'},
    },
    'range_gold_refuge': {
        'information': {CN: 'new_trade', GOLD: 'new_trade'},
        'matched': {CN: 'new_trade', DIV: 'new_trade'},
    },
    'sector_dispersion_rebalance': {
        'information': {CN: 'new_trade', **{c: 'new_trade' for c in SECTORS}},
        'matched': {c: 'holding' for c in SECTORS},
    },
    'downside_risk_budget': {
        'information': {CN: 'new_trade', DIV: 'new_trade'},
        'matched': {CN: 'holding', DIV: 'holding'},
    },
    'bond_relative_trend': {
        'information': {BOND5: 'new_trade', BOND10: 'new_trade'},
        'matched': {BOND10: 'holding'},
    },
}


def mean_pair_correlation(frame, n):
    matrix = np.corrcoef(frame.loc[:, list(SECTORS)].tail(n).to_numpy(float), rowvar=False)
    upper = matrix[np.triu_indices(len(SECTORS), k=1)]
    require(np.isfinite(upper).all(), 'sector pair correlation undefined')
    return float(upper.mean())


def generate(base, returns, observed, quotes, kind):
    """Produce candidate/control native targets and return-blind formation receipt."""
    outputs = {role: base * 0.0 for role in ('information', 'matched')}
    q_cn = quotes.loc[quotes.ts_code == CN].sort_index()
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
        if kind == 'correlation_bond_refuge':
            recent = mean_pair_correlation(risk, 20)
            background = mean_pair_correlation(risk, 63)
            stress = recent > background
            weights = {BOND5: 1.0} if stress else {CN: 1.0}
            parent = {DIV: 1.0} if stress else {CN: 1.0}
            row.update(sector_corr20=recent, sector_corr63=background,
                       concentration=bool(stress), selected=BOND5 if stress else CN,
                       parent=DIV if stress else CN)
        elif kind == 'range_gold_refuge':
            past = q_cn.loc[:date].tail(21)
            require(len(past) == 21, 'CSI300 quote range lookback incomplete')
            ranges = past.raw_high / past.raw_low - 1.0
            limit = 2.0 * float(ranges.iloc[:-1].median())
            shock = float(ranges.iloc[-1]) > limit
            weights = {CN: 0.5, GOLD: 0.5} if shock else {CN: 1.0}
            parent = {CN: 0.5, DIV: 0.5} if shock else {CN: 1.0}
            row.update(today_range=float(ranges.iloc[-1]), prior_range_median=float(ranges.iloc[:-1].median()),
                       range_shock=bool(shock), selected='gold_refuge' if shock else CN,
                       parent='AER235-01')
        elif kind == 'sector_dispersion_rebalance':
            daily_std = risk.loc[:, list(SECTORS)].std(axis=1, ddof=0)
            recent = float(daily_std.tail(20).mean())
            prior = float(daily_std.iloc[:43].mean())
            dispersed = recent > prior
            basket = {c: 1.0 / len(SECTORS) for c in SECTORS}
            weights = basket if dispersed else {CN: 1.0}
            parent = basket
            row.update(sector_dispersion_recent=recent, sector_dispersion_prior=prior,
                       dispersed=bool(dispersed), selected='sector_basket' if dispersed else CN,
                       parent='static_sector_basket')
        elif kind == 'downside_risk_budget':
            down = {c: float(np.sqrt(np.mean(np.square(np.minimum(
                risk[c].to_numpy(float), 0.0))))) for c in (CN, DIV)}
            inverse = {c: 1.0 / max(down[c], 1e-6) for c in (CN, DIV)}
            total = sum(inverse.values())
            weights = {c: inverse[c] / total for c in (CN, DIV)}
            parent = {CN: 0.5, DIV: 0.5}
            row.update(cn_downside_rms63=down[CN], dividend_downside_rms63=down[DIV],
                       cn_raw_share=weights[CN], selected='downside_risk_budget',
                       parent='static_equal_equity')
        elif kind == 'bond_relative_trend':
            cumulative = {c: float(np.prod(1.0 + risk[c].to_numpy(float)) - 1.0)
                          for c in (BOND5, BOND10)}
            selected = BOND10 if cumulative[BOND10] > cumulative[BOND5] else BOND5
            weights, parent = {selected: 1.0}, {BOND10: 1.0}
            row.update(bond5_total_return63=cumulative[BOND5],
                       bond10_total_return63=cumulative[BOND10],
                       selected=selected, parent=BOND10)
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
    receipt['information_clock'] = 'T close retained prefix; first vintage and opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared
