"""Draft exact frozen FIRE numeric functions; no production adoption."""
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import math
import numpy as np
import pandas as pd

STAGE_VERSION = 1
h = SimpleNamespace(residual=lambda a,b:float(np.max(np.abs(np.asarray(a)-np.asarray(b)),initial=0.)))

def clean(v):
    if isinstance(v,dict): return {str(k):clean(z) for k,z in v.items()}
    if isinstance(v,(list,tuple,np.ndarray,pd.Index)): return [clean(z) for z in v]
    if isinstance(v,(datetime,pd.Timestamp,Path)): return str(v)
    if isinstance(v,np.generic): return clean(v.item())
    if v is pd.NA or v is pd.NaT: return None
    if isinstance(v,float) and not math.isfinite(v): return None
    return v

def source_fp(f):
    header=json.dumps([(str(c),str(d)) for c,d in zip(f.columns,f.dtypes)],ensure_ascii=False).encode()
    return dict(rows=len(f),columns=list(f),dtypes={c:str(d) for c,d in f.dtypes.items()},
        ordered_all_column_pandas_hash_sha256=hashlib.sha256(header+pd.util.hash_pandas_object(f,index=True).values.tobytes()).hexdigest())

def fees(identity,orders,stocks):
    out=[]
    for z in orders[orders.fill_quantity.ne(0)].itertuples():
        n=abs(z.fill_quantity)*z.execution_price;stock=z.ts_code in stocks;day=pd.Timestamp(z.trade_date)
        out.append(identity['cost']*(max(5,n*.001)+
            (n*(.00002 if day<pd.Timestamp('2022-04-29') else .00001) if stock else 0)+
            (n*(.001 if day<pd.Timestamp('2023-08-28') else .0005) if stock and z.fill_quantity<0 else 0)))
    return out

