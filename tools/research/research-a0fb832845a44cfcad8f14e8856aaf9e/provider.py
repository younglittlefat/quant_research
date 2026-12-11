"""AER241 frozen formation-close targets for the exposed 609-session cohort."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
ALT = '510300.SH'
MID = '510500.SH'
TEN = '511260.SH'
GOLD = '518880.SH'
SECTORS = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
SOURCE_CODES = {
    'sector_downside': (TEN, *SECTORS),
    'venue_range_quality': (CN, ALT),
    'tail_risk_sleeve': (CN, TEN, GOLD),
    'size_reversion': (CN, MID),
    'duration_gold_substitute': (TEN, GOLD),
}
REQUIRED = {
    'sector_downside': {
        'information': {TEN: 'holding', **{c: 'holding' for c in SECTORS}},
        'matched': {TEN: 'holding', **{c: 'holding' for c in SECTORS}}},
    'venue_range_quality': {
        'information': {CN: 'new_trade', ALT: 'new_trade'},
        'matched': {CN: 'new_trade', ALT: 'new_trade'}},
    'tail_risk_sleeve': {
        'information': {TEN: 'holding', CN: 'new_trade', GOLD: 'new_trade'},
        'matched': {TEN: 'holding', CN: 'new_trade', GOLD: 'new_trade'}},
    'size_reversion': {
        'information': {CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'holding'}},
    'duration_gold_substitute': {
        'information': {TEN: 'holding', GOLD: 'new_trade'},
        'matched': {TEN: 'holding'}},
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


def _sector_opt(matrix):
    scaled = matrix * 10000.0
    initial = np.repeat(1.0 / 6.0, 6)
    result = minimize(lambda x: float(x @ scaled @ x), initial,
                      jac=lambda x: 2.0 * scaled @ x, method='SLSQP',
                      bounds=[(0.05, 0.35)] * 6,
                      constraints=[{'type': 'eq', 'fun': lambda x: float(x.sum() - 1.0),
                                    'jac': lambda x: np.ones(6)}],
                      options={'ftol': 1e-12, 'maxiter': 300})
    require(result.success and np.isfinite(result.x).all() and
            abs(result.x.sum() - 1.0) < 1e-8 and result.x.min() >= 0.05 - 1e-8 and
            result.x.max() <= 0.35 + 1e-8, 'sector allocation solver failed')
    return result.x


def quote_panels(quote):
    amounts = quote.pivot(index='trade_date', columns='ts_code', values='raw_amount')
    ranges = quote.assign(range_fraction=(quote.raw_high - quote.raw_low) / quote.raw_close).pivot(
        index='trade_date', columns='ts_code', values='range_fraction')
    for frame in (amounts, ranges):
        frame.index = pd.to_datetime(frame.index)
        frame.sort_index(inplace=True)
    return amounts, ranges


def generate(base, returns, observed, kind, role='information', amounts=None, ranges=None):
    """Generate targets from retained T-close prefixes; no candidate return is consulted."""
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
        range_window = None
        if kind == 'venue_range_quality':
            amount_window = amounts.loc[:date, [CN, ALT]].tail(63) if amounts is not None else None
            range_window = ranges.loc[:date, [CN, ALT]].tail(20) if ranges is not None else None
            ready = ready and amount_window is not None and range_window is not None and \
                len(amount_window) == 63 and len(range_window) == 20 and \
                np.isfinite(amount_window.to_numpy()).all() and (amount_window.to_numpy() > 0).all() and \
                np.isfinite(range_window.to_numpy()).all() and (range_window.to_numpy() >= 0).all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(b.sum()), 'kind': kind, 'role': role}
        if not ready:
            out.loc[date] = b
            rows.append(row)
            continue
        raw = b.copy()
        if kind == 'sector_downside':
            sector_ret = risk[list(SECTORS)].to_numpy(float)
            if role == 'information':
                downside = np.minimum(sector_ret, 0.0)
                matrix = downside.T @ downside / len(downside)
            else:
                matrix = risk[list(SECTORS)].cov().to_numpy(float)
            weights = _sector_opt(matrix)
            core = b[columns.index(TEN)]
            sleeve = max(0.0, float(b.sum()) - core)
            raw[:] = 0.0
            raw[columns.index(TEN)] = core
            for code, weight in zip(SECTORS, weights):
                raw[columns.index(code)] = sleeve * float(weight)
            row.update(sector_weights=str({c: float(w) for c, w in zip(SECTORS, weights)}),
                       sector_gross=sleeve, selected='downside_sector' if role == 'information' else 'full_cov_sector')
        elif kind == 'venue_range_quality':
            expansion = {c: float(amount_window[c].tail(20).mean() / amount_window[c].iloc[:43].mean())
                         for c in (CN, ALT)}
            avg_range = {c: max(1e-6, float(range_window[c].mean())) for c in (CN, ALT)}
            scores = {c: expansion[c] / avg_range[c] if role == 'information' else expansion[c]
                      for c in (CN, ALT)}
            total = scores[CN] + scores[ALT]
            raw[:] = 0.0
            raw[columns.index(CN)] = float(b.sum()) * scores[CN] / total
            raw[columns.index(ALT)] = float(b.sum()) * scores[ALT] / total
            row.update(cn_expansion=expansion[CN], alt_expansion=expansion[ALT],
                       cn_range=avg_range[CN], alt_range=avg_range[ALT],
                       cn_weight=float(scores[CN] / total),
                       selected='expansion_per_range' if role == 'information' else 'expansion_only')
        elif kind == 'tail_risk_sleeve':
            core = b[columns.index(TEN)]
            sleeve = max(0.0, float(b.sum()) - core)
            negative = np.minimum(risk[[CN, GOLD]].to_numpy(float), 0.0)
            rms = np.sqrt(np.mean(negative ** 2, axis=0))
            require(np.isfinite(rms).all() and (rms > 0).all(), 'downside RMS unavailable')
            cn_share = float(rms[1] / (rms[0] + rms[1])) if role == 'information' else 0.5
            raw[:] = 0.0
            raw[columns.index(TEN)] = core
            raw[columns.index(CN)] = sleeve * cn_share
            raw[columns.index(GOLD)] = sleeve * (1.0 - cn_share)
            row.update(cn_downside_rms=float(rms[0]), gold_downside_rms=float(rms[1]),
                       cn_share=cn_share, sleeve=sleeve,
                       selected='inverse_downside_sleeve' if role == 'information' else 'equal_sleeve')
        elif kind == 'size_reversion':
            cn20 = float(np.prod(1.0 + risk[CN].tail(20).to_numpy(float)) - 1.0)
            mid20 = float(np.prod(1.0 + risk[MID].tail(20).to_numpy(float)) - 1.0)
            chosen = MID if cn20 > mid20 and role == 'information' else CN
            if role == 'information' and mid20 > cn20:
                chosen = CN
            raw[:] = 0.0
            raw[columns.index(chosen)] = float(b.sum())
            row.update(cn20=cn20, mid20=mid20, selected=chosen)
        elif kind == 'duration_gold_substitute':
            core = b[columns.index(TEN)]
            if role == 'information':
                raw[columns.index(TEN)] = core * 0.7
                raw[columns.index(GOLD)] += core * 0.3
            row.update(core=core, gold_from_duration=float(core * 0.3) if role == 'information' else 0.0,
                       selected='bond_gold_substitution' if role == 'information' else 'deployed_base')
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
    amounts, ranges = quote_panels(quote)
    target, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                               panel('observed_ref'), config['kind'], config['role'], amounts, ranges)
    receipt['information_clock'] = 'retained T close; first-vintage PIT and exact opening depth uncertified'
    first = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(first) > 0, 'no source-ready formation')
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=target, details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': pd.Timestamp(first.iloc[0]).date().isoformat(),
                           'required_instruments': list(participation), 'participation': participation}})
    return prepared