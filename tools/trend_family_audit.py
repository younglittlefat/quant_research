"""Independent persisted-book reconstruction for funded dynamic family mixtures."""
from fractions import Fraction
import json
import math

import numpy as np
import pandas as pd


def adjusted(quantity,event):
    exact=quantity*Fraction(str(event['share_ratio']))
    if event['rounding'] in ('ceil','ceiling_integer','ceiling_integer_after_decimal_multiplication'):
        return -(-exact.numerator//exact.denominator)
    if event['rounding'] in ('floor','floor_integer'):return exact.numerator//exact.denominator
    assert event['rounding']=='exact_integer' and exact.denominator==1
    return exact.numerator


def audit_family(tables,specs,*,flow_state=None):
    from web_api.research_platform.family_mix_execution.allocation import _build_state_aware_weight_frame
    contract=tables['execution_contract'].iloc[0];base=json.loads(contract.base_weights_json);policy=json.loads(contract.policy_json)
    delay=int(contract.delay);cost=float(contract.cost);dates=tables['daily_account'].trade_date.tolist()
    ids=[s['sleeve_id'] for s in specs];components={s['sleeve_id']:s['component_id'] for s in specs}
    groups={c:[sid for sid in ids if components[sid]==c] for c in base}
    quotes={};specmap={s['sleeve_id']:s for s in specs};cash={s['sleeve_id']:float(s['initial_cash']) for s in specs}
    unit_history={sid:{} for sid in ids};tags={sid:{} for sid in ids};due={sid:{} for sid in ids}
    units={sid:0 for sid in ids};fund_units={c:sum(cash[sid] for sid in group) for c,group in groups.items()}
    assert abs(sum(cash.values())-float(contract.initial_cash))<1e-8 and float(contract.initial_cash)==100000.
    assert all(abs(fund_units[c]-100000*base[c])<1e-8 for c in base)
    for spec in specs:
        frame=spec['quotes'].copy();frame.trade_date=pd.to_datetime(frame.trade_date).dt.strftime('%Y-%m-%d')
        quotes[spec['sleeve_id']]=frame.set_index('trade_date')
    account=tables['sleeve_accounts'].set_index(['trade_date','sleeve_id'])
    positions=tables['sleeve_positions'].set_index(['trade_date','sleeve_id'])
    assert len(account)==len(dates)*len(ids) and account.index.is_unique and positions.index.is_unique
    decisions={(r.formation_date,r.sleeve_id):r for r in tables['decisions'].itertuples()}
    assert set(decisions)=={(day,sid) for day in dates[:-1] for sid in ids}
    orders={(r.sleeve_id,r.order_id):r for r in tables['native_orders'].itertuples()}
    creation={};cancellations={};seen=set()
    for (day,sid),decision in decisions.items():
        for order in json.loads(decision.result_json)['native_order_changes']:
            key=(sid,order['order_id'])
            if key not in creation:
                creation[key]=order;assert order['formation_date']==day and order['due_index']==dates.index(day)+delay
                if not order['parent_trade_id']:
                    signal=specmap[sid]['signal_bars'];ratio=float(signal.loc[pd.Timestamp(day),'Close'])/float(quotes[sid].loc[day,'close'])
                    assert abs(order['unit_ratio']-ratio)<1e-12
            if order['status']=='cancelled_by_strategy':assert order['cancellation_date']==day;cancellations[key]=day
    assert set(orders)==set(creation)
    fills_by_day={d:f for d,f in tables['fills'].groupby('trade_date')} if len(tables['fills']) else {}
    transfers_by_day={d:f for d,f in tables['transfers'].groupby('trade_date')} if len(tables['transfers']) else {}
    unit_by_day={d:f for d,f in tables['fund_unit_events'].groupby('trade_date')} if len(tables['fund_unit_events']) else {}
    states=[];curves=[];expected_actions=[];max_error=0.
    def check(observed,expected,limit=1e-7):
        nonlocal max_error
        error=abs(float(observed)-float(expected));assert np.isfinite(error) and error<=limit,(observed,expected,error)
        max_error=max(max_error,error)
    def redistribute(sid,new_total):
        old=units[sid];assert old>0;cumulative=assigned=0
        for tag,n in list(tags[sid].items()):
            cumulative+=n;end=new_total*cumulative//old;tags[sid][tag]=end-assigned;assigned=end
        tags[sid]={tag:n for tag,n in tags[sid].items() if n};units[sid]=new_total
    for i,day in enumerate(dates):
        before_cash=cash.copy();before_units=units.copy();receivables={};settlement={sid:0. for sid in ids}
        seq={sid:0 for sid in ids};net_value={sid:0. for sid in ids};fees={sid:0. for sid in ids};transferred={sid:0. for sid in ids}
        q={sid:quotes[sid].loc[day] for sid in ids}
        for sid in ids:
            quote=q[sid];pre=bool(quote.get('pre_inception',False))
            if pre:
                assert day<str(pd.Timestamp(quote.listed_date).date()) and not units[sid]
                assert quote[['open','high','low','close','pre_close']].isna().all()
            for event in specmap[sid]['events']:
                if event['kind']=='split' and day==event['ex_date'] and i:
                    old=units[sid];new=adjusted(old,event)
                    if old:redistribute(sid,new)
                    expected_actions.append((day,sid,'split',old,new,new-old,0.,0.))
                elif event['kind']=='cash_dividend':
                    if day==event['ex_date']:
                        entitled=unit_history[sid].get(event['record_date'],0)
                        if event.get('entitlement_basis'):
                            basis=event['entitlement_basis'];entitled=adjusted(entitled,dict(share_ratio=basis['ratio'],rounding=basis['rounding']))
                        due[sid][event['ex_date']]=entitled*event['cash_per_share']
                        expected_actions.append((day,sid,'dividend_ex',0,0,0,0.,due[sid][event['ex_date']]))
                    if day==event['pay_date']:
                        amount=due[sid].get(event['ex_date'],0.);cash[sid]+=amount;settlement[sid]+=amount
                        expected_actions.append((day,sid,'dividend_pay',0,0,0,amount,-amount))
            receivables[sid]=sum(due[sid].get(e['ex_date'],0.) for e in specmap[sid]['events']
                if e['kind']=='cash_dividend' and e['ex_date']<=day<e['pay_date'])
        adjusted_units=units.copy()
        def nav(sid,field='open'):
            mv=0. if bool(q[sid].get('pre_inception',False)) else units[sid]*float(q[sid][field])
            return cash[sid]+receivables[sid]+mv
        opening={sid:nav(sid) for sid in ids};values={c:sum(opening[sid] for sid in group) for c,group in groups.items()}
        total=sum(values.values());weights=states[i-delay] if i>=delay else base
        requests={c:weights[c]*total-values[c] for c in groups}
        day_fills=list(fills_by_day.get(day,pd.DataFrame()).itertuples())
        family_sell=[r for r in day_fills if r.intent_kind=='family_withdrawal']
        family_buy=[r for r in day_fills if r.intent_kind=='family_reinvestment']
        native=[r for r in day_fills if r.intent_kind not in ('family_withdrawal','family_reinvestment')]
        def execute(fill,expected_request):
            sid=fill.sleeve_id;quote=q[sid];sign=1 if fill.side=='buy' else -1
            assert int(fill.sequence)==seq[sid];seq[sid]+=1
            assert int(fill.requested_quantity)==sign*expected_request
            op=0. if bool(quote.get('pre_inception',False)) else float(quote.open)
            price=op*(1+sign*.0005*cost);check(fill.open,op);check(fill.execution_price,price)
            allowed=expected_request;volume=float(quote.get('volume_shares',quote.get('volume',0.)))
            if (bool(quote.get('pre_inception',False)) or bool(quote.get('valuation_only',False)) or volume<=0
                    or quote.high==quote.low or abs(op/float(quote.pre_close)-1)>=.095
                    or ('up_limit' in quote and sign>0 and op>=quote.up_limit-1e-9)
                    or ('down_limit' in quote and sign<0 and op<=quote.down_limit+1e-9)):
                allowed=0
            if sign>0 and allowed:
                allowed=min(allowed,max(0,math.floor((cash[sid]-5)/(price*1.0003)/100))*100)
                if fill.intent_kind=='formation_adjusted_units_to_raw_lots' and any(e['kind']=='split' and fill.formation_date<e['ex_date']<=day for e in specmap[sid]['events']):allowed=0
            elif sign<0 and allowed!=units[sid]:allowed=allowed//100*100
            assert fill.fill_quantity==sign*allowed and fill.cancelled_quantity==sign*(expected_request-allowed)
            value=sign*allowed*price;fee=max(5.,abs(value)*.0003) if allowed else 0.
            check(fill.fill_notional,value);check(fill.cost,fee);check(fill.slippage_cost,allowed*abs(price-op))
            cash[sid]-=value+fee;net_value[sid]+=value;fees[sid]+=fee;assert cash[sid]>=-1e-7
            return allowed
        donors={sid:-requests[components[sid]]*opening[sid]/values[components[sid]] for sid in ids
            if i>=delay and requests[components[sid]] < -1e-8}
        assert {r.sleeve_id for r in family_sell}==set(donors) and len(family_sell)==len(donors)
        donations={}
        for fill in family_sell:
            sid=fill.sleeve_id;amount=donors[sid];check(fill.funding_amount,amount);check(fill.pre_funding_nav,opening[sid])
            assert fill.formation_date==dates[i-delay] and json.loads(fill.tags_before_json)==tags[sid]
            check(fill.cash_before,cash[sid]);request=min(units[sid],max(0,math.floor(units[sid]*amount/opening[sid]/100))*100)
            quantity=execute(fill,request)
            if quantity:redistribute(sid,units[sid]-quantity)
            check(fill.cash_after,cash[sid]);assert json.loads(fill.tags_after_json)==tags[sid]
            donations[sid]=min(amount,max(0.,cash[sid]))
        pool=sum(donations.values());wanted=sum(max(0.,v) for v in requests.values())
        destinations=[sid for sid in ids if requests[components[sid]]>1e-8] if i>=delay else []
        received={};remaining=pool
        for j,sid in enumerate(destinations):
            c=components[sid];amount=remaining if j==len(destinations)-1 else pool*requests[c]/wanted*opening[sid]/values[c]
            if amount:received[sid]=amount;remaining-=amount
        assert abs(remaining)<1e-7
        expected_moves=[(sid,-donations[sid]) for sid in ids if donations.get(sid,0.)]+[(sid,received[sid]) for sid in ids if received.get(sid,0.)]
        transfers={(r.sleeve_id,int(r.sequence)):r for r in transfers_by_day.get(day,pd.DataFrame()).itertuples()}
        unit_rows=list(unit_by_day.get(day,pd.DataFrame()).itertuples());assert len(transfers)==len(expected_moves)==len(unit_rows)
        for (sid,amount),event in zip(expected_moves,unit_rows):
            c=components[sid];assert event.sleeve_id==sid and event.component_id==c and event.sequence==seq[sid]
            transfer=transfers[(sid,seq[sid])];seq[sid]+=1
            check(event.amount,amount);check(transfer.amount,amount);check(transfer.cash_before,cash[sid])
            before=sum(nav(other) for other in groups[c]);check(event.fund_value_before,before);check(event.units_before,fund_units[c])
            price=before/fund_units[c];check(event.unit_price,price);fund_units[c]+=amount/price;check(event.units_after,fund_units[c])
            cash[sid]+=amount;transferred[sid]+=amount;check(transfer.cash_after,cash[sid]);assert cash[sid]>=-1e-7
        assert {r.sleeve_id for r in family_buy}==set(received) and len(family_buy)==len(received)
        for fill in family_buy:
            sid=fill.sleeve_id;amount=received[sid];check(fill.funding_amount,amount);check(fill.pre_funding_nav,opening[sid])
            assert fill.formation_date==dates[i-delay] and json.loads(fill.tags_before_json)==tags[sid]
            check(fill.cash_before,cash[sid]);request=max(0,math.floor(units[sid]*amount/opening[sid]/100))*100
            quantity=execute(fill,request)
            if quantity:redistribute(sid,units[sid]+quantity)
            check(fill.cash_after,cash[sid]);assert json.loads(fill.tags_after_json)==tags[sid]
        for fill in native:
            sid=fill.sleeve_id;key=(sid,fill.order_id);assert key in orders and key not in seen and key not in cancellations
            seen.add(key);order=orders[key];assert order.due_index==i and order.formation_date==fill.formation_date
            if order.parent_trade_id:request=units[sid] if order.parent_trade_id=='__entire_account_position__' else tags[sid].get(order.parent_trade_id,0)
            elif order.native_size<1:
                price=float(q[sid].open)*(1+.0005*cost);request=max(0,math.floor((cash[sid]*order.native_size-5)/(price*1.0003)/100))*100
            else:request=math.floor(order.native_size*order.unit_ratio/100)*100
            quantity=execute(fill,request)
            if quantity:
                if fill.side=='buy':tags[sid][order.order_id]=quantity;units[sid]+=quantity
                elif order.parent_trade_id=='__entire_account_position__':assert quantity==units[sid];units[sid]=0;tags[sid]={}
                else:tags[sid][order.parent_trade_id]-=quantity;units[sid]-=quantity
            tags[sid]={tag:n for tag,n in tags[sid].items() if n};assert sum(tags[sid].values())==units[sid]
            assert fill.status==order.status
        end_values={c:sum(nav(sid,'close') for sid in group) for c,group in groups.items()}
        curves.append({c:end_values[c]/fund_units[c] for c in groups})
        history=pd.DataFrame(curves,index=pd.to_datetime(dates[:i+1]))
        if policy['policy_type']=='relative_momentum_drawdown_switch':
            extra=history.copy();extra.loc[history.index[-1]+pd.Timedelta(days=1)]=history.iloc[-1]
            frame,_=_build_state_aware_weight_frame(extra,component_weights=base,allocation_policy=policy)
            state_weights=frame.iloc[-1].to_dict()
        else:
            assert flow_state is not None and bool(flow_state.loc[day,'source_admitted'])
            chosen=policy['risk_on_weights'] if bool(flow_state.loc[day,'state_raw']) else base
            state_weights={c:float(chosen[c])/sum(chosen.values()) for c in base}
        states.append(state_weights)
        for sid in ids:
            row=account.loc[(day,sid)];position=positions.loc[(day,sid)];unit_history[sid][day]=units[sid]
            expected=[before_cash[sid],net_value[sid],fees[sid],settlement[sid],transferred[sid],cash[sid],receivables[sid],nav(sid,'close')-cash[sid]-receivables[sid],nav(sid,'close')]
            names=['cash_before','signed_fill_notional','cost','settlement_cashflow','internal_transfer','cash_after','receivables','market_value','reported_nav']
            for key,value in zip(names,expected):check(row[key],value)
            assert position.position_before==before_units[sid] and position.position_adjustment==adjusted_units[sid]-before_units[sid]
            assert position.position_after==units[sid] and position.fill_quantity==units[sid]-adjusted_units[sid]
            assert json.loads(position.tags_json)==tags[sid];check(position.market_value,expected[-2])
            if (day,sid) in decisions:
                snapshot=json.loads(decisions[(day,sid)].portfolio_json)
                check(snapshot['cash'],cash[sid]);check(snapshot['total_value'],nav(sid,'close'));assert snapshot['shares']==units[sid] and snapshot['tags']==tags[sid]
        for row in tables['allocation'][tables['allocation'].trade_date.eq(day)].itertuples():
            c=row.component_id
            for observed,expected in [(row.requested_weight,weights[c]),(row.opening_value,values[c]),(row.opening_total,total),
                (row.requested_transfer,requests[c]),(row.actual_transfer,sum(transferred[sid] for sid in groups[c])),
                (row.closing_value,end_values[c]),(row.fund_units,fund_units[c]),(row.unit_nav,curves[-1][c]),
                (row.closing_total,sum(end_values.values())),(row.next_formed_weight,state_weights[c])]:check(observed,expected)
        aggregate=tables['daily_account'].iloc[i];check(aggregate.reported_nav,sum(end_values.values()));check(aggregate.internal_transfer,0.)
        for key in ['cash_before','cash_after','receivables','market_value','signed_fill_notional','cost','settlement_cashflow']:
            check(aggregate[key],tables['sleeve_accounts'].loc[tables['sleeve_accounts'].trade_date.eq(day),key].sum())
    assert seen=={key for key,order in orders.items() if order.due_index<len(dates) and key not in cancellations}
    actual=[(r.trade_date,r.sleeve_id,r.kind,r.quantity_before,r.quantity_after,r.position_adjustment,r.cash_paid,r.receivable_delta) for r in tables['corporate_actions'].itertuples()]
    assert sorted(actual)==sorted(expected_actions)
    np.testing.assert_allclose(tables['daily_equity'].daily_return,tables['daily_account'].reported_nav.pct_change().fillna(0.),rtol=0,atol=1e-12)
    return dict(status='passed',days=len(dates),sleeves=len(ids),native_orders=len(orders),cash_transfers=len(tables['transfers']),
        max_accounting_error=max_error,unitization_checked=True,original_dynamic_formula_checked=True,
        scope='Cash conservation, funded family intention/fills, native lifecycle, corporate entitlements and unitized original allocation comparisons.')
