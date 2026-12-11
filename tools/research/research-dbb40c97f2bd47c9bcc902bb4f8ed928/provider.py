"""AER244 frozen formation-close mechanisms; all target rules use retained prefixes only."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN, MID, TEN, FIVE = '159919.SZ', '510500.SH', '511260.SH', '511010.SH'
BANK, BROKER = '512800.SH', '512880.SH'
CONSUMER, HEALTH = '159928.SZ', '512170.SH'
SOURCE_CODES = {
    'financial_attention_bond_core': (BANK, BROKER, TEN),
    'sector_market_tail_budget': (CONSUMER, HEALTH, CN),
    'overnight_gap_equity_budget': (CN, TEN),
    'style_dispersion_equity_budget': (CN, MID, TEN),
    'equity_tail_bond_hedge': (CN, FIVE, TEN),
}
REQUIRED = {
    'financial_attention_bond_core': {
        'information': {TEN: 'holding', BANK: 'new_trade', BROKER: 'new_trade'},
        'matched': {BANK: 'new_trade', BROKER: 'new_trade'}},
    'sector_market_tail_budget': {
        'information': {CONSUMER: 'new_trade', HEALTH: 'new_trade'},
        'matched': {CONSUMER: 'new_trade', HEALTH: 'new_trade'}},
    'overnight_gap_equity_budget': {
        'information': {CN: 'new_trade', TEN: 'new_trade'},
        'matched': {CN: 'holding', TEN: 'holding'}},
    'style_dispersion_equity_budget': {
        'information': {CN: 'new_trade', TEN: 'new_trade'},
        'matched': {CN: 'holding', TEN: 'holding'}},
    'equity_tail_bond_hedge': {
        'information': {CN: 'holding', FIVE: 'new_trade', TEN: 'new_trade'},
        'matched': {CN: 'holding', FIVE: 'new_trade', TEN: 'new_trade'}},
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
    require(kind in SOURCE_CODES and role in REQUIRED[kind], 'unregistered role')
    panels = panels or {}
    out = base * 0.0
    rows = []
    columns = list(base.columns)
    index = {code: columns.index(code) for code in SOURCE_CODES[kind]}
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        needed = set(SOURCE_CODES[kind]) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        if kind == 'financial_attention_bond_core':
            amount = panels['amount'].loc[:date, [BANK, BROKER]].tail(63)
            ready = ready and len(amount) == 63 and np.isfinite(amount.to_numpy()).all() and (amount.to_numpy() > 0).all()
        if kind == 'overnight_gap_equity_budget':
            gap = panels['gap'].loc[:date, CN].tail(20)
            intraday = panels['intraday'].loc[:date, CN].tail(20)
            ready = ready and len(gap) == len(intraday) == 20 and np.isfinite(gap).all() and np.isfinite(intraday).all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(b.sum()), 'kind': kind, 'role': role}
        if not ready:
            out.loc[date] = b
            rows.append(row)
            continue
        raw = b.copy()
        gross = float(b.sum())
        if kind == 'financial_attention_bond_core':
            amount = panels['amount'].loc[:date, [BANK, BROKER]].tail(63)
            recent = float(amount[BROKER].tail(20).mean() / amount[BANK].tail(20).mean())
            prior = float(amount[BROKER].iloc[:43].mean() / amount[BANK].iloc[:43].mean())
            acceleration = recent / prior
            bank20 = float(np.prod(1.0 + risk[BANK].tail(20).to_numpy(float)) - 1.0)
            broker20 = float(np.prod(1.0 + risk[BROKER].tail(20).to_numpy(float)) - 1.0)
            broker_share = 0.7 if acceleration > 1.0 and broker20 < bank20 else 0.3
            core = float(b[columns.index(TEN)]) if role == 'information' else 0.0
            residual = gross - core
            raw[:] = 0.0
            raw[index[BROKER]] = residual * broker_share
            raw[index[BANK]] = residual * (1.0 - broker_share)
            if role == 'information':
                raw[index[TEN]] = core
            row.update(attention_acceleration=acceleration, bank20=bank20, broker20=broker20,
                       broker_share=broker_share, bond_core=core, selected='broker' if broker_share > 0.5 else 'bank')
        elif kind == 'sector_market_tail_budget':
            sector = risk[[CONSUMER, HEALTH]]
            if role == 'information':
                sector = sector.loc[risk[CN] < 0]
                require(len(sector) >= 10, 'fewer than ten market-down observations')
            downside = sector.clip(upper=0).pow(2).mean()
            require((downside > 0).all(), 'sector downside risk unavailable')
            inv = 1.0 / np.sqrt(downside)
            consumer_share = float(inv[CONSUMER] / inv.sum())
            raw[:] = 0.0
            raw[index[CONSUMER]] = gross * consumer_share
            raw[index[HEALTH]] = gross * (1.0 - consumer_share)
            row.update(consumer_downside=float(downside[CONSUMER]), health_downside=float(downside[HEALTH]),
                       consumer_share=consumer_share, market_down_observations=int(len(sector)),
                       selected='consumer_tail' if consumer_share > 0.5 else 'health_tail')
        elif kind == 'overnight_gap_equity_budget':
            gap = panels['gap'].loc[:date, CN].tail(20).to_numpy(float)
            day = panels['intraday'].loc[:date, CN].tail(20).to_numpy(float)
            overnight_risk = float(np.mean(np.minimum(gap, 0.0) ** 2))
            intraday_risk = float(np.mean(np.minimum(day, 0.0) ** 2))
            equity_share = (0.0 if overnight_risk > intraday_risk else 0.1) if role == 'information' else 0.05
            raw[:] = 0.0
            raw[index[CN]] = gross * equity_share
            raw[index[TEN]] = gross * (1.0 - equity_share)
            row.update(overnight_downside=overnight_risk, intraday_downside=intraday_risk,
                       equity_share=equity_share, selected='gap_defense' if equity_share < 0.05 else 'equity_normal' if equity_share > 0.05 else 'fixed_budget')
        elif kind == 'style_dispersion_equity_budget':
            spread = (risk[CN] - risk[MID]).abs()
            recent_dispersion = float(spread.tail(20).mean())
            prior_dispersion = float(spread.iloc[:43].mean())
            equity_share = (0.0 if recent_dispersion > prior_dispersion else 0.1) if role == 'information' else 0.05
            raw[:] = 0.0
            raw[index[CN]] = gross * equity_share
            raw[index[TEN]] = gross * (1.0 - equity_share)
            row.update(recent_style_dispersion=recent_dispersion, prior_style_dispersion=prior_dispersion,
                       equity_share=equity_share, selected='style_fragility' if equity_share < 0.05 else 'equity_normal' if equity_share > 0.05 else 'fixed_budget')
        elif kind == 'equity_tail_bond_hedge':
            if role == 'information':
                cutoff = float(risk[CN].quantile(0.25))
                tail = risk.loc[risk[CN] <= cutoff, [FIVE, TEN]]
                chosen = TEN if tail[TEN].mean() > tail[FIVE].mean() else FIVE
                row.update(equity_tail_cutoff=cutoff, tail_days=int(len(tail)),
                           five_tail_mean=float(tail[FIVE].mean()), ten_tail_mean=float(tail[TEN].mean()))
            else:
                cov = risk[[CN, FIVE, TEN]].cov()
                chosen = TEN if cov.loc[CN, TEN] < cov.loc[CN, FIVE] else FIVE
                row.update(five_cov=float(cov.loc[CN, FIVE]), ten_cov=float(cov.loc[CN, TEN]))
            raw[:] = 0.0
            raw[index[CN]] = gross * 0.1
            raw[index[chosen]] = gross * 0.9
            row.update(selected=chosen)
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
