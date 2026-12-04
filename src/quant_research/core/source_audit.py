"""Independent source-to-ledger checks, separate from accounting identities."""
import math
from fractions import Fraction
import numpy as np
import pandas as pd
from .audit import _equal
from .experiment import EvidenceError


def cash_sources(result,market,cost_multiple=1., *, liquidity_mode='adv20_1pct',
                 slippage_bps=None, statutory_fixed=False):
    if liquidity_mode not in ('adv20_1pct', 'theoretical_treasury'):
        raise ValueError('unknown liquidity mode')
    if liquidity_mode == 'theoretical_treasury':
        for name in ('orders', 'positions', 'targets'):
            frame = result[name]
            if len(frame) and set(frame.ts_code) - {'511010.SH'}:
                raise EvidenceError('execution', 'theoretical treasury reference only supports 511010.SH')
    checks=[]
    p=result['positions']
    positions=p.set_index(['trade_date','ts_code']).position_after if len(p) else pd.Series(dtype=float)
    events={e['event_id']:e for e in market.actions}
    rows=result['corporate_actions']
    for r in rows.itertuples():
        event=events[r.event_id]
        q=positions.get((event['record_date'],event['ts_code']),0)
        if r.phase=='ex_entitlement':
            checks.append(_equal(r.cash,q*event['cash_per_share'],layer='corporate_action',reason='cash entitlement differs from native record quantity',event=r.event_id))
            checks.append(_equal(r.shares,math.floor(q*event['share_ratio']+1e-9),layer='corporate_action',reason='bonus shares differ from native record quantity',event=r.event_id,tolerance=0))
            if r.trade_date!=event['ex_date']: raise EvidenceError('timing','entitlement clock differs',event=r.event_id)
        elif r.phase in ['pay_close','weekend_pay_open']:
            checks.append(_equal(r.cash,q*event['cash_per_share'],layer='corporate_action',reason='cash payment differs from source',event=r.event_id))
            if r.trade_date!=event['pay_session']: raise EvidenceError('timing','payment clock differs',event=r.event_id)
    for r in result['orders'].itertuples():
        if not r.fill_quantity: continue
        quote=market.quote(r.trade_date,r.ts_code)
        opening=quote['open']
        stock=r.ts_code in market.stocks
        expected=opening
        if slippage_bps is not None:
            expected=opening*(1+math.copysign(slippage_bps/10000,r.fill_quantity))
            checks.append(_equal(r.raw_open_price, opening, layer='execution', reason='cash-security raw open differs'))
            checks.append(_equal(r.slippage_cny, abs(r.fill_quantity*(expected-opening)),
                                 layer='execution', reason='cash-security slippage attribution differs'))
            outside = (expected >= quote['up_limit']-1e-6 or expected <= quote['down_limit']+1e-6
                       if stock else abs(expected/quote['pre_close']-1) >= .095)
            if outside:
                raise EvidenceError('execution', 'modeled cash-security fill exceeds available price band')
        checks.append(_equal(r.execution_price,expected,layer='execution',reason='cash-security fill differs from source price and approved slippage'))
        n=abs(r.fill_quantity)*r.execution_price
        stamp=n*(.001 if r.trade_date<pd.Timestamp('2023-08-28') else .0005) if stock and r.fill_quantity<0 else 0.
        transfer=n*(.00002 if r.trade_date<pd.Timestamp('2022-04-29') else .00001) if stock else 0.
        fee = (max(5, n*.001*cost_multiple)+stamp+transfer if statutory_fixed
               else cost_multiple*(max(5,n*.001)+stamp+transfer))
        checks.append(_equal(r.fee_cny,fee,layer='execution',reason='cash-security fee differs from frozen contract'))
        capacity_notional = n if slippage_bps is None else abs(r.fill_quantity)*opening
        if liquidity_mode == 'adv20_1pct' and capacity_notional>quote['adv20']*.01+1e-5:
            raise EvidenceError('execution','fill exceeds native liquidity capacity')
    for r in result['tax_ledger'].itertuples():
        bought,sold=pd.Timestamp(r.acquired),pd.Timestamp(r.trade_date)
        expected=.2 if sold<=bought+pd.DateOffset(months=1) else .1 if sold<=bought+pd.DateOffset(years=1) else 0.
        checks.append(_equal(r.rate,expected,layer='tax',reason='FIFO tax calendar rate differs'))
        checks.append(_equal(r.tax_cny,r.quantity*r.taxable_per_share*expected,layer='tax',reason='lot tax cash differs'))
    capacity_scope = ('ADV capacity verified' if liquidity_mode == 'adv20_1pct' else
                      'theoretical Treasury reference: ADV capacity not imposed or verified')
    return {'status':'passed','checks':len(checks),'max_residual':max(checks,default=0.),
            'liquidity_mode':liquidity_mode,
            'scope':'native record entitlement, actual payment clocks, raw fills, fees, '+capacity_scope+' and lot tax arithmetic; FIFO boundary fixture separately verified'}


def etf_sources(result,dividends,splits,basis):
    p=result['holding_ledger']
    positions=p.set_index(['trade_date','ts_code']).shares if len(p) else pd.Series(dtype=float)
    split_by_id={e['event_id']:e for e in splits}
    cash_by_id={r['event_id']:r for r in dividends.to_dict('records')}
    checks=[]
    def converted(q,e):
        x=Fraction(str(e['ratio']))*int(q)
        rounding=e.get('rounding','exact_integer')
        if rounding in ('ceiling_integer','ceiling_integer_after_decimal_multiplication','ceil'): return math.ceil(x)
        if rounding in ('floor_integer','floor'): return math.floor(x)
        if x.denominator!=1: raise EvidenceError('corporate_action','undeclared decimal share action',event=e['event_id'])
        return int(x)
    for r in result['corporate_action_ledger'].itertuples():
        if r.phase=='split_pre_open':
            e=split_by_id[r.event_id]
            q=positions.get((pd.Timestamp(e['record_date']),e['ts_code']),0)
            checks.append(_equal(r.shares_delta,converted(q,e)-q,layer='corporate_action',reason='ETF issuer ratio differs from credited shares',event=e['event_id'],tolerance=0))
        elif r.event_id in cash_by_id:
            e=cash_by_id[r.event_id]
            q=positions.get((pd.Timestamp(e['record_date']),e['ts_code']),0)
            if e['event_id'] in basis: q=converted(q,basis[e['event_id']])
            checks.append(_equal(r.entitlement_cny,q*float(e['cash_per_share']),layer='corporate_action',reason='ETF dividend differs from native source and record quantity',event=e['event_id']))
    return {'status':'passed','checks':len(checks),'max_residual':max(checks,default=0.),'scope':'issuer declared share conversion and cash per recorded share; source authenticity inherited with captured file hashes'}
