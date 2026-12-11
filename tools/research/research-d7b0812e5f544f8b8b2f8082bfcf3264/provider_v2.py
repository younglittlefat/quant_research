"""AER239 prespecified T-close targets; current-vintage exposed historical research."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CN = '159919.SZ'
ALT = '510300.SH'
MID = '510500.SH'
BOND = '511260.SH'
GOLD = '518880.SH'
SECTORS = ('512480.SH', '512880.SH', '512800.SH',
           '512660.SH', '159928.SZ', '512170.SH')
CODES = (CN, ALT, MID, BOND, GOLD, *SECTORS)
REQUIRED = {
    'gold_breadth_defense': {
        'information': {CN: 'new_trade', GOLD: 'new_trade'},
        'matched': {CN: 'new_trade', **{c: 'new_trade' for c in SECTORS}},
    },
    'turnover_venue': {
        'information': {CN: 'new_trade', ALT: 'new_trade'},
        'matched': {CN: 'new_trade', ALT: 'new_trade'},
    },
    'sector_turnover_breadth': {
        'information': {CN: 'new_trade', BOND: 'new_trade'},
        'matched': {CN: 'holding'},
    },
    'gold_covariance_hedge': {
        'information': {CN: 'new_trade', GOLD: 'new_trade'},
        'matched': {CN: 'holding', GOLD: 'holding'},
    },
    'mid_style_leadership': {
        'information': {CN: 'new_trade', MID: 'new_trade'},
        'matched': {CN: 'holding'},
    },
}


def _cum_return(frame, code, count):
    return float(np.prod(1.0 + frame[code].tail(count).to_numpy(float)) - 1.0)


def quote_panels(quote):
    """Secondary turnover is CNY thousand, distinct from spread, depth and net flow."""
    data = quote.copy()
    for col in ('raw_high', 'raw_low', 'raw_pre_close', 'raw_amount'):
        require(np.isfinite(data[col]).all() and data[col].gt(0).all(), 'bad observed quote ' + col)
    data['range_ratio'] = (data['raw_high'] - data['raw_low']) / data['raw_pre_close']
    require(np.isfinite(data['range_ratio']).all() and data['range_ratio'].ge(0).all(),
            'invalid observed range')
    out = []
    for col in ('range_ratio', 'raw_amount'):
        x = data.pivot(index='trade_date', columns='ts_code', values=col)
        x.index = pd.to_datetime(x.index)
        out.append(x.sort_index())
    return tuple(out)


def generate(base, returns, observed, kind, ranges=None, amounts=None):
    """Return candidate/control targets; rows describe only information at formation."""
    outputs = {role: base * 0.0 for role in ('information', 'matched')}
    rows = []
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(CODES) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        a = None
        q = None
        if kind in ('turnover_venue', 'sector_turnover_breadth'):
            codes = (CN, ALT) if kind == 'turnover_venue' else SECTORS
            count = 63
            a = amounts.loc[:date, list(codes)].tail(count) if amounts is not None else None
            ready = ready and a is not None and len(a) == count and np.isfinite(a.to_numpy()).all()
        if kind == 'turnover_venue':
            q = ranges.loc[:date, [CN, ALT]].tail(20) if ranges is not None else None
            ready = ready and q is not None and len(q) == 20 and np.isfinite(q.to_numpy()).all()
        row = {'formation_date': date, 'risk_ready': bool(ready),
               'base_fallback': not ready, 'base_gross': gross}
        if not ready:
            for role in outputs:
                outputs[role].loc[date] = b
            rows.append(row)
            continue
        if kind == 'gold_breadth_defense':
            std = risk.loc[:, list(SECTORS)].std(axis=1, ddof=0)
            dispersed = float(std.tail(20).mean()) > float(std.iloc[:43].mean())
            sector20 = {c: _cum_return(risk, c, 20) for c in SECTORS}
            positive = sum(v > 0 for v in sector20.values())
            rank = sorted(SECTORS, key=lambda c: (-sector20[c], c))
            gold20, bond20 = (_cum_return(risk, c, 20) for c in (GOLD, BOND))
            if dispersed:
                if positive >= 4:
                    weights = {c: 1.0 / len(SECTORS) for c in SECTORS}
                    selected = 'sector_equal'
                else:
                    selected = GOLD if gold20 > 0 and gold20 > bond20 else BOND
                    weights = {selected: 1.0}
                parent = ({c: 1.0 / len(SECTORS) for c in SECTORS}
                          if positive >= 4 else {BOND: 1.0})
            else:
                weights = parent = {CN: 1.0}
                selected = CN
            row.update(dispersed=bool(dispersed), positive_sector_count=positive,
                       gold_return20=gold20, bond_return20=bond20,
                       selected=selected, parent='AER238-01')
        elif kind == 'turnover_venue':
            turnover_ratio = {c: float(a[c].tail(20).mean() / a[c].iloc[:43].mean()) for c in (CN, ALT)}
            selected = CN if turnover_ratio[CN] >= turnover_ratio[ALT] else ALT
            range20 = {c: float(q[c].mean()) for c in (CN, ALT)}
            old_selected = CN if range20[CN] <= range20[ALT] else ALT
            weights, parent = {selected: 1.0}, {old_selected: 1.0}
            row.update(cn_amount_ratio=turnover_ratio[CN], alt_amount_ratio=turnover_ratio[ALT],
                       cn_range20=range20[CN], alt_range20=range20[ALT],
                       selected=selected, parent=old_selected)
        elif kind == 'sector_turnover_breadth':
            ratios = {c: float(a[c].tail(20).mean() / a[c].iloc[:43].mean())
                      for c in SECTORS}
            down = sum(v < 1.0 for v in ratios.values())
            selected = BOND if down >= 4 else CN
            weights, parent = {selected: 1.0}, {CN: 1.0}
            row.update(sector_amount_down_count=down,
                       sector_amount_ratios=str(ratios), selected=selected, parent='fixed_cn')
        elif kind == 'gold_covariance_hedge':
            cov2 = float(risk[[CN, GOLD]].cov().loc[CN, GOLD])
            negative = cov2 < 0.0
            weights = {CN: 0.7, GOLD: 0.3} if negative else {CN: 1.0}
            parent = {CN: 0.7, GOLD: 0.3}
            row.update(cn_gold_covariance=cov2, negative_covariance=bool(negative),
                       selected='cn_gold_70_30' if negative else CN, parent='fixed_cn_gold_70_30')
        elif kind == 'mid_style_leadership':
            mid20, cn20 = (_cum_return(risk, c, 20) for c in (MID, CN))
            leading = mid20 > 0 and mid20 > cn20
            selected = MID if leading else CN
            weights, parent = {selected: 1.0}, {CN: 1.0}
            row.update(mid_return20=mid20, cn_return20=cn20, mid_leading=bool(leading),
                       selected=selected, parent='fixed_cn')
        else:
            raise ValueError(kind)
        cov = risk.cov().to_numpy()
        ceiling = max(0.0, float(b @ cov @ b))
        row['base_variance'] = ceiling
        for role, raw in (('information', weights), ('matched', parent)):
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

    quote = pd.read_parquet(verify_ref(config['quote_ref'], request['workspace']))
    ranges, amounts = quote_panels(quote)
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'),
                                panel('observed_ref'), config['kind'], ranges, amounts)
    receipt['role'] = config['role']
    receipt['kind'] = config['kind']
    receipt['information_clock'] = 'T close retained prefix; first vintage/opening depth uncertified'
    start = pd.Timestamp(receipt.loc[receipt.risk_ready, 'formation_date'].iloc[0]).date().isoformat()
    participation = REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets[config['role']], details={
        'decisions': prepared['sessions'], 'receipt': receipt,
        'implementation': {'version': 2, 'signal_start': start,
                           'required_instruments': list(participation),
                           'participation': participation}})
    return prepared