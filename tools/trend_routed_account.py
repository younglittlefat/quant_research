"""Migration-boundary account for the original iteration29 child-order routes.

The original routing functions remain the source of order decisions. Cash,
official corporate actions and fill guards are independently accounted here.
This module is not a lane admission or a permission to execute research.
"""
from types import SimpleNamespace
import math

import numpy as np
import pandas as pd

from trend_account import adjusted_shares, entitlement_shares, POSITION_COLUMNS

FILL_COLUMNS=['trade_date','formation_date','order_id','ts_code','side','session','requested_quantity',
    'fill_quantity','cancelled_quantity','unfilled_route_quantity','reference_price','execution_price',
    'fill_notional','cost','slippage_cost','reason','status']
ACTION_COLUMNS=['trade_date','ts_code','kind','position_adjustment','cash_paid','receivable_delta']


def _fee(notional):
    return max(5.,abs(notional)*.0003) if notional else 0.


def _guard(quote,side,reference,session='open'):
    opening_halt=bool(quote.get('opening_halt',False))
    if (bool(quote.get('full_session_halt',False)) or
            (opening_halt and session=='open') or
            (bool(quote.get('afternoon_halt',False)) and session=='close') or
            (bool(quote.get('valuation_only',False)) and not opening_halt)):
        return 'conservative_daily_bar_guard'
    if quote.volume_shares<=0 or quote.high==quote.low:
        return 'conservative_daily_bar_guard'
    observed_open=quote.get('observed_open',quote.open) if session!='open' else quote.open
    if abs(float(observed_open)/float(quote.pre_close)-1)>=.095:
        return 'conservative_daily_bar_guard'
    if side=='buy' and reference>=quote.up_limit-1e-9:
        return 'price_at_limit'
    if side=='sell' and reference<=quote.down_limit+1e-9:
        return 'price_at_limit'
    return None


class RouteCashBook:
    def __init__(self,quotes,events,initial_cash,cost):
        self.quotes=quotes.set_index(['trade_date','ts_code'])
        assert not self.quotes.index.duplicated().any()
        self.events=events;self.cash=float(initial_cash);self.cost=cost
        self.units={};self.entitlements={};self.fills=[];self.fill_rows=[];self.action_rows=[]
        self.session=None;self.date=None

    def begin(self,date,pending):
        self.date=date
        for event in self.events:
            symbol=event['symbol'];key=symbol+'_'+event['ex_date']
            if event['kind']=='split' and event['ex_date']==date:
                old=self.units.get(symbol,0);new=adjusted_shares(old,event)
                if new:self.units[symbol]=new
                else:self.units.pop(symbol,None)
                self.action_rows.append(dict(trade_date=date,ts_code=symbol,kind='split',
                    position_adjustment=new-old,cash_paid=0.,receivable_delta=0.))
                ratio=float(event['share_ratio'])
                for order in pending:
                    if order.symbol!=symbol:continue
                    order.requested_shares=adjusted_shares(order.requested_shares,event)
                    order.remaining_shares=adjusted_shares(order.remaining_shares,event)
                    order.cumulative_fill_shares=order.requested_shares-order.remaining_shares
                    for leg in order.legs:leg.remaining_shares=adjusted_shares(leg.remaining_shares,event)
                    order.requested_price/=ratio
                    order.requested_notional=order.requested_shares*order.requested_price
                    if order.price_level is not None:order.price_level/=ratio
            elif event['kind']=='cash_dividend':
                amount=self.entitlements.get(key,0.)
                if event['ex_date']==date:
                    self.action_rows.append(dict(trade_date=date,ts_code=symbol,kind='dividend_ex',
                        position_adjustment=0,cash_paid=0.,receivable_delta=amount))
                if event['pay_date']==date:
                    self.cash+=amount
                    self.action_rows.append(dict(trade_date=date,ts_code=symbol,kind='dividend_pay',
                        position_adjustment=0,cash_paid=amount,receivable_delta=-amount))

    def receivable(self,date):
        return sum(self.entitlements.get(e['symbol']+'_'+e['ex_date'],0.) for e in self.events
            if e['kind']=='cash_dividend' and e['ex_date']<=date<e['pay_date'])

    def record_entitlements(self,date):
        for event in self.events:
            if event['kind']=='cash_dividend' and event['record_date']==date:
                self.entitlements[event['symbol']+'_'+event['ex_date']]=entitlement_shares(
                    self.units.get(event['symbol'],0),event)*event['cash_per_share']

    def execute_orders(self,*,orders,date):
        assert date==self.date and self.session in ['open','intraday','close']
        for order in orders:
            symbol=order.symbol;side=order.action;sign=1 if side=='buy' else -1
            request=int(order.shares);reference=float(order.execution_price)
            assert request>0 and side in ['buy','sell'] and np.isfinite(reference) and reference>0
            quote=self.quotes.loc[(date,symbol)]
            assert bool(quote.source_admitted)
            reason=_guard(quote,side,reference,self.session);price=reference*(1+sign*5*self.cost/10000.)
            quantity=request
            if reason:quantity=0
            elif side=='buy':
                quantity=min(request,max(0,math.floor((self.cash-5)/(price*1.0003)/100)*100))//100*100
            else:
                quantity=min(request,self.units.get(symbol,0))
                if quantity!=self.units.get(symbol,0):quantity=quantity//100*100
            if quantity<request and reason is None:reason='cash_position_or_lot_limited'
            value=sign*quantity*price;fee=_fee(value)
            self.cash-=value+fee
            new=self.units.get(symbol,0)+sign*quantity
            if new:self.units[symbol]=new
            else:self.units.pop(symbol,None)
            assert self.cash>=-1e-8 and new>=0
            self.fills.append(SimpleNamespace(executed_shares=quantity,price=price,notional=abs(value),fee=fee,
                status='filled' if quantity==request else 'partial_or_deferred',reason=reason or 'filled'))
            self.fill_rows.append(dict(trade_date=date,formation_date=order.formation_date,order_id=order.order_id,
                ts_code=symbol,side=side,session=self.session,requested_quantity=sign*request,fill_quantity=sign*quantity,
                cancelled_quantity=0,unfilled_route_quantity=sign*(request-quantity),
                reference_price=reference,execution_price=price,fill_notional=value,cost=fee,
                slippage_cost=quantity*abs(price-reference),reason=reason or 'filled',
                status='filled' if quantity==request else 'partial_or_deferred'))


def replay(quotes,events,dates,weights,context,item_id,*,cost=1.,delay=1,initial_cash=100000.,control_routes=None):
    from scripts.research.trend_following import trend_iter29_execution_routing_engine as native
    assert cost in [1.,2.] and delay in [1,2] and initial_cash>0
    calendar=pd.DatetimeIndex(pd.to_datetime(dates));assert calendar.is_monotonic_increasing and calendar.is_unique
    quotes=quotes.copy();quotes.trade_date=pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')
    assert set(weights.index)<=set(calendar) and set(weights.columns)==set(context['symbols'])
    assert np.isfinite(weights.to_numpy()).all() and (weights>=0).all().all() and weights.sum(axis=1).le(1+1e-10).all()
    book=RouteCashBook(quotes,events,initial_cash,cost)
    pending=[];all_orders=[];route_rows=[];native_trades=[];daily=[];positions=[];ordinal=0
    executions={calendar[calendar.get_loc(d)+delay]:d for d in weights.index if calendar.get_loc(d)+delay<len(calendar)}
    original_trade_order=native._trade_order
    def trade_order(order,shares,price,session):
        return SimpleNamespace(symbol=order.symbol,action=order.side,shares=shares,execution_price=price,
            formation_date=str(order.formation_date.date()),order_id=order.order_id)
    native._trade_order=trade_order
    try:
        for date in calendar:
            day=str(date.date());previous=dict(book.units);before=book.cash
            book.begin(day,pending)
            source=book.quotes.loc[day]
            open_nav=book.cash+book.receivable(day)+sum(q*float(source.loc[s,'open']) for s,q in book.units.items())
            if date in executions:
                formation=executions[date]
                for order in pending:
                    native._append_terminal_row(native_trades,order,trade_date=date,status='superseded',reason='new_formation')
                pending.clear()
                for symbol in context['symbols']:
                    weight=float(weights.loc[formation,symbol]);current=book.units.get(symbol,0)
                    if weight==0 and current==0:continue
                    price=float(source.loc[symbol,'open']);assert np.isfinite(price) and price>0
                    target=math.floor(weight*open_nav/price/100)*100+(current%100 if weight>0 else 0)
                    delta=target-current
                    if not delta or (abs(delta)*price<1000 and target!=0):continue
                    ordinal+=1
                    order=native._build_order(item_id,formation=formation,execution_date=date,symbol=symbol,
                        side='buy' if delta>0 else 'sell',shares=abs(delta),reference_price=price,
                        context=context,calendar=calendar,control_routes=control_routes,ordinal=ordinal)
                    if delay==2:
                        for leg in order.legs:
                            index=calendar.get_loc(leg.due_date)+1
                            leg.due_date=calendar[index] if index<len(calendar) else pd.Timestamp.max
                    order.route_audit_index=len(route_rows)
                    route_rows.append(dict(item_id=item_id,formation_date=formation,initial_execution_date=date,
                        order_id=order.order_id,ts_code=symbol,side=order.side,requested_shares=abs(delta),
                        requested_notional=abs(delta)*price,open_nav=open_nav,target_shares=target,current_shares=current,
                        target_weight=weight,planned_route_label=order.route_label,actual_route_label=order.route_label,
                        fallback_used=order.fallback_used,decision_value=order.decision_value,threshold_value=order.threshold_value,
                        price_level=order.price_level,is_permutation_control=control_routes is not None))
                    pending.append(order);all_orders.append(order)
            fill_start=len(book.fill_rows)
            for session in ['open','intraday','close']:
                book.session=session
                native._execute_session(item_id=item_id,date=date,session=session,pending=pending,portfolio=book,
                    context=context,calendar=calendar,trade_rows=native_trades,route_rows=route_rows)
            book.record_entitlements(day)
            due=book.receivable(day)
            market_value=sum(q*float(source.loc[s,'close']) for s,q in book.units.items())
            nav=book.cash+market_value+due
            fills=book.fill_rows[fill_start:]
            adjustments={s:sum(r['position_adjustment'] for r in book.action_rows if r['trade_date']==day and r['ts_code']==s)
                for s in set(previous)|set(book.units)}
            for symbol in sorted(set(previous)|set(book.units)|{r['ts_code'] for r in fills}):
                positions.append(dict(trade_date=day,ts_code=symbol,position_before=previous.get(symbol,0),
                    position_adjustment=adjustments.get(symbol,0),fill_quantity=sum(r['fill_quantity'] for r in fills if r['ts_code']==symbol),
                    position_after=book.units.get(symbol,0),close=float(source.loc[symbol,'close']),
                    market_value=book.units.get(symbol,0)*float(source.loc[symbol,'close'])))
            daily.append(dict(trade_date=day,cash_before=before,cash_after=book.cash,receivables=due,
                market_value=market_value,reported_nav=nav,nav=nav/initial_cash,position_count=len(book.units),
                signed_fill_notional=sum(r['fill_notional'] for r in fills),cost=sum(r['cost'] for r in fills),
                settlement_cashflow=sum(r['cash_paid'] for r in book.action_rows if r['trade_date']==day)))
        for order in pending:
            native._append_terminal_row(native_trades,order,trade_date=calendar[-1],status='expired',reason='sample_end')
    finally:
        native._trade_order=original_trade_order
    for order in all_orders:
        assert abs(order.requested_shares-order.cumulative_fill_shares-order.cancelled_shares-order.remaining_shares)<=1
    account=pd.DataFrame(daily)
    target=weights.rename_axis('formation_date').stack().rename('target_weight').reset_index()
    target.columns=['formation_date','ts_code','target_weight']
    tables=dict(daily_account=account,positions=pd.DataFrame(positions,columns=POSITION_COLUMNS),fills=pd.DataFrame(book.fill_rows,columns=FILL_COLUMNS),
        corporate_actions=pd.DataFrame(book.action_rows,columns=ACTION_COLUMNS),targets=target,route_audit=pd.DataFrame(route_rows),
        route_order_ledger=pd.DataFrame(native_trades),
        execution_contract=pd.DataFrame([dict(engine_version='trend_official_event_routing_v1',initial_cash=initial_cash,cost=cost,delay=delay,
            minimum_order_notional=1000.,original_item_id=item_id,source_clock_eligible=False)]),
        daily_equity=pd.DataFrame(dict(trade_date=pd.to_datetime(account.trade_date),equity=account.reported_nav,
            daily_return=account.reported_nav.pct_change().fillna(0.))))
    checked=audit(tables,quotes,events)
    return tables,checked


def audit(tables,quotes,events):
    """Rebuild holdings, entitlement, cash and NAV from persisted child fills."""
    account=tables['daily_account'];fills=tables['fills'];source=quotes.copy()
    source.trade_date=pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d');source=source.set_index(['trade_date','ts_code'])
    contract=tables['execution_contract'].iloc[0];cash=float(contract.initial_cash)
    units={};entitlements={};worst=0.;count=0
    assert not source.index.duplicated().any()
    for row in account.itertuples(index=False):
        day=row.trade_date;prior=dict(units);paid=0.
        assert abs(cash-row.cash_before)<1e-7
        for event in events:
            symbol=event['symbol'];key=symbol+'_'+event['ex_date']
            if event['kind']=='split' and event['ex_date']==day:
                units[symbol]=adjusted_shares(units.get(symbol,0),event)
            if event['kind']=='cash_dividend' and event['pay_date']==day:
                amount=entitlements.get(key,0.);cash+=amount;paid+=amount
        daily_fills=fills[fills.trade_date==day] if not fills.empty else fills
        last_session=-1
        for fill in daily_fills.itertuples(index=False):
            count+=1;session=['open','intraday','close'].index(fill.session)
            assert session>=last_session;last_session=session
            assert fill.formation_date<day and type(fill.fill_quantity) in [int,np.int64]
            quote=source.loc[(day,fill.ts_code)];assert bool(quote.source_admitted)
            side='buy' if fill.requested_quantity>0 else 'sell';sign=1 if side=='buy' else -1
            assert side==fill.side and fill.fill_quantity*sign>=0
            assert abs(fill.fill_quantity)<=abs(fill.requested_quantity)
            if fill.session in ['open','close']:
                reference=quote.get('observed_open',quote.open) if fill.session=='open' and bool(quote.get('opening_halt',False)) else quote[fill.session]
                assert abs(fill.reference_price-float(reference))<1e-10
            else:
                assert float(quote.low)-1e-10<=fill.reference_price<=float(quote.high)+1e-10
            price=fill.reference_price*(1+sign*5*float(contract.cost)/10000.)
            value=fill.fill_quantity*price;fee=_fee(value)
            assert abs(price-fill.execution_price)<1e-10 and abs(value-fill.fill_notional)<1e-7 and abs(fee-fill.cost)<1e-8
            guard=_guard(quote,side,fill.reference_price,fill.session)
            if guard:assert fill.fill_quantity==0
            elif side=='buy':
                if abs(fill.fill_quantity)+100<=abs(fill.requested_quantity):
                    next_notional=(fill.fill_quantity+100)*price
                    assert next_notional+_fee(next_notional)>cash-1e-8
            else:
                expected=min(abs(fill.requested_quantity),units.get(fill.ts_code,0))
                if expected!=units.get(fill.ts_code,0):expected=expected//100*100
                assert abs(fill.fill_quantity)==expected
            if fill.fill_quantity:
                assert guard is None
                if side=='buy':assert fill.fill_quantity%100==0
                elif abs(fill.fill_quantity)!=units.get(fill.ts_code,0):assert fill.fill_quantity%100==0
            cash-=value+fee;units[fill.ts_code]=units.get(fill.ts_code,0)+fill.fill_quantity
            assert cash>=-1e-7 and units[fill.ts_code]>=0
        for event in events:
            if event['kind']=='cash_dividend' and event['record_date']==day:
                entitlements[event['symbol']+'_'+event['ex_date']]=entitlement_shares(units.get(event['symbol'],0),event)*event['cash_per_share']
        due=sum(entitlements.get(e['symbol']+'_'+e['ex_date'],0.) for e in events
            if e['kind']=='cash_dividend' and e['ex_date']<=day<e['pay_date'])
        market_value=sum(q*float(source.loc[(day,s),'close']) for s,q in units.items() if q)
        worst=max(worst,abs(cash-row.cash_after),abs(due-row.receivables),abs(market_value-row.market_value),
            abs(cash+due+market_value-row.reported_nav),abs(paid-row.settlement_cashflow))
        persisted=tables['positions'];persisted=persisted[persisted.trade_date==day] if not persisted.empty else persisted
        actual={r.ts_code:int(r.position_after) for r in persisted.itertuples(index=False) if r.position_after}
        assert actual=={s:q for s,q in units.items() if q}
        for position in persisted.itertuples(index=False):
            assert position.position_before==prior.get(position.ts_code,0)
            assert position.position_before+position.position_adjustment+position.fill_quantity==position.position_after
        assert row.reported_nav>0
    assert worst<1e-6
    np.testing.assert_allclose(tables['daily_equity'].daily_return,account.reported_nav.pct_change().fillna(0.),rtol=0,atol=1e-12)
    return dict(status='passed',days=len(account),child_fill_attempts=count,max_cash_nav_error=worst,
        source_clock_eligible=False,boundary='Cash/share accounting audit; original route clock and daily-bar trigger limitations remain.')