def account_numbers(t,identity,sessions,market,q):
    d=t['daily_equity'];p=t['positions'];od=t['orders'];fills=od[od.fill_quantity.ne(0)]
    tx=t['tax_ledger'];ac=t['accounting'];actions=t['corporate_actions'];stocks=set(market['stocks'])
    # Local numeric view only: preserve the saved empty table and its descriptor.
    tax_columns=['trade_date','ts_code','acquired','quantity','taxable_per_share','rate','tax_cny']
    if len(tx)==0 and list(tx.columns)==[]:
        tx=pd.DataFrame({k:pd.Series(dtype=('datetime64[ns]' if k in ('trade_date','acquired') else 'object' if k=='ts_code' else 'float64')) for k in tax_columns})
    else:
        assert set(tax_columns)<=set(tx.columns),'Nonempty or unsupported tax ledger schema'
    assert identity['initial_cash']==1_000_000
    assert d.trade_date.dt.strftime('%Y-%m-%d').tolist()==sessions
    assert d.trade_date.is_monotonic_increasing and not d.trade_date.duplicated().any()
    n=len(d);daily=p.groupby('trade_date').pnl_contribution_cny.sum().reindex(d.trade_date,fill_value=0).to_numpy()
    errors=dict(NAV=h.residual(d.nav_cny,d.cash_cny+d.receivable_cny+d.market_value_cny),
        wealth=h.residual(d.total_wealth_cny,d.nav_cny+d.withdrawal_cny.cumsum()),
        cash=h.residual(ac.cash_after,ac.cash_before-ac.signed_fill_notional-ac.cost+ac.settlement_cashflow+ac.external_cashflow),
        reported_NAV=h.residual(ac.reported_nav,d.nav_cny),
        quantity=h.residual(p.position_after,p.position_before+p.fill_quantity+p.position_adjustment),
        position_value=h.residual(p.market_value,p.position_after*p.valuation_price),
        tax_product=h.residual(tx.tax_cny,tx.quantity*tx.taxable_per_share*tx.rate),
        cost=abs(float(d.cost_cny.sum()-od.fee_cny.sum()-tx.tax_cny.sum())),
        contribution_NAV=h.residual(daily,d.nav_cny.diff().fillna(d.nav_cny.iloc[0]-1e6).to_numpy()+d.withdrawal_cny.to_numpy()),
        dated_fee=h.residual(fills.fee_cny,fees(identity,od,stocks)),
        tax_vs_orders=abs(float(tx.tax_cny.sum()-od.dividend_tax_cny.sum())))
    rates=[.2 if z.trade_date<=z.acquired+pd.DateOffset(months=1) else .1 if z.trade_date<=z.acquired+pd.DateOffset(years=1) else 0 for z in tx.itertuples()]
    errors['FIFO_rate']=h.residual(tx.rate,rates);assert all(math.isfinite(z) and z<1e-6 for z in errors.values()),errors
    events={e['event_id']:e for e in market['actions']};eventrows=[]
    for z in actions.itertuples():
        e=events[z.event_id];assert z.trade_date==pd.Timestamp(e['ex_date' if z.phase=='ex_entitlement' else 'pay_session'])
        record=p[p.ts_code.eq(z.ts_code)&p.trade_date.le(pd.Timestamp(e['record_date']))].sort_values('trade_date')
        eventrows.append(dict(saved=z._asdict(),source=e,last_record_quantity=0 if record.empty else float(record.position_after.iloc[-1]),
            last_quantity_date=None if record.empty else record.trade_date.iloc[-1]))
    paid=actions[actions.phase.isin(['pay_close','weekend_pay_open'])]
    curve=(1+d.daily_return).cumprod();dd=curve/curve.cummax()-1;tr=int(dd.to_numpy().argmin());pk=int(curve.iloc[:tr+1].to_numpy().argmax())
    recovery=d.loc[(np.arange(n)>tr)&curve.ge(curve.iloc[pk]),'trade_date']
    contribution=p.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
    posval=p.groupby(['trade_date','ts_code']).market_value.sum().unstack(fill_value=0).reindex(d.trade_date,fill_value=0)
    stock=sum(float(v) for c,v in contribution.items() if c in stocks)
    rights_codes=set(t['share_exchange_ledger'].rights_code) if len(t['share_exchange_ledger']) else set()
    right=sum(float(v) for c,v in contribution.items() if c in rights_codes)
    bonds=sum(float(v) for c,v in contribution.items() if c not in stocks and c not in rights_codes)
    slices=lambda freq:{str(k):dict(return_value=float((1+z.daily_return).prod()-1),sessions=len(z),
        net_PNL=float(daily[d.trade_date.isin(z.trade_date)].sum())) for k,z in d.groupby(d.trade_date.dt.to_period(freq))}
    capacity=fills.fill_quantity.abs()*fills.execution_price/fills.adv20_cny
    return dict(identity=identity,sessions=n,first_session=sessions[0],last_session=sessions[-1],
        metrics=dict(total_return=float(curve.iloc[-1]-1),annual_return=float(curve.iloc[-1]**(252/n)-1),
            volatility=float(d.daily_return.std(ddof=1)*np.sqrt(252)),max_drawdown=float(dd.min())),
        end=dict(nav=float(d.nav_cny.iloc[-1]),cash=float(d.cash_cny.iloc[-1]),receivable=float(d.receivable_cny.iloc[-1]),wealth=float(d.total_wealth_cny.iloc[-1])),
        cash_mean=float((d.cash_cny/d.nav_cny).mean()),stock_mean=float(posval[[c for c in posval if c in stocks]].sum(axis=1).div(d.nav_cny.to_numpy()).mean()),
        fee=float(od.fee_cny.sum()),tax=float(tx.tax_cny.sum()),cost=float(d.cost_cny.sum()),paid=float(paid.cash.sum()),
        net_paid=float(paid.cash.sum()-tx.tax_cny.sum()),withdrawal=float(d.withdrawal_cny.sum()),unmet=float(d.unmet_withdrawal_cny.sum()),
        forced=int(d.forced_sale_count.sum()),reserve_breaches=int(d.reserve_breach.sum()),turnover=float(d.traded_cny.sum()),
        orders=len(od),fills=len(fills),status=od.status.value_counts().to_dict(),first_fill=None if fills.empty else fills.trade_date.min(),
        last_fill=None if fills.empty else fills.trade_date.max(),execution_dates=sorted(set(fills.trade_date)),
        partial=fills[fills.fill_quantity.ne(fills.requested_quantity)].to_dict('records'),odd_lots=fills[fills.fill_quantity.mod(100).ne(0)].to_dict('records'),
        capacity_max=None if fills.empty else float(capacity.max()),asset_net=contribution.to_dict(),stock_net=stock,noncash_right_net=right,bond_and_other_net=bonds,
        monthly=slices('M'),year_slices=slices('Y'),drawdown=dict(peak=d.trade_date.iloc[pk],trough=d.trade_date.iloc[tr],recovery=None if recovery.empty else recovery.iloc[0]),
        formation_receipt=t['formation_receipt'].to_dict('records'),frozen_targets=t['frozen_targets'].to_dict('records'),
        actual_target_frame=source_fp(t['frozen_targets']),actual_receipt_frame=source_fp(t['formation_receipt']),
        actions=eventrows,tax_rows=tx.to_dict('records'),end_positions=p[p.trade_date.eq(d.trade_date.iloc[-1])].to_dict('records'),
        bridges=errors,source_and_rights=quote_bridge(t,market,q))

