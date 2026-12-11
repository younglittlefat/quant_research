"""AER229 prespecified T-close allocation mechanisms on admitted ETF carriers."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

COM = '159980.SZ'
STEEL = '515210.SH'
COAL = '515220.SH'
BOND = '511260.SH'
SHORT = '511010.SH'
CN = '159919.SZ'
DIV = '510880.SH'
PROPERTY = '512200.SH'
BANK = '512800.SH'
SEMI = '512480.SH'
MEDICAL = '512170.SH'
CONSUMPTION = '159928.SZ'
CODES = (COM, STEEL, COAL, BOND, SHORT, CN, DIV, PROPERTY, BANK, SEMI, MEDICAL, CONSUMPTION)
REQUIRED = {
    'coal_output_capture': {
        'information': {COAL: 'new_trade', STEEL: 'new_trade'},
        'matched': {STEEL: 'new_trade', BOND: 'new_trade'},
    },
    'dividend_equity_carry': {
        'information': {DIV: 'new_trade', BOND: 'new_trade'},
        'matched': {SHORT: 'new_trade', BOND: 'new_trade'},
    },
    'property_bank_credit': {
        'information': {BANK: 'new_trade', BOND: 'new_trade'},
        'matched': {BANK: 'new_trade', BOND: 'new_trade'},
    },
    'rates_semiconductor': {
        'information': {SEMI: 'new_trade', BANK: 'new_trade'},
        'matched': {SEMI: 'new_trade', BANK: 'new_trade'},
    },
    'defensive_sector_pair': {
        'information': {MEDICAL: 'holding', CONSUMPTION: 'holding'},
        'matched': {CONSUMPTION: 'holding'},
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
        if kind == 'coal_output_capture':
            commodity = compound(r, COM)
            bond = compound(r, BOND)
            active = commodity > bond
            selected = COAL if active else STEEL
            parent_code = BOND if active else STEEL
            weights, parent = {selected: 1.0}, {parent_code: 1.0}
            row.update(commodity_return20=commodity, bond_return20=bond, active=bool(active),
                       selected=selected, parent=parent_code)
        elif kind == 'dividend_equity_carry':
            market = compound(r, CN)
            selected = BOND if market < 0 else DIV
            parent_code = BOND if market < 0 else SHORT
            weights, parent = {selected: 1.0}, {parent_code: 1.0}
            row.update(market_return20=market, selected=selected, parent=parent_code)
        elif kind == 'property_bank_credit':
            property_return = compound(r, PROPERTY)
            bank_return = compound(r, BANK)
            selected = BOND if property_return < 0 else BANK
            parent_code = BANK if bank_return > 0 else BOND
            weights, parent = {selected: 1.0}, {parent_code: 1.0}
            row.update(property_return20=property_return, bank_return20=bank_return,
                       selected=selected, parent=parent_code)
        elif kind == 'rates_semiconductor':
            bond_return = compound(r, BOND)
            semi_return = compound(r, SEMI)
            selected = BANK if bond_return < 0 else SEMI
            parent_code = SEMI if semi_return > 0 else BANK
            weights, parent = {selected: 1.0}, {parent_code: 1.0}
            row.update(bond_return20=bond_return, semi_return20=semi_return,
                       selected=selected, parent=parent_code)
        elif kind == 'defensive_sector_pair':
            weights = {MEDICAL: 0.5, CONSUMPTION: 0.5}
            parent = {CONSUMPTION: 1.0}
            row.update(selected='medical_consumption_equal', parent=CONSUMPTION)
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
    receipt['information_clock'] = 'T close observed prefix; first vintage and exact opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared