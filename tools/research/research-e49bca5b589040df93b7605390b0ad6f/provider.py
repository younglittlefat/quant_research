"""AER240 frozen formation-close candidate targets for the exposed 609-session cohort."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
ALT = '510300.SH'
HK = '159920.SZ'
FIVE = '511010.SH'
TEN = '511260.SH'
GOLD = '518880.SH'
SECTORS = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
SOURCE_CODES = {
    'gold_core_overlay': (CN, TEN, GOLD),
    'venue_blend': (CN, ALT),
    'duration_risk_budget': (FIVE, TEN),
    'sector_minvariance': (TEN, *SECTORS),
    'regional_core_split': (CN, HK, TEN),
}
REQUIRED = {
    'gold_core_overlay': {'information': {TEN: 'holding', GOLD: 'new_trade'}},
    'venue_blend': {'information': {CN: 'new_trade', ALT: 'new_trade'}},
    'duration_risk_budget': {'information': {TEN: 'holding', FIVE: 'new_trade'},
                             'matched': {TEN: 'holding'}},
    'sector_minvariance': {'information': {TEN: 'holding', **{c: 'holding' for c in SECTORS}},
                           'matched': {TEN: 'holding', **{c: 'holding' for c in SECTORS}}},
    'regional_core_split': {'information': {TEN: 'holding', CN: 'holding', HK: 'holding'},
                            'matched': {TEN: 'holding', CN: 'holding'}},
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


def _sector_minvar(covariance):
    matrix = covariance * 10000.0
    initial = np.repeat(1.0 / 6.0, 6)
    result = minimize(lambda x: float(x @ matrix @ x), initial,
                      jac=lambda x: 2.0 * matrix @ x, method='SLSQP',
                      bounds=[(0.05, 0.35)] * 6,
                      constraints=[{'type': 'eq', 'fun': lambda x: float(x.sum() - 1.0),
                                    'jac': lambda x: np.ones(6)}],
                      options={'ftol': 1e-12, 'maxiter': 300})
    require(result.success and np.isfinite(result.x).all() and
            abs(result.x.sum() - 1.0) < 1e-8 and result.x.min() >= 0.05 - 1e-8 and
            result.x.max() <= 0.35 + 1e-8, 'sector minvariance solver failed')
    return result.x


def generate(base, returns, observed, kind, role='information', amounts=None):
    """No candidate outcome is consulted; fallback is the actual Base target."""
    require(kind in SOURCE_CODES and role in REQUIRED[kind], 'unregistered candidate role')
    out = base * 0.0
    rows = []
    columns = list(base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        needed = set(SOURCE_CODES[kind]) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        amount_window = None
        if kind == 'venue_blend':
            amount_window = amounts.loc[:date, [CN, ALT]].tail(63) if amounts is not None else None
            ready = ready and amount_window is not None and len(amount_window) == 63 and \
                np.isfinite(amount_window.to_numpy()).all() and (amount_window.to_numpy() > 0).all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(b.sum()), 'kind': kind, 'role': role}
        if not ready:
            out.loc[date] = b
            rows.append(row)
            continue
        raw = b.copy()
        if kind == 'gold_core_overlay':
            cov_cg = float(risk[[CN, GOLD]].cov().loc[CN, GOLD])
            condition = cov_cg < 0.0
            if condition:
                core = b[columns.index(TEN)]
                risk_sleeve = max(0.0, float(b.sum()) - core)
                for i, code in enumerate(columns):
                    if code != TEN:
                        raw[i] *= 0.7
                raw[columns.index(GOLD)] += 0.3 * risk_sleeve
            row.update(cn_gold_covariance=cov_cg, condition=bool(condition),
                       selected='gold_core_overlay' if condition else 'base')
        elif kind == 'venue_blend':
            a = amount_window
            ratio = {c: float(a[c].tail(20).mean() / a[c].iloc[:43].mean()) for c in (CN, ALT)}
            total = ratio[CN] + ratio[ALT]
            raw[:] = 0.0
            raw[columns.index(CN)] = float(b.sum()) * ratio[CN] / total
            raw[columns.index(ALT)] = float(b.sum()) * ratio[ALT] / total
            row.update(cn_amount_ratio=ratio[CN], alt_amount_ratio=ratio[ALT],
                       cn_blend=float(ratio[CN] / total), selected='liquidity_weighted_dual_carrier')
        elif kind == 'duration_risk_budget':
            var5 = float(risk[FIVE].var(ddof=1))
            var10 = float(risk[TEN].var(ddof=1))
            require(var5 > 0 and var10 > 0, 'zero bond variance')
            bond = b[columns.index(TEN)]
            five_share = var10 / (var5 + var10)
            if role == 'information':
                raw[columns.index(TEN)] = bond * (1.0 - five_share)
                raw[columns.index(FIVE)] += bond * five_share
            row.update(five_variance=var5, ten_variance=var10, five_share=float(five_share),
                       selected='inverse_variance_bond_sleeve' if role == 'information' else 'base_bond_sleeve')
        elif kind == 'sector_minvariance':
            sector_cov = risk[list(SECTORS)].cov().to_numpy(float)
            weights = _sector_minvar(sector_cov) if role == 'information' else np.repeat(1.0 / 6.0, 6)
            core = b[columns.index(TEN)]
            equity_sleeve = max(0.0, float(b.sum()) - core)
            raw[:] = 0.0
            raw[columns.index(TEN)] = core
            for code, weight in zip(SECTORS, weights):
                raw[columns.index(code)] = equity_sleeve * float(weight)
            row.update(sector_weights=str({c: float(w) for c, w in zip(SECTORS, weights)}),
                       sector_gross=equity_sleeve, selected='minvariance' if role == 'information' else 'equal_sector')
        elif kind == 'regional_core_split':
            core = b[columns.index(TEN)]
            equity_sleeve = max(0.0, float(b.sum()) - core)
            raw[:] = 0.0
            raw[columns.index(TEN)] = core
            raw[columns.index(CN)] = equity_sleeve * (0.7 if role == 'information' else 1.0)
            if role == 'information':
                raw[columns.index(HK)] = equity_sleeve * 0.3
            row.update(regional_sleeve=equity_sleeve,
                       selected='fixed_70_30_cn_hk' if role == 'information' else 'fixed_cn')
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
    amounts = quote.pivot(index='trade_date', columns='ts_code', values='raw_amount')
    amounts.index = pd.to_datetime(amounts.index)
    amounts = amounts.sort_index()
    target, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                               panel('observed_ref'), config['kind'], config['role'], amounts)
    receipt['information_clock'] = 'retained T close; first-vintage PIT and exact opening depth uncertified'
    first = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(first) > 0, 'no source-ready formation')
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=target, details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': pd.Timestamp(first.iloc[0]).date().isoformat(),
                           'required_instruments': list(participation), 'participation': participation}})
    return prepared
