"""AER230 prespecified T-close ETF allocation mechanisms."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

MED = '512170.SH'
CON = '159928.SZ'
BOND = '511260.SH'
GOLD = '518880.SH'
METAL = '159980.SZ'  # Nonferrous-metal futures ETF; no claim about coal or CPI.
SHORT = '511010.SH'
CN = '159919.SZ'
DEF = '512660.SH'
CODES = (MED, CON, BOND, GOLD, METAL, SHORT, CN, DEF)
REQUIRED = {
    'healthcare_sovereign_mix': {
        'information': {MED: 'holding', BOND: 'holding'},
        'matched': {MED: 'holding', CON: 'holding'},
    },
    'metal_duration_drawdown': {
        'information': {METAL: 'new_trade', BOND: 'new_trade'},
        'matched': {GOLD: 'new_trade', BOND: 'new_trade'},
    },
    'duration_ladder': {
        'information': {SHORT: 'holding', BOND: 'holding'},
        'matched': {BOND: 'holding'},
    },
    'equity_cushion': {
        'information': {CN: 'new_trade'},
        'matched': {CN: 'holding'},
    },
    'defense_stress_substitution': {
        'information': {DEF: 'new_trade', CN: 'new_trade'},
        'matched': {BOND: 'new_trade', CN: 'new_trade'},
    },
}


def compound(frame, code, n=20):
    return float((1.0 + frame[code].tail(n)).prod() - 1.0)


def generate(base, returns, observed, kind):
    outputs = {role: base * 0.0 for role in ('information', 'matched')}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        r = risk.loc[:, list(CODES)]
        if kind == 'healthcare_sovereign_mix':
            weights = {MED: 0.1, BOND: 0.9}
            parent = {MED: 0.5, CON: 0.5}
            row.update(selected='medical_sovereign_half', parent='medical_consumption_half')
        elif kind == 'metal_duration_drawdown':
            metal20 = compound(r, METAL)
            bond20 = compound(r, BOND)
            active = bond20 < 0 and metal20 > 0
            weights = {METAL: 0.5, BOND: 0.5} if active else {BOND: 1.0}
            old_cov = float(r[[GOLD, BOND]].cov().loc[GOLD, BOND])
            parent = {GOLD: 0.5, BOND: 0.5} if old_cov < 0 else {BOND: 1.0}
            row.update(metal_return20=metal20, bond_return20=bond20,
                       bond_loss_metal_gain=bool(active), gold_bond_covariance63=old_cov,
                       selected='metal_bond_half' if active else BOND,
                       parent='gold_bond_half' if old_cov < 0 else BOND)
        elif kind == 'duration_ladder':
            weights = {SHORT: 0.5, BOND: 0.5}
            parent = {BOND: 1.0}
            row.update(selected='five_ten_year_ladder', parent=BOND)
        elif kind == 'equity_cushion':
            wealth = (1.0 + r[CN].tail(63)).cumprod()
            drawdown = float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)
            equity_share = float(np.clip(1.0 + drawdown / 0.15, 0.0, 1.0))
            weights = {CN: equity_share}
            parent = {CN: 0.5}
            row.update(equity_drawdown63=drawdown, equity_share=equity_share,
                       selected='drawdown_cushion', parent='fixed_half_stock_cash')
        elif kind == 'defense_stress_substitution':
            market20 = compound(r, CN)
            stressed = market20 < 0
            selected = DEF if stressed else CN
            parent_code = BOND if stressed else CN
            weights, parent = {selected: 1.0}, {parent_code: 1.0}
            row.update(market_return20=market20, stressed=bool(stressed),
                       selected=selected, parent=parent_code)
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
        frame.trade_date = pd.to_datetime(frame.trade_date)
        return frame.set_index('trade_date')

    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                                panel('observed_ref'), config['kind'])
    receipt['role'] = config['role']
    receipt['kind'] = config['kind']
    receipt['information_clock'] = 'T-close observed prefix; first vintage and exact opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared
