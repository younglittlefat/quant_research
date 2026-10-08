"""Independent source-to-ledger checks, separate from accounting identities."""
import math
from fractions import Fraction
import numpy as np
import pandas as pd
from .audit import _equal
from .experiment import EvidenceError


def cash_sources(result,market,cost_multiple=1., *, liquidity_mode='adv20_1pct'):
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
    exchanges={e.event_id:e for e in getattr(market,'share_exchanges',())}
    rows=result['corporate_actions']
    for r in rows.itertuples():
        if r.phase in ('share_exchange_out','share_exchange_in'):
            if r.event_id not in exchanges:
                raise EvidenceError('corporate_action','unknown native exchange ledger event')
            continue
        event=events[r.event_id]
        q=positions.get((event['record_date'],event['ts_code']),0)
        if r.phase=='ex_entitlement':
            checks.append(_equal(r.cash,q*event['cash_per_share'],layer='corporate_action',reason='cash entitlement differs from native record quantity',event=r.event_id))
            checks.append(_equal(r.shares,math.floor(q*event['share_ratio']+1e-9),layer='corporate_action',reason='bonus shares differ from native record quantity',event=r.event_id,tolerance=0))
            if r.trade_date!=event['ex_date']: raise EvidenceError('timing','entitlement clock differs',event=r.event_id)
        elif r.phase in ['pay_close','weekend_pay_open']:
            checks.append(_equal(r.cash,q*event['cash_per_share'],layer='corporate_action',reason='cash payment differs from source',event=r.event_id))
            if r.trade_date!=event['pay_session']: raise EvidenceError('timing','payment clock differs',event=r.event_id)
    if exchanges:
        exchange_rows=rows[rows.phase.isin(['share_exchange_out','share_exchange_in'])] if len(rows) else rows
        for (identity,index),pair in exchange_rows.groupby(['event_id','lot_index']) if len(exchange_rows) else []:
            event=exchanges[identity]
            if len(pair)!=2 or set(pair.phase)!={'share_exchange_out','share_exchange_in'}:
                raise EvidenceError('corporate_action','native exchange must have one paired lot transfer')
            out=pair[pair.phase.eq('share_exchange_out')].iloc[0]
            incoming=pair[pair.phase.eq('share_exchange_in')].iloc[0]
            if (out.ts_code!=event.old_code or incoming.ts_code!=event.new_code or out.shares>=0 or
                    out.trade_date!=event.release_date or incoming.trade_date!=event.release_date or
                    out.acquired!=incoming.acquired or incoming.available!=max(out.available,event.release_date) or
                    set(pair.source_sha256)!={event.source_sha256} or set(pair.tax_model)!={event.tax_model}):
                raise EvidenceError('corporate_action','native exchange source/clock/lot inheritance differs')
            exact=-int(out.shares)*Fraction(event.ratio)
            if exact.denominator!=1:
                raise EvidenceError('corporate_action','native exchange undeclared fractional allocation')
            checks.append(_equal(incoming.shares,int(exact),layer='corporate_action',reason='native exchange raw ratio differs',tolerance=0))
            checks.append(_equal(pair.cash,np.zeros(len(pair)),layer='cash',reason='native exchange must not settle cash'))
            checks.append(_equal(incoming.transferred_book_value_cny,-out.shares*event.last_old_price,layer='valuation',reason='native exchange transfer value differs'))
            checks.append(_equal(pair.transferred_book_value_cny.sum(),0.,layer='attribution',reason='native exchange internal value not conserved'))
            checks.append(_equal(pair.taxable_total_cny.sum(),0.,layer='tax',reason='native exchange total modeled taxable basis not conserved'))
        if len(rows):
            adjustments=rows[rows.phase.isin(['ex_entitlement','share_exchange_out','share_exchange_in'])].groupby(['trade_date','ts_code']).shares.sum()
            expected=pd.Series([adjustments.get((r.trade_date,r.ts_code),0) for r in p.itertuples()])
            checks.append(_equal(p.position_adjustment,expected,layer='corporate_action',reason='native adjustments differ from source ledger',tolerance=0))
        for event in exchanges.values():
            held=p[p.ts_code.eq(event.old_code)&p.trade_date.ge(event.release_date)]
            checks.append(_equal(held.position_after,np.zeros(len(held)),layer='corporate_action',reason='native old rights survive model release',tolerance=0))
    for r in result['orders'].itertuples():
        if not r.fill_quantity: continue
        quote=market.quote(r.trade_date,r.ts_code)
        checks.append(_equal(r.execution_price,quote['open'],layer='execution',reason='cash-security fill differs from source open'))
        n=abs(r.fill_quantity)*r.execution_price
        stock=r.ts_code in market.stocks
        stamp=n*(.001 if r.trade_date<pd.Timestamp('2023-08-28') else .0005) if stock and r.fill_quantity<0 else 0.
        transfer=n*(.00002 if r.trade_date<pd.Timestamp('2022-04-29') else .00001) if stock else 0.
        checks.append(_equal(r.fee_cny,cost_multiple*(max(5,n*.001)+stamp+transfer),layer='execution',reason='cash-security fee differs from frozen contract'))
        if liquidity_mode == 'adv20_1pct' and n>quote['adv20']*.01+1e-5:
            raise EvidenceError('execution','fill exceeds native liquidity capacity')
    for r in result['tax_ledger'].itertuples():
        bought,sold=pd.Timestamp(r.acquired),pd.Timestamp(r.trade_date)
        expected=.2 if sold<=bought+pd.DateOffset(months=1) else .1 if sold<=bought+pd.DateOffset(years=1) else 0.
        checks.append(_equal(r.rate,expected,layer='tax',reason='FIFO tax calendar rate differs'))
        checks.append(_equal(r.tax_cny,r.quantity*r.taxable_per_share*expected,layer='tax',reason='lot tax cash differs'))
    capacity_scope = ('ADV capacity verified' if liquidity_mode == 'adv20_1pct' else
                      'theoretical Treasury reference: ADV capacity not imposed or verified')
    report={'status':'passed','checks':len(checks),'max_residual':max(checks,default=0.),
            'liquidity_mode':liquidity_mode,
            'scope':'native record entitlement, actual payment clocks, raw fills, fees, '+capacity_scope+' and lot tax arithmetic; FIFO boundary fixture separately verified'}
    if exchanges:
        report['share_exchange_tax_qualification']='explicit research inheritance model; tax-authority continuity and old-dividend treatment not certified'
    return report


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