def quote_bridge(t,market,q):
    """Read original marks causally from this complete account, never source-price carry."""
    cal=pd.DatetimeIndex(market['calendar']); di={d:i for i,d in enumerate(cal)}; ci={c:i for i,c in enumerate(market['codes'])}
    suspended={(pd.Timestamp(d),c) for d,c in market['suspensions']}; carry=[]; removed=[]; rights=[]; delisted_zero=[]
    pauses={c:pd.Timestamp(d) for c,d in market['pauses'].items()}
    delisted={c:pd.Timestamp(d) for c,d in market['delisted'].items()}
    sw=t['share_exchange_ledger']; positions=t['positions']; event=market['_saved_exchange_definition']
    assert {'trade_date','ts_code','position_before','position_after','valuation_price','market_value','stale_valuation'}<=set(positions),'UNKNOWN_STOP missing actual position mark/quantity fields'
    days=pd.DatetimeIndex(t['daily_equity'].trade_date)
    assert len(days) and days.is_monotonic_increasing and not days.has_duplicates and days.isin(cal).all(),'UNKNOWN_STOP actual account calendar'
    assert days.equals(cal[(cal>=days[0])&(cal<=days[-1])]),'UNKNOWN_STOP incomplete actual account daily calendar'
    assert not positions.duplicated(['trade_date','ts_code']).any(),'UNKNOWN_STOP duplicate actual account mark row'
    assert pd.DatetimeIndex(positions.trade_date).isin(days).all(),'UNKNOWN_STOP position outside actual account days'
    groups={pd.Timestamp(day):tuple(g.itertuples()) for day,g in positions.groupby('trade_date',sort=False)}
    last_marks={}; held={}; checked_mark_rows=0
    for z in t['orders'].itertuples():
        i,j=di[pd.Timestamp(z.trade_date)],ci[z.ts_code]
        for field,column in [('open','execution_price'),('adv20','adv20_cny')]:
            assert np.allclose(q[field][i,j],getattr(z,column),atol=1e-8,rtol=0,equal_nan=True)
        if z.fill_quantity:
            assert np.isfinite(q['open'][i,j]) and q['open'][i,j]>0 and q['volume'][i,j]>0
            assert q['adv20'][i,j]>0 and (pd.Timestamp(z.trade_date),z.ts_code) not in suspended
            if z.ts_code in market['stocks']:
                assert q['down_limit'][i,j]+1e-6<z.execution_price<q['up_limit'][i,j]-1e-6
    for day in days:
        daily_rows=groups.get(day,()); security_rows={z.ts_code:z for z in daily_rows if getattr(z,'instrument_type','security')!='noncash_right'}
        assert set(held)<=set(security_rows),'UNKNOWN_STOP missing daily row for actual prior held security'
        for z in daily_rows:
            i=di[pd.Timestamp(z.trade_date)]
            if getattr(z,'instrument_type','security')=='noncash_right':
                e=sw[sw.trade_date.eq(z.trade_date)&sw.rights_code.eq(z.ts_code)]; assert len(e)==1
                e=e.iloc[0]; assert abs(q['close'][i,ci[e.new_code]]-e.raw_new_close)<1e-8
                assert abs(z.position_after-e.rights_after)<1e-8 and abs(z.market_value-e.rights_market_value)<1e-6
                rights.append(z._asdict()); continue
            assert np.isfinite(z.position_before) and np.isfinite(z.position_after) and min(z.position_before,z.position_after)>=0,'UNKNOWN_STOP invalid actual security quantity'
            assert z.position_before==held.get(z.ts_code,0),'UNKNOWN_STOP actual prior account quantity ancestry differs'
            # Removed old security is a carrying mark, not an observed zero market quote.
            if z.ts_code==event['old_code'] and z.trade_date>=pd.Timestamp(event['effective_date']) and z.position_after==z.valuation_price==0:
                cap=sw[sw.phase.eq('capture')&sw.event_id.eq(event['event_id'])]
                assert len(cap)==1 and cap.iloc[0].protocol_sha==event['protocol_sha'] and cap.iloc[0].source_sha==event['source_sha']
                removed.append(z._asdict()); continue
            if z.position_after==0 and z.position_before==0: continue
            raw=q['close'][i,ci[z.ts_code]]; checked_mark_rows+=1
            assert isinstance(z.stale_valuation,(bool,np.bool_)) and z.stale_valuation==bool(z.position_after and not np.isfinite(raw)),'UNKNOWN_STOP original account stale flag differs'
            assert np.isfinite(z.valuation_price),'UNKNOWN_STOP nonfinite saved account mark'
            if np.isfinite(raw) and raw>0:
                assert abs(raw-z.valuation_price)<1e-8,'UNKNOWN_STOP observed positive original close differs'
            elif z.ts_code in delisted and day>=delisted[z.ts_code]:
                assert z.valuation_price==0.,'UNKNOWN_STOP original delisted mark is not zero'
                delisted_zero.append({'day':z.trade_date,'code':z.ts_code,'position_before':z.position_before,'position_after':z.position_after,'source_delisted_date':delisted[z.ts_code],'raw_close':raw,'price':z.valuation_price,'market_value':z.market_value,'prior_account_mark':last_marks.get(z.ts_code)})
            else:
                suspension=(day,z.ts_code) in suspended; pause=z.ts_code in pauses and day>=pauses[z.ts_code]
                assert suspension or pause,'UNKNOWN_STOP unexplained held quote gap; no original suspension or active pause'
                assert z.ts_code in last_marks,'UNKNOWN_STOP no actual earlier held account last_mark; source previous positive quote is insufficient'
                prior=last_marks[z.ts_code]
                assert prior['day']<day and prior['position_after']>0,'UNKNOWN_STOP account last_mark not an earlier held row'
                assert abs(prior['price']-z.valuation_price)<1e-8,'UNKNOWN_STOP actual prior account last_mark differs'
                carry.append({'day':z.trade_date,'code':z.ts_code,'quantity':z.position_after,'position_before':z.position_before,'position_after':z.position_after,'price':z.valuation_price,'raw_close':raw,'stale_valuation':z.stale_valuation,'original_suspension_day_code':suspension,'original_pause_active':pause,'original_pause_date':pauses.get(z.ts_code),'last_account_mark_date':prior['day'],'last_account_mark_price':prior['price'],'last_account_mark_position_after':prior['position_after'],'last_account_mark_actual_position_index':prior['position_index'],'source_previous_positive_used':False})
            # cash_account:284 updates only current positive quantity; zero after never overwrites/deletes.
            if z.position_after>0:last_marks[z.ts_code]={'day':day,'price':float(z.valuation_price),'position_after':z.position_after,'position_index':z.Index}
        held={code:z.position_after for code,z in security_rows.items() if z.position_after>0}
    for z in sw.itertuples():
        assert z.event_id==event['event_id'] and z.protocol_sha==event['protocol_sha'] and z.source_sha==event['source_sha']
        # Ledger numerator is TOTAL record quantity * original source ratio, not ratio itself.
        num=int(z.numerator); den=int(z.denominator)
        assert den==int(event['ratio_denominator']) and num==int(z.record_old_quantity)*int(event['ratio_numerator'])
        assert z.remainder==num%den and z.endpoint==event['endpoint']
        assert z.selected_integer_units==(num//den if z.endpoint=='floor' else (num+den-1)//den)
        assert abs(z.rights_after-z.rights_before-z.rights_adjustment)<1e-8
        assert abs(z.rights_market_value-z.rights_after*z.raw_new_close)<1e-6
        assert z.cash_delta==z.fee_cny==z.dividend_cny==0 and abs(z.noncash_transfer_net_cny)<1e-8
    return {'positive_stale_carry':carry,'removed_old_security_rows':removed,'noncash_right_positions':rights,
            'share_exchange_ledger':sw.to_dict('records'),'share_exchange_arithmetic_not_integer_broker_certification':True,
            'original_delisted_zero_mark_rows':delisted_zero,'actual_before_or_after_nonzero_mark_rows_checked':checked_mark_rows,
            'mark_ancestry_basis':'actual complete saved positions in account day order; last_marks updates only after>0',
            'source_previous_positive_quote_used_as_account_last_mark':False}

def fifo_tax(t,market):
    """Read original fills + record/ex lots. No financial replay or lot mutation on disk."""
    lots=defaultdict(list); records={}; entitlements=[]; expected=[]; daily=t['daily_equity']; orders=t['orders']; sw=t['share_exchange_ledger']
    active=[e for e in market['actions'] if daily.trade_date.iloc[0]<=pd.Timestamp(e['record_date'])<=daily.trade_date.iloc[-1]]
    positive_exchange=bool(len(sw) and sw.record_old_quantity.gt(0).any())
    if positive_exchange:
        return {'status':'unresolved_positive_exchange_requires_separate_ancestry_read','saved_tax_rows':t['tax_ledger'].to_dict('records'),
                'saved_exchange_rows':sw.to_dict('records'),'FIFO_certified':False,'pending_tax_lots_certified':False}
    calendar=pd.DatetimeIndex(market['calendar'])
    for day in daily.trade_date:
        for e in active:
            if pd.Timestamp(e['ex_date'])==day:
                book=records.get(e['event_id'],[]); record_q=sum(q for _,q in book)
                for lot,qty in book:
                    assert lot['quantity']==qty,'original record/ex unsupported-trading interval'
                    if e['ts_code'] in market['stocks']: lot['basis']+=e['cash_per_share']+e['taxable_bonus_per_share']
                shares=int(math.floor(record_q*e['share_ratio']+1e-9))
                if shares: lots[e['ts_code']].append({'quantity':shares,'acquired':day,'available':pd.Timestamp(e['share_available_date']),'basis':0.0})
                entitlements.append({'event_id':e['event_id'],'record_quantity':record_q,'cash':record_q*e['cash_per_share'],'shares':shares})
        for z in orders[orders.trade_date.eq(day)&orders.fill_quantity.ne(0)].itertuples():
            if z.fill_quantity>0:
                i=calendar.get_loc(day); assert i+1<len(calendar)
                lots[z.ts_code].append({'quantity':int(z.fill_quantity),'acquired':day,'available':calendar[i+1],'basis':0.0})
            else:
                remaining=int(-z.fill_quantity)
                for lot in sorted(lots[z.ts_code],key=lambda k:(k['acquired'],k['available'])):
                    if not remaining: break
                    if lot['available']>day or lot['quantity']==0: continue
                    used=min(remaining,lot['quantity']); rate=(.2 if day<=lot['acquired']+pd.DateOffset(months=1) else .1 if day<=lot['acquired']+pd.DateOffset(years=1) else 0) if z.ts_code in market['stocks'] else 0
                    due=used*lot['basis']*rate
                    if due or lot['basis']: expected.append({'trade_date':day,'ts_code':z.ts_code,'acquired':lot['acquired'],'quantity':used,'taxable_per_share':lot['basis'],'rate':rate,'tax_cny':due})
                    lot['quantity']-=used; remaining-=used
                assert remaining==0,'sale exceeds source-admitted available FIFO quantity'
        for e in active:
            if pd.Timestamp(e['record_date'])==day: records[e['event_id']]=[(lot,lot['quantity']) for lot in lots[e['ts_code']] if lot['quantity']]
        for z in t['positions'][t['positions'].trade_date.eq(day)].itertuples():
            assert sum(v['quantity'] for v in lots[z.ts_code])==z.position_after
    tax=t['tax_ledger']
    if len(tax)==0 and list(tax.columns)==[]:
        assert not expected,'Saved empty tax ledger contradicts independently reconstructed FIFO taxes'
    else:
        assert {'trade_date','ts_code','acquired','quantity','taxable_per_share','rate','tax_cny'}<=set(tax.columns),'Unsupported nonempty tax ledger schema'
    expected_frame=pd.DataFrame(expected,columns=list(tax.columns))
    pd.testing.assert_frame_equal(tax.reset_index(drop=True),expected_frame.reset_index(drop=True),check_exact=False,atol=1e-8,rtol=0,check_dtype=False)
    for e in entitlements:
        a=t['corporate_actions']; ex=a[a.event_id.eq(e['event_id'])&a.phase.eq('ex_entitlement')]
        if e['record_quantity']:
            assert len(ex)==1 and abs(ex.cash.iloc[0]-e['cash'])<1e-8 and ex.shares.iloc[0]==e['shares']
            src=next(z for z in active if z['event_id']==e['event_id'])
            paid=a[a.event_id.eq(e['event_id'])&a.phase.isin(['pay_close','weekend_pay_open'])]
            if e['cash'] == 0.0:
                # Core emits zero weekend/open payment, but omits zero same-session/close payment.
                expected_zero_pay = int(pd.Timestamp(src['pay_date']) < pd.Timestamp(src['pay_session']) and pd.Timestamp(src['pay_session']) <= daily.trade_date.iloc[-1])
                assert len(paid) == expected_zero_pay
                if expected_zero_pay:
                    assert paid.phase.iloc[0] == 'weekend_pay_open' and paid.cash.iloc[0] == 0.0 and paid.trade_date.iloc[0] == pd.Timestamp(src['pay_session'])
            elif pd.Timestamp(src['pay_session'])<=daily.trade_date.iloc[-1]:
                assert len(paid)==1 and abs(paid.cash.iloc[0]-e['cash'])<1e-8 and paid.trade_date.iloc[0]==pd.Timestamp(src['pay_session'])
    pending=[{'code':code,**v,'pending_tax_at_final_saved_day':v['quantity']*v['basis']*(.2 if daily.trade_date.iloc[-1]<=v['acquired']+pd.DateOffset(months=1) else .1 if daily.trade_date.iloc[-1]<=v['acquired']+pd.DateOffset(years=1) else 0)} for code,book in lots.items() for v in book if v['quantity']]
    return {'status':'numeric_FIFO_original_record_ex_sale_rows_exact','expected_tax_rows':expected,'entitlements':entitlements,
            'pending_ending_lots':pending,'pending_tax_is_unpaid_if_not_sold':True,'economic_or_scientific_certification':False}
