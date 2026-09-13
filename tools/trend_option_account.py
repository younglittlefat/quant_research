"""Actual shared ETF/option cash account at the legacy migration boundary."""
from types import SimpleNamespace
import json
import math

import numpy as np
import pandas as pd

from trend_account import adjusted_shares,entitlement_shares,POSITION_COLUMNS
from trend_routed_account import RouteCashBook,FILL_COLUMNS,ACTION_COLUMNS,_guard
from trend_option_cash import OptionCashBook,OptionAccountBlocked


def replay(quotes,events,dates,weights,option_quotes,item_id,*,cost=1.,delay=1,initial_cash=100000.,
           symbol_order=None,option_selector=None):
    """ETF orders use execution open plus the last known option market value.

    Every cohort starts empty. The recovered option simulator's twenty-session
    schedule starts at that cohort's first close; <=10 calendar days to expiry
    triggers its original early roll. No prior cohort option position is copied.
    """
    if option_selector is None:
        from scripts.research.trend_following.trend_iter11_common_beta_convexity_crisis_alpha_replacement import select_option_structure
        option_selector=select_option_structure
    assert delay in [1,2] and cost in [1.,2.] and initial_cash>0
    calendar=pd.DatetimeIndex(pd.to_datetime(dates));assert calendar.is_monotonic_increasing and calendar.is_unique
    assert set(weights.index)<=set(calendar) and np.isfinite(weights.to_numpy()).all()
    assert weights.ge(0).all().all() and weights.sum(axis=1).le(1+1e-10).all()
    symbol_order=list(symbol_order or weights.columns);assert set(symbol_order)==set(weights.columns)
    quotes=quotes.copy();quotes.trade_date=pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')
    book=RouteCashBook(quotes,events,initial_cash,cost);option=OptionCashBook(book,option_quotes,cost=cost)
    source=option_quotes.copy();source.trade_date=pd.to_datetime(source.trade_date)
    by_date=dict(tuple(source.groupby('trade_date',sort=False)))
    executions={calendar[calendar.get_loc(d)+delay]:d for d in weights.index if calendar.get_loc(d)+delay<len(calendar)}
    pending={};daily=[];positions=[];decisions=[];selection=[];all_fills=[];ordinal=0
    def option_call(method,*args,**kwargs):
        try:return method(*args,**kwargs)
        except OptionAccountBlocked as exc:
            exc.partial_evidence=dict(trade_date=day,cash=book.cash,etf_positions=dict(book.units),
                option_positions=dict(option.positions),daily_account=list(daily),fills=list(all_fills),
                option_attempts=list(option.attempts),option_margin_events=list(option.margin_events))
            raise
    for number,date in enumerate(calendar):
        day=str(date.date());before=book.cash;previous=dict(book.units);previous_options=dict(option.positions)
        book.begin(day,[]);rows=book.quotes.loc[day]
        known_option_value=option.last_value
        open_nav=book.cash+book.receivable(day)+known_option_value+sum(q*float(rows.loc[s,'open']) for s,q in book.units.items())
        start=len(book.fill_rows)
        if date in executions:
            formation=executions[date];orders=[]
            for symbol in symbol_order:
                weight=float(weights.loc[formation,symbol]);current=book.units.get(symbol,0)
                if weight==0 and current==0:continue
                price=float(rows.loc[symbol,'open']);assert np.isfinite(price) and price>0
                target=math.floor(weight*open_nav/price/100)*100+(current%100 if weight>0 else 0)
                delta=target-current
                if not delta or (target!=0 and abs(delta)*price<1000):continue
                ordinal+=1
                order=SimpleNamespace(symbol=symbol,action='buy' if delta>0 else 'sell',shares=abs(delta),
                    execution_price=price,formation_date=str(formation.date()),order_id=f'etf-{ordinal}')
                orders.append(order)
                decisions.append(dict(formation_date=str(formation.date()),trade_date=day,ts_code=symbol,
                    open_nav=open_nav,known_option_value=known_option_value,target_weight=weight,
                    position_before=current,target_quantity=target,requested_quantity=delta,order_id=order.order_id))
            rank={s:n for n,s in enumerate(symbol_order)}
            book.session='open';book.execute_orders(orders=sorted(orders,key=lambda o:(o.action=='buy',rank[o.symbol])),date=day)
        for fill in book.fill_rows[start:]:all_fills.append({**fill,'asset_class':'etf','multiplier':1.})
        book.record_entitlements(day)
        etf_value=sum(q*float(rows.loc[s,'close']) for s,q in book.units.items())
        option_value=option_call(option.mark,date)
        nav_before_option=book.cash+book.receivable(day)+etf_value+option_value
        if date in pending:
            formation,legs=pending.pop(date);fill_start=len(option.fills)
            frame=by_date.get(date)
            underlying=float(frame.underlying_close.iloc[0]) if frame is not None and not frame.empty else float('nan')
            if not np.isfinite(underlying):raise OptionAccountBlocked(f'missing_underlying_close:{day}')
            option_call(option.roll,date,formation,legs,item_id,nav_before_option,underlying)
            for index,fill in enumerate(option.fills[fill_start:],start=fill_start):
                quantity=fill['quantity'];all_fills.append(dict(trade_date=day,formation_date=fill['formation_date'],
                    order_id=f'option-{index}',ts_code=fill['ts_code'],side='buy' if quantity>0 else 'sell',session='close',
                    requested_quantity=quantity,fill_quantity=quantity,cancelled_quantity=0,unfilled_route_quantity=0,
                    reference_price=fill['execution_price'],execution_price=fill['execution_price'],
                    fill_notional=fill['signed_premium'],cost=fill['fee'],slippage_cost=fill['slippage_cost'],
                    reason=fill['action']+'_'+fill['tranche'],status='filled',asset_class='option',multiplier=fill['multiplier']))
        option_value=option_call(option.mark,date,persist=True);due=book.receivable(day);nav=book.cash+due+etf_value+option_value
        current_fills=[f for f in all_fills if f['trade_date']==day]
        for symbol in sorted(set(previous)|set(book.units)):
            adjustments=sum(a['position_adjustment'] for a in book.action_rows if a['trade_date']==day and a['ts_code']==symbol)
            positions.append(dict(trade_date=day,ts_code=symbol,position_before=previous.get(symbol,0),position_adjustment=adjustments,
                fill_quantity=sum(f['fill_quantity'] for f in current_fills if f['ts_code']==symbol),position_after=book.units.get(symbol,0),
                close=float(rows.loc[symbol,'close']),market_value=book.units.get(symbol,0)*float(rows.loc[symbol,'close']),asset_class='etf',multiplier=1.))
        for symbol in sorted(set(previous_options)|set(option.positions)):
            row=option.row(date,symbol);price=row.close if np.isfinite(row.close) and row.close>0 else row.settle
            positions.append(dict(trade_date=day,ts_code=symbol,position_before=previous_options.get(symbol,0),position_adjustment=0,
                fill_quantity=sum(f['fill_quantity'] for f in current_fills if f['ts_code']==symbol),position_after=option.positions.get(symbol,0),
                close=float(price*row.per_unit),market_value=option.positions.get(symbol,0)*float(price*row.per_unit),asset_class='option',multiplier=float(row.per_unit)))
        daily.append(dict(trade_date=day,cash_before=before,cash_after=book.cash,receivables=due,market_value=etf_value+option_value,
            etf_market_value=etf_value,option_market_value=option_value,reported_nav=nav,nav=nav/initial_cash,
            signed_fill_notional=sum(f['fill_notional'] for f in current_fills),cost=sum(f['cost'] for f in current_fills),
            settlement_cashflow=sum(a['cash_paid'] for a in book.action_rows if a['trade_date']==day),position_count=len(book.units)+len(option.positions)))
        expiry=bool(option.positions and min((pd.Timestamp(option.row(date,s).maturity_date)-date).days for s in option.positions)<=10)
        offset=5 if item_id=='BCTRL_roll_delay5' else 0
        scheduled=number>=offset and (number-offset)%20==0
        if not pending and (scheduled or expiry):
            frame=by_date.get(date,pd.DataFrame());legs=[]
            if not frame.empty:
                legs=option_selector(item_id,date=date,frame=frame,underlying_close=float(frame.underlying_close.iloc[0]))
            expected=1 if item_id in ['I11-B01','BCTRL_call_mirror'] else 4 if item_id=='I11-B05' else 2
            complete=len(legs)==expected
            selection.append(dict(formation_date=day,scheduled=scheduled,expiry_triggered=expiry,complete=complete,
                selected_contracts=';'.join(leg.ts_code for leg in legs),selected_leg_count=len(legs),expected_leg_count=expected,
                legs_json=json.dumps([dict(ts_code=l.ts_code,side=l.side,tranche=l.tranche) for l in legs],sort_keys=True)))
            if (complete or option.positions) and number+delay<len(calendar):pending[calendar[number+delay]]=(date,legs)
    account=pd.DataFrame(daily)
    target=weights.rename_axis('formation_date').stack().rename('target_weight').reset_index();target.columns=['formation_date','ts_code','target_weight']
    tables=dict(daily_account=account,positions=pd.DataFrame(positions,columns=[*POSITION_COLUMNS,'asset_class','multiplier']),
        fills=pd.DataFrame(all_fills,columns=[*FILL_COLUMNS,'asset_class','multiplier']),
        corporate_actions=pd.DataFrame(book.action_rows,columns=ACTION_COLUMNS),targets=target,
        etf_order_intentions=pd.DataFrame(decisions),option_selections=pd.DataFrame(selection),
        option_fills=pd.DataFrame(option.fills),option_positions=pd.DataFrame(option.position_rows),
        option_attempts=pd.DataFrame(option.attempts),option_term_changes=pd.DataFrame(option.term_changes),option_margin_events=pd.DataFrame(option.margin_events),
        execution_contract=pd.DataFrame([dict(engine_version='trend_shared_etf_option_cash_v2',initial_cash=initial_cash,cost=cost,delay=delay,
            symbol_order=';'.join(symbol_order),original_item_id=item_id,option_fee=5.,option_slippage_bps=50.*cost,
            option_schedule='cohort_first_close_then_every20sessions_or_expiry_le10days',option_schedule_offset=5 if item_id=='BCTRL_roll_delay5' else 0,
            etf_open_nav_option_mark='last_completed_close')]),
        daily_equity=pd.DataFrame(dict(trade_date=pd.to_datetime(account.trade_date),equity=account.reported_nav,daily_return=account.reported_nav.pct_change().fillna(0.))))
    return tables,audit(tables,quotes,events,option_quotes)


def audit(tables,quotes,events,option_quotes):
    """Independently rebuild cash, positions, corporate claims and both NAV legs."""
    contract=tables['execution_contract'].iloc[0];cash=float(contract.initial_cash);units={};opts={};entitlements={}
    q=quotes.copy();q.trade_date=pd.to_datetime(q.trade_date).dt.strftime('%Y-%m-%d');q=q.set_index(['trade_date','ts_code'])
    oq=option_quotes.copy();oq.trade_date=pd.to_datetime(oq.trade_date).dt.strftime('%Y-%m-%d');oq=oq.set_index(['trade_date','ts_code'])
    fills=tables['fills'];positions=tables['positions'];previous_option_value=0.;worst=0.;checked_fills=0
    for daily in tables['daily_account'].itertuples(index=False):
        day=daily.trade_date;prior=dict(units);prior_opts=dict(opts);paid=0.
        assert abs(cash-daily.cash_before)<1e-7
        for event in events:
            symbol=event['symbol'];key=symbol+'_'+event['ex_date']
            if event['kind']=='split' and event['ex_date']==day:units[symbol]=adjusted_shares(units.get(symbol,0),event)
            if event['kind']=='cash_dividend' and event['pay_date']==day:
                amount=entitlements.get(key,0.);cash+=amount;paid+=amount
        due=sum(entitlements.get(e['symbol']+'_'+e['ex_date'],0.) for e in events if e['kind']=='cash_dividend' and e['ex_date']<=day<e['pay_date'])
        open_nav=cash+due+previous_option_value+sum(n*float(q.loc[(day,s),'open']) for s,n in units.items())
        if not tables['etf_order_intentions'].empty:
            for intent in tables['etf_order_intentions'].query('trade_date == @day').itertuples(index=False):
                current=units.get(intent.ts_code,0);price=float(q.loc[(day,intent.ts_code),'open'])
                target=math.floor(intent.target_weight*open_nav/price/100)*100+(current%100 if intent.target_weight>0 else 0)
                assert current==intent.position_before and target==intent.target_quantity and target-current==intent.requested_quantity
                assert abs(intent.open_nav-open_nav)<1e-7 and abs(intent.known_option_value-previous_option_value)<1e-7
        dayfills=fills[fills.trade_date.eq(day)];option_seen=False;fees=0.;notional=0.;option_start_cash=None
        for fill in dayfills.itertuples(index=False):
            checked_fills+=1;assert fill.formation_date<day and int(fill.fill_quantity)==fill.fill_quantity
            quantity=int(fill.fill_quantity);side=1 if fill.side=='buy' else -1
            if fill.asset_class=='etf':
                assert not option_seen and fill.session=='open';source=q.loc[(day,fill.ts_code)];assert bool(source.source_admitted)
                expected_price=float(source.open)*(1+side*.0005*contract.cost)
                assert abs(fill.execution_price-expected_price)<1e-12
                blocked=_guard(source,fill.side,float(source.open));request=abs(int(fill.requested_quantity))
                if blocked:maximum=0
                elif side==1:maximum=min(request,max(0,math.floor((cash-5)/(expected_price*1.0003)/100)*100))//100*100
                else:
                    maximum=min(request,units.get(fill.ts_code,0))
                    if maximum!=units.get(fill.ts_code,0):maximum=maximum//100*100
                assert quantity==side*maximum
                value=quantity*expected_price;fee=max(5.,abs(value)*.0003) if quantity else 0.
                units[fill.ts_code]=units.get(fill.ts_code,0)+quantity
                assert units[fill.ts_code]>=0
            else:
                if option_start_cash is None:option_start_cash=cash
                option_seen=True;assert fill.asset_class=='option' and fill.session=='close'
                raw_index=int(fill.order_id.removeprefix('option-'));raw_fill=tables['option_fills'].iloc[raw_index]
                assert abs(raw_fill.cash_before-cash)<1e-7
                source=oq.loc[(day,fill.ts_code)];assert bool(source.source_admitted) and source.close>0 and source.vol>0
                assert fill.execution_price==source.close and fill.multiplier==source.per_unit and abs(quantity)<=source.vol
                value=quantity*source.close*source.per_unit;fee=abs(quantity)*(5+source.close*source.per_unit*.005*contract.cost)
                opts[fill.ts_code]=opts.get(fill.ts_code,0)+quantity
            assert abs(fill.fill_notional-value)<1e-7 and abs(fill.cost-fee)<1e-7
            cash-=value+fee;fees+=fee;notional+=value;assert cash>=-1e-7
        if option_start_cash is None:option_start_cash=cash
        for event in events:
            if event['kind']=='cash_dividend' and event['record_date']==day:
                entitlements[event['symbol']+'_'+event['ex_date']]=entitlement_shares(units.get(event['symbol'],0),event)*event['cash_per_share']
        etf_value=sum(n*float(q.loc[(day,s),'close']) for s,n in units.items())
        old_option_value=0.
        for s,n in prior_opts.items():
            if n:
                source=oq.loc[(day,s)];mark=source.close if np.isfinite(source.close) and source.close>0 else source.settle
                old_option_value+=n*source.per_unit*mark
        before_option_nav=option_start_cash+due+etf_value+old_option_value
        raw=tables['option_fills'];attempts=tables['option_attempts']
        if not attempts.empty:
            available=option_start_cash
            dayraw=raw[raw.trade_date.eq(day)] if not raw.empty else raw
            if not dayraw.empty:
                closed=dayraw[dayraw.action.eq('close')];available-=float(closed.signed_premium.sum()+closed.fee.sum())
            for attempt in attempts[attempts.trade_date.eq(day)].itertuples(index=False):
                if attempt.tranche=='roll':continue
                assert abs(attempt.cash_before-available)<1e-7 and abs(attempt.nav_before_trade-before_option_nav)<1e-7
                if not dayraw.empty:
                    opened=dayraw[dayraw.action.eq('open')&dayraw.tranche.eq(attempt.tranche)]
                    available-=float(opened.signed_premium.sum()+opened.fee.sum())
        option_value=0.
        for s,n in opts.items():
            if not n:continue
            source=oq.loc[(day,s)];mark=source.close if np.isfinite(source.close) and source.close>0 else source.settle
            assert np.isfinite(mark) and mark>0;option_value+=n*source.per_unit*mark
        nav=cash+due+etf_value+option_value
        for name,value in [('cash_after',cash),('reported_nav',nav),('receivables',due),('market_value',etf_value+option_value),
                           ('etf_market_value',etf_value),('option_market_value',option_value),('settlement_cashflow',paid),('cost',fees),('signed_fill_notional',notional)]:
            residual=abs(float(getattr(daily,name))-value);worst=max(worst,residual);assert residual<1e-6,(day,name,residual)
        for pos in positions[positions.trade_date.eq(day)].itertuples(index=False):
            holding=units if pos.asset_class=='etf' else opts;old=prior if pos.asset_class=='etf' else prior_opts
            assert pos.position_before==old.get(pos.ts_code,0) and pos.position_after==holding.get(pos.ts_code,0)
            delta=int(dayfills[dayfills.ts_code.eq(pos.ts_code)].fill_quantity.sum())
            assert pos.fill_quantity==delta and pos.position_after==pos.position_before+pos.position_adjustment+delta
            assert abs(pos.market_value-pos.position_after*pos.close)<1e-7
        assert abs(positions.loc[positions.trade_date.eq(day),'market_value'].sum()-etf_value-option_value)<1e-6
        previous_option_value=option_value
    expected=tables['daily_account'].reported_nav.pct_change().fillna(0.).to_numpy()
    np.testing.assert_allclose(tables['daily_equity'].daily_return,expected,rtol=0,atol=1e-12)
    from trend_review import attribute
    attribution,_=attribute(tables)
    option_checked=audit_option_execution(tables,option_quotes)
    return dict(rebuilt_sessions=len(tables['daily_account']),checked_fills=checked_fills,max_abs_cash_nav_residual=worst,
        max_abs_attribution_residual=attribution['max_daily_nav_attribution_error'],initial_cash=float(contract.initial_cash),
        option_execution=option_checked,
        boundary='Cash, positions, NAV, option structure quantities and margin requirements independently rebuilt. Source admission and native signal parity remain separate.')


def audit_option_execution(tables,option_quotes):
    contract=tables['execution_contract'].iloc[0];quotes=option_quotes.copy()
    quotes.trade_date=pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d');quotes=quotes.set_index(['trade_date','ts_code'])
    raw=tables['option_fills'];combined=tables['fills'];combined=combined[combined.asset_class.eq('option')]
    assert len(raw)==len(combined)
    attempts=tables['option_attempts'];selections=tables['option_selections'].set_index('formation_date')
    margin=tables['option_margin_events'];margin_by_index={} if margin.empty else {int(r.fill_index):r for r in margin.itertuples(index=False)}
    used_margins=set();groups=0
    if not raw.empty:
        for index,fill in raw.iterrows():
            other=combined[combined.order_id.eq(f'option-{index}')];assert len(other)==1;other=other.iloc[0]
            assert fill.quantity==other.fill_quantity and fill.trade_date==other.trade_date and fill.ts_code==other.ts_code
            assert abs(fill.signed_premium-other.fill_notional)<1e-9 and abs(fill.fee-other.cost)<1e-9
            assert abs(fill.cash_before-fill.signed_premium-fill.fee-fill.cash_after)<1e-7
        for key,group in raw.groupby(['trade_date','formation_date','action','tranche'],sort=False):
            day,formation,action,tranche=key;groups+=1;start=int(group.index.min());cash=float(group.iloc[0].cash_before)
            assert group.index.tolist()==list(range(start,start+len(group)))
            for before,after in zip(group.iloc[:-1].cash_after,group.iloc[1:].cash_before):assert abs(before-after)<1e-7
            short=group[group.quantity.lt(0)] if action=='open' else group[group.quantity.gt(0)]
            required=sum(abs(r.quantity)*float(quotes.loc[(day,r.ts_code),'opening_margin']) for r in short.itertuples(index=False))
            if not short.empty:
                assert start in margin_by_index;event=margin_by_index[start];used_margins.add(start)
                assert abs(event.temporarily_required_margin-required)<1e-7 and abs(event.cash_before-cash)<1e-7
                assert cash+1e-8>=required
            if action=='open':
                assert group.quantity.abs().nunique()==1;quantity=int(group.quantity.abs().iloc[0])
                rows=[(r,quotes.loc[(day,r.ts_code)]) for r in group.itertuples(index=False)]
                if not short.empty:
                    assert len(rows)==2
                    long_row=next(q for r,q in rows if r.quantity>0);short_row=next(q for r,q in rows if r.quantity<0)
                    assert long_row.call_put==short_row.call_put=='P' and long_row.per_unit==short_row.per_unit
                    assert pd.Timestamp(long_row.maturity_date)==pd.Timestamp(short_row.maturity_date) and long_row.exercise_price>short_row.exercise_price
                    long_cash=sum(r.signed_premium+r.fee for r,q in rows if r.quantity>0)
                    needed=max(float(group.signed_premium.sum()+group.fee.sum()),long_cash+required+float(short.fee.sum()))
                    assert abs(event.required_entry_cash-needed)<1e-7 and cash+1e-8>=needed
                assert not attempts.empty
                attempted=attempts[(attempts.trade_date==day)&(attempts.formation_date==formation)&(attempts.tranche==tranche)]
                assert len(attempted)==1 and attempted.iloc[0].filled_quantity==quantity
    assert used_margins==set(margin_by_index)
    checked_attempts=0
    if not attempts.empty:
        for attempt in attempts.itertuples(index=False):
            if attempt.tranche=='roll':continue
            checked_attempts+=1;day=attempt.trade_date;formation=attempt.formation_date
            selected=json.loads(selections.loc[formation,'legs_json']);legs=[l for l in selected if l['tranche']==attempt.tranche]
            paired=[(l,quotes.loc[(day,l['ts_code'])]) for l in legs]
            debit=sum(l['side']*q.close*q.per_unit for l,q in paired)
            budget=attempt.nav_before_trade*.01/(2 if len({l['tranche'] for l in selected})==2 else 1)
            assert abs(debit-attempt.unit_debit)<1e-7 and abs(budget-attempt.premium_budget)<1e-7
            requested=max(0,math.floor(budget/debit)) if debit>0 else 0
            if contract.original_item_id=='I11-B04':
                requested=max(0,math.floor(.20*attempt.nav_before_trade/(paired[0][1].underlying_close*paired[0][1].per_unit)))
                if debit>0:requested=min(requested,math.floor(budget/debit))
                expected=0
            else:
                long=[q for l,q in paired if l['side']==1];short=[q for l,q in paired if l['side']==-1]
                valid=(len(paired)==len(long)==1) or (len(paired)==2 and len(long)==len(short)==1 and long[0].call_put==short[0].call_put=='P'
                    and pd.Timestamp(long[0].maturity_date)==pd.Timestamp(short[0].maturity_date) and long[0].per_unit==short[0].per_unit and long[0].exercise_price>short[0].exercise_price)
                if not valid or debit<=0:expected=0
                else:
                    def fee(q):return 5.+q.close*q.per_unit*.005*contract.cost
                    net=debit+sum(fee(q) for l,q in paired)
                    gross=sum(q.close*q.per_unit+fee(q) for q in long)+sum(q.opening_margin+fee(q) for q in short)
                    expected=min(requested,max(0,math.floor((attempt.cash_before+1e-9)/max(net,gross))))
                expected=min(expected,math.floor(min(q.vol for l,q in paired)))
            assert requested==attempt.requested_quantity and expected==attempt.filled_quantity
    return dict(groups=groups,margin_events=len(margin_by_index),tranche_requests=checked_attempts)
