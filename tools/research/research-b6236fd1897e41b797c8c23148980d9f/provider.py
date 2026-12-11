"""AER231 事前定义的五种ETF价格/成交额配置机制。"""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
GOLD = '518880.SH'
DEF = '512660.SH'
BOND = '511260.SH'
HK = '159920.SZ'
MID = '159922.SZ'
GROWTH = '159915.SZ'
DIV = '510880.SH'
SEMI = '512480.SH'
BANK = '512700.SH'
CODES = (CN, GOLD, DEF, BOND, HK, MID, GROWTH, DIV, SEMI, BANK)
BREADTH = (CN, GROWTH, MID, DIV, DEF, SEMI, BANK)
REQUIRED = {
    'drawdown_gold_reserve': {
        'information': {CN: 'new_trade', GOLD: 'new_trade'},
        'matched': {CN: 'new_trade'},
    },
    'defense_relative_resilience': {
        'information': {CN: 'new_trade', DEF: 'new_trade', BOND: 'new_trade'},
        'matched': {CN: 'new_trade', DEF: 'new_trade'},
    },
    'cn_hk_geographic_barbell': {
        'information': {CN: 'holding', HK: 'holding'},
        'matched': {CN: 'holding'},
    },
    'midcap_turnover_attention': {
        'information': {CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'new_trade', MID: 'new_trade'},
    },
    'etf_family_breadth': {
        'information': {CN: 'new_trade', BOND: 'new_trade'},
        'matched': {CN: 'new_trade', BOND: 'new_trade'},
    },
}


def compound(frame, code, n):
    return float((1.0 + frame[code].tail(n)).prod() - 1.0)


def generate(base, returns, observed, amount, kind):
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
        if kind == 'drawdown_gold_reserve':
            wealth = (1.0 + r[CN].tail(63)).cumprod()
            drawdown = float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)
            share = float(np.clip(1.0 + drawdown / 0.15, 0.0, 1.0))
            weights = {CN: share, GOLD: 1.0 - share}
            parent = {CN: share}
            row.update(equity_drawdown63=drawdown, equity_share=share,
                       selected='equity_gold_reserve', parent='aer230_equity_cash_cushion')
        elif kind == 'defense_relative_resilience':
            market20 = compound(r, CN, 20)
            defense20 = compound(r, DEF, 20)
            stressed = market20 < 0.0
            resilient = defense20 > market20
            chosen = DEF if stressed and resilient else (BOND if stressed else CN)
            parent_code = DEF if stressed else CN
            weights, parent = {chosen: 1.0}, {parent_code: 1.0}
            row.update(market_return20=market20, defense_return20=defense20,
                       stressed=bool(stressed), relative_resilient=bool(resilient),
                       selected=chosen, parent=parent_code)
        elif kind == 'cn_hk_geographic_barbell':
            weights = {CN: 0.5, HK: 0.5}
            parent = {CN: 1.0}
            row.update(selected='cn_hk_static_half', parent=CN)
        elif kind == 'midcap_turnover_attention':
            last40 = amount.loc[:date].tail(40)
            require(len(last40) == 40 and np.isfinite(last40[[CN, MID]].to_numpy()).all()
                    and (last40[[CN, MID]].to_numpy() > 0).all(),
                    'turnover panel is missing or has zero denominator')
            cn_growth = float(last40[CN].tail(20).mean() / last40[CN].head(20).mean())
            mid_growth = float(last40[MID].tail(20).mean() / last40[MID].head(20).mean())
            cn_price20 = compound(r, CN, 20)
            mid_price20 = compound(r, MID, 20)
            chosen = MID if mid_growth > cn_growth and mid_price20 > 0.0 else CN
            price_only = MID if mid_price20 > 0.0 else CN
            weights, parent = {chosen: 1.0}, {price_only: 1.0}
            row.update(cn_amount_growth=cn_growth, mid_amount_growth=mid_growth,
                       cn_return20=cn_price20, mid_return20=mid_price20,
                       selected=chosen, parent=price_only)
        elif kind == 'etf_family_breadth':
            positive = sum(compound(r, code, 20) > 0.0 for code in BREADTH)
            own_positive = compound(r, CN, 20) > 0.0
            chosen = CN if positive >= 4 else BOND
            parent_code = CN if own_positive else BOND
            weights, parent = {chosen: 1.0}, {parent_code: 1.0}
            row.update(positive_etf_series=int(positive), own_positive=bool(own_positive),
                       selected=chosen, parent=parent_code)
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
                                panel('observed_ref'), panel('turnover_amount_ref'), config['kind'])
    receipt['role'] = config['role']
    receipt['kind'] = config['kind']
    receipt['information_clock'] = 'T close observed prefix; original first vintage and exact opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared