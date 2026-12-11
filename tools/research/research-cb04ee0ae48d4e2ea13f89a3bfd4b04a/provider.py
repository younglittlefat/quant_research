"""AER247 retained T-close design; no candidate outcomes used."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual
CN, RED, TEN, US = '159919.SZ', '510880.SH', '511260.SH', '513500.SH'
SECTORS = ('512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
COMMODITIES = ('159980.SZ', '159981.SZ', '159985.SZ')
KINDS = ('balanced_virtual_drift', 'geographic_minvariance', 'sector_daytime_continuation',
         'commodity_conditional_portfolio_loss', 'bond_one_lot_heuristic')
SOURCE_CODES = {KINDS[0]: (CN, RED), KINDS[1]: (CN, US), KINDS[2]: SECTORS,
                KINDS[3]: (CN, *COMMODITIES), KINDS[4]: (CN, TEN)}
ROLES = {k: ('information', 'matched', 'fixed') for k in KINDS}
ROLES[KINDS[1]] += ('local',)
ROLES[KINDS[3]] += ('local',)
REQUIRED = {
 KINDS[0]: {'information': {CN:'holding', RED:'holding'}, 'matched': {CN:'holding', RED:'holding'}, 'fixed': {RED:'holding'}},
 KINDS[1]: {'information': {CN:'new_trade', US:'new_trade'}, 'matched': {CN:'holding', US:'holding'}, 'fixed': {US:'holding'}, 'local': {CN:'holding'}},
 KINDS[2]: {'information': {}, 'matched': {}, 'fixed': {c:'holding' for c in SECTORS}},
 KINDS[3]: {'information': {CN:'holding'}, 'matched': {CN:'holding'}, 'fixed': {CN:'holding', **{c:'holding' for c in COMMODITIES}}, 'local': {CN:'holding'}},
 KINDS[4]: {'information': {CN:'holding', TEN:'holding'}, 'matched': {CN:'holding', TEN:'holding'}, 'fixed': {TEN:'holding'}}
}
ZERO = 1e-12
TINY = 1e-28

def risk_cap(base, raw, cov):
    ceiling = max(0., float(base @ cov @ base))
    variance = max(0., float(raw @ cov @ raw))
    factor = min(1., np.sqrt(ceiling / variance)) if variance > TINY else 0.
    target = raw * factor
    require(np.isfinite(target).all() and target.min() >= -ZERO, 'invalid target')
    require(target.sum() <= 1. + 1e-10 and float(target @ cov @ target) <= ceiling + ZERO,
            'full44 Base risk/maxgross cap broken')
    return target, float(factor), ceiling

def minvar_cn(cov):
    den = float(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    return .5 if den <= TINY else float(np.clip((cov[1, 1] - cov[0, 1]) / den, .2, .8))

def portfolio_loss(cn, commodities, conditional):
    cn = np.asarray(cn, float)
    commodities = np.asarray(commodities, float)
    p = .8 * cn[:, None] + .2 * commodities
    mask = cn < 0 if conditional else np.ones(len(cn), dtype=bool)
    return np.mean(np.minimum(p[mask], 0.) ** 2, axis=0)

def lot_adjust(continuous, q, cov, ceiling):
    """Conservative feasible one-lot branch; not global integer optimization."""
    u = np.asarray(continuous, float).copy()
    if not 0. < u[1] < q or q > 1. or q*q*cov[1, 1] > ceiling:
        return u, False
    a, b, c = float(cov[0, 0]), float(2*q*cov[0, 1]), float(q*q*cov[1, 1] - ceiling)
    if a <= TINY:
        upper = -c/b if b > TINY else np.inf
    else:
        discriminant = b*b - 4*a*c
        require(discriminant >= -TINY, 'infeasible lot quadratic')
        upper = (-b + np.sqrt(max(0., discriminant))) / (2*a)
    x = max(0., min(float(u[0]), 1.-q, float(upper)))
    result = np.array([x, q])
    require(result.sum() <= 1.+1e-10 and float(result @ cov @ result) <= ceiling+ZERO,
            'one-lot heuristic leaves risk/gross bound')
    return result, True

def quote_panels(quote):
    q = quote.copy()
    q.trade_date = pd.to_datetime(q.trade_date)
    return {name: q.pivot(index='trade_date', columns='ts_code', values=column).sort_index()
            for name, column in [('eligible', 'eligible'), ('open', 'raw_open'), ('close', 'raw_close')]}

def generate(base, returns, observed, kind, role='information', panels=None):
    require(kind in KINDS and role in ROLES[kind], 'unknown kind/role')
    panels = panels or {}
    out = base * 0.
    columns = list(base.columns)
    idx = {c: columns.index(c) for c in SOURCE_CODES[kind]}
    origin = None
    drift = np.array([.5, .5])
    pending_init = False
    selection = ()
    pending_selection = False
    rows = []
    for position, date in enumerate(base.index):
        b = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        needed = set(SOURCE_CODES[kind]) | set(base.columns[b > 0])
        mask = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False).astype(bool)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and mask.all().all()
        eligible = panels['eligible'].reindex(index=[date], columns=list(SOURCE_CODES[kind])).fillna(False).astype(bool)
        ready = ready and bool(eligible.iloc[0].all())
        reason = 'risk_observation_or_formation_eligibility'
        reset = origin is not None and (position-origin) % 20 == 0
        row = {'formation_date':date, 'kind':kind, 'role':role, 'base_gross':float(b.sum()),
               'risk_ready':False, 'base_fallback':True, 'selected':'fallback',
               'scheduled_reset':reset, 'origin_position':origin}
        if kind == KINDS[0] and origin is not None:
            pair = returns.reindex(index=[date], columns=[CN, RED]).iloc[0].to_numpy(float)
            pair_seen = observed.reindex(index=[date], columns=[CN, RED]).fillna(False).iloc[0].all()
            pair_valid = bool(pair_seen) and np.isfinite(pair).all() and (pair > -1.).all()
            if not pair_valid or (reset and not ready):
                pending_init = True
            if ready and (pending_init or reset):
                drift = np.array([.5, .5]); pending_init = False
                row['state_action'] = 'reinitialize' if not reset else 'scheduled_half'
            elif pair_valid and not pending_init:
                drift = drift*(1.+pair); drift /= drift.sum()
                row['state_action'] = 'observed_return_drift'
            else:
                row['state_action'] = 'preserved_pending_reinitialize'
        if ready and kind == KINDS[2]:
            rr = risk[list(SECTORS)]
            std = rr.std(ddof=1).to_numpy(float)
            opens = panels['open'].reindex(index=risk.index, columns=list(SECTORS)).to_numpy(float)
            closes = panels['close'].reindex(index=risk.index, columns=list(SECTORS)).to_numpy(float)
            ready = np.isfinite(std).all() and (std > TINY).all() and np.isfinite(opens).all() and np.isfinite(closes).all() and (opens > 0).all() and (closes > 0).all() and (rr.to_numpy() > -1.).all()
            reason = 'invalid_sector_std_or_raw_price'
            if not ready and reset: pending_selection = True
        if ready and kind == KINDS[3]:
            bad = risk[CN] < 0
            row['market_bad_days'] = int(bad.sum())
            ready = int(bad.sum()) >= 12
            reason = 'fewer_than12_market_bad_days'
        if not ready:
            if kind == KINDS[2] and reset: pending_selection = True
            out.loc[date] = b
            row.update(fallback_reason=reason, pending_init=pending_init, pending_selection=pending_selection,
                       preserved_selection=str(selection), internal_cn_weight=float(drift[0]))
            rows.append(row); continue
        if origin is None:
            origin = position
            row['origin_position'] = origin
            if kind == KINDS[0]:
                drift = np.array([.5, .5]); pending_init = False; row['state_action'] = 'first_half'
        cov = risk.cov().to_numpy(float)
        raw = b * 0.
        row.update(risk_ready=True, base_fallback=False)
        if kind == KINDS[0]:
            share = float(drift[0]) if role == 'information' else .5 if role == 'matched' else 0.
            raw[idx[CN]], raw[idx[RED]] = share, 1.-share
            row.update(selected='drift' if role=='information' else 'daily_half' if role=='matched' else 'red',
                       internal_cn_weight=share)
        elif kind == KINDS[1]:
            sub = risk[[CN, US]].cov().to_numpy(float)
            share = minvar_cn(sub) if role=='information' else .5 if role=='matched' else 0. if role=='fixed' else 1.
            raw[idx[CN]], raw[idx[US]] = share, 1.-share
            row.update(selected=role, internal_cn_weight=share,
                       pair_covariance=float(sub[0, 1]), pair_variance_cn=float(sub[0, 0]), pair_variance_us=float(sub[1, 1]))
        elif kind == KINDS[2]:
            if role=='fixed':
                selection=tuple(SECTORS)
            elif not selection or reset or pending_selection:
                score=np.mean(np.log(closes/opens), axis=0)/std if role=='information' else np.mean(np.log1p(rr.to_numpy(float)), axis=0)/std
                selection=tuple(sorted(SECTORS, key=lambda c:(-float(score[SECTORS.index(c)]),c))[:2])
                row['scores']=str(dict(zip(SECTORS, map(float, score))))
            pending_selection=False
            for code in selection: raw[idx[code]]=1./len(selection)
            row.update(selected='|'.join(selection), selection_updated=bool(reset or position==origin or 'scores' in row))
        elif kind == KINDS[3]:
            values=portfolio_loss(risk[CN].to_numpy(float), risk[list(COMMODITIES)].to_numpy(float), role=='information')
            code=sorted(COMMODITIES, key=lambda c:(float(values[COMMODITIES.index(c)]), c))[0]
            raw[idx[CN]] = 1. if role=='local' else .8
            if role=='fixed':
                for c in COMMODITIES: raw[idx[c]]=.2/3.
            elif role!='local': raw[idx[code]]=.2
            row.update(selected='cn' if role=='local' else 'equal' if role=='fixed' else code,
                       portfolio_loss_values=str(dict(zip(COMMODITIES,map(float,values)))))
        else:
            raw[idx[CN]], raw[idx[TEN]] = (0.,1.) if role=='fixed' else (.2,.8)
        target, factor, ceiling = risk_cap(b, raw, cov)
        if kind==KINDS[4]:
            q=1.10*(100.*float(panels['close'].loc[date,TEN])+5.+.0002*100.*float(panels['close'].loc[date,TEN]))/50000.
            changed=False
            if role=='information':
                sub=cov[np.ix_([idx[CN],idx[TEN]],[idx[CN],idx[TEN]])]
                adjusted,changed=lot_adjust(target[[idx[CN],idx[TEN]]],q,sub,ceiling)
                target[idx[CN]],target[idx[TEN]]=adjusted
            row.update(selected='lot_adjust' if changed else 'continuous' if role!='fixed' else 'ten',
                       one_lot_nominal_buffer=q, adjusted=changed)
        require(np.isfinite(target).all() and target.min()>=-ZERO and target.sum()<=1.+1e-10 and float(target@cov@target)<=ceiling+ZERO,'final risk/gross residual failed')
        out.loc[date] = target
        row.update(risk_scale=factor, base_variance=ceiling, final_variance=float(target@cov@target),
                   target_gross=float(target.sum()), raw_gross=float(raw.sum()), pending_init=pending_init,
                   pending_selection=pending_selection)
        rows.append(row)
    return out, pd.DataFrame(rows)

def prepare(request):
    prepared = aer_actual.prepare(request)
    config = request['config']
    def panel(key):
        value = pd.read_parquet(verify_ref(config[key], request['workspace']))
        if 'trade_date' in value.columns:
            value.trade_date=pd.to_datetime(value.trade_date);value=value.set_index('trade_date')
        value.index=pd.to_datetime(value.index)
        return value
    quote=pd.read_parquet(verify_ref(config['quote_ref'], request['workspace']))
    targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),
                             config['kind'],config['role'],quote_panels(quote))
    ready=receipt.loc[receipt.risk_ready,'formation_date']
    require(len(ready)>0,'no common source-ready signal')
    participation=REQUIRED[config['kind']][config['role']]
    prepared.update(targets=targets,details={'decisions':prepared['sessions'],'receipt':receipt,
        'implementation':{'version':2,'signal_start':pd.Timestamp(ready.iloc[0]).date().isoformat(),
                          'required_instruments':list(participation),'participation':participation}})
    return prepared