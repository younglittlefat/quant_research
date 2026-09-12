"""Actual currency transfers for the seven original dynamic family mixtures.

This migration boundary keeps native Strategy objects alive on funded sleeves.
Allocation weights are intentions; cash, lot and source constraints determine
the realized allocation. No weighted sum of independently funded returns is used.
"""
from math import floor,fsum
import json

import numpy as np
import pandas as pd

from trend_account import entitlement_shares
from trend_early_account import FundedBroker


def tags(broker):
    return {t.trade_id:int(t.size) for t in broker.trades}


def rescale_tags(broker,new_total,*,buy_price=None):
    """Allocate account-level integer changes proportionally in native tag order."""
    old_total=broker.position.size
    assert old_total>0 and new_total>=0
    cumulative=assigned=0
    for trade in broker.trades:
        old=trade.size;cumulative+=old
        endpoint=new_total*cumulative//old_total;trade.size=endpoint-assigned;assigned=endpoint
        if buy_price is not None and trade.size>old:
            trade.entry_price=(old*trade.entry_price+(trade.size-old)*buy_price)/trade.size
    broker.closed_trades.extend(t for t in broker.trades if not t.size)
    broker.trades=[t for t in broker.trades if t.size]
    assert broker.position.size==new_total


def guard(quote,side):
    if bool(quote.get('pre_inception',False)):return 'not_listed'
    op=float(quote.open);volume=float(quote.get('volume_shares',quote.get('volume',0.)))
    if bool(quote.get('valuation_only',False)) or volume<=0 or quote.high==quote.low or abs(op/float(quote.pre_close)-1)>=.095:
        return 'conservative_daily_bar_guard'
    if side=='buy' and 'up_limit' in quote and op>=quote.up_limit-1e-9:return 'opening_price_at_limit'
    if side=='sell' and 'down_limit' in quote and op<=quote.down_limit+1e-9:return 'opening_price_at_limit'
    return None


class NativeSleeve:
    def __init__(self,spec,dates,*,delay,cost):
        from backtesting._util import _Data,_indicator_warmup_nbars,_strategy_indicators
        self.id=spec['sleeve_id'];self.component=spec['component_id'];self.dates=dates
        self.events=spec['events'];self.initial_cash=float(spec['initial_cash']);self.cost=cost
        self.broker=FundedBroker(self.initial_cash,delay,True)
        source=spec['quotes'].copy();source.trade_date=pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d')
        assert source.ts_code.nunique()==1 and not source.trade_date.duplicated().any()
        self.symbol=source.ts_code.iloc[0];self.source=source.set_index('trade_date').reindex(dates)
        assert self.source.source_admitted.eq(True).all(),'requires admitted quote rows'
        pre=self.source.get('pre_inception',pd.Series(False,index=dates)).astype(bool)
        if pre.any():
            assert self.source.listed_date.notna().all() and pd.to_datetime(self.source.listed_date).nunique()==1
            assert np.array_equal(pre,pd.to_datetime(dates)<pd.Timestamp(self.source.listed_date.iloc[0]))
            assert self.source.loc[pre,['open','high','low','close','pre_close']].isna().all().all()
        active=self.source.loc[~pre,['open','high','low','close','pre_close']].astype(float)
        assert np.isfinite(active).all().all() and active.gt(0).all().all()
        assert all(e['symbol']==self.symbol for e in self.events)
        signal=spec['signal_bars'].copy()
        signal=signal.loc[(signal.index>=pd.Timestamp(dates[0]))&(signal.index<=pd.Timestamp(dates[-1]))]
        assert signal.index.is_unique and signal.index.is_monotonic_increasing
        assert set(signal.index.strftime('%Y-%m-%d'))<=set(self.source.loc[~pre].index)
        assert not signal[['Open','High','Low','Close','Volume']].isna().any().any()
        self.signal=signal;self.signal_index={str(d.date()):i for i,d in enumerate(signal.index)}
        self.data=self.strategy=None;self.indicators=[];self.warmup=2
        if len(signal)>=2:
            self.data=_Data(signal);self.strategy=spec['strategy_class'](self.broker,self.data,spec['parameters'])
            self.strategy.init();assert not self.broker.all_orders
            self.data._update();self.indicators=_strategy_indicators(self.strategy)
            self.warmup=int(1+_indicator_warmup_nbars(self.strategy))
        self.entitlements={};self.account=[];self.positions=[];self.actions=[];self.decisions=[]
        self.fills=[];self.transfers=[];self.family_requests=[];self.sequence=0

    def begin(self,i):
        b=self.broker;b.index=i;b.day=self.dates[i];q=self.source.loc[b.day];self.q=q
        self.before_cash=b.cash;self.before_units=b.position.size;self.settlement=0.;self.adjustment=0
        if bool(q.get('pre_inception',False)):assert not b.position and not b.orders
        b.last_price=0. if bool(q.get('pre_inception',False)) else float(q.open)
        for event in self.events:
            amount=self.entitlements.get(event['ex_date'],0.)
            if event['kind']=='split' and b.day==event['ex_date'] and i:
                old,new=b.split(event);self.adjustment+=new-old
                self.actions.append(dict(trade_date=b.day,sleeve_id=self.id,ts_code=self.symbol,kind='split',
                    quantity_before=old,quantity_after=new,position_adjustment=new-old,share_ratio=str(event['share_ratio']),
                    rounding=event['rounding'],cash_paid=0.,receivable_delta=0.))
            elif event['kind']=='cash_dividend':
                if b.day==event['ex_date']:
                    self.actions.append(dict(trade_date=b.day,sleeve_id=self.id,ts_code=self.symbol,kind='dividend_ex',
                        quantity_before=0,quantity_after=0,position_adjustment=0,share_ratio='1',rounding='none',cash_paid=0.,receivable_delta=amount))
                if b.day==event['pay_date']:
                    b.cash+=amount;self.settlement+=amount
                    self.actions.append(dict(trade_date=b.day,sleeve_id=self.id,ts_code=self.symbol,kind='dividend_pay',
                        quantity_before=0,quantity_after=0,position_adjustment=0,share_ratio='1',rounding='none',cash_paid=amount,receivable_delta=-amount))
        b.receivables=sum(self.entitlements.get(e['ex_date'],0.) for e in self.events
            if e['kind']=='cash_dividend' and e['ex_date']<=b.day<e['pay_date'])
        self.day_fills=[];self.day_transfer=0.;self.sequence=0

    def family_fill(self,amount,pre_nav,formation_date,side):
        b=self.broker;old=b.position.size;before_tags=tags(b)
        assert amount>=0 and pre_nav>0 and side in ('buy','sell')
        request=max(0,floor(old*amount/pre_nav/100))*100
        if side=='sell':request=min(request,old)
        op=b.last_price;sign=1 if side=='buy' else -1;price=op*(1+sign*.0005*self.cost)
        reason=guard(self.q,side);quantity=0 if reason else request
        if side=='buy' and quantity:
            quantity=min(quantity,max(0,floor((b.cash-5)/(price*1.0003)/100))*100)
        value=sign*quantity*price;fee=max(5.,abs(value)*.0003) if quantity else 0.
        before_cash=b.cash;b.cash-=value+fee
        if quantity:rescale_tags(b,old+sign*quantity,buy_price=price if side=='buy' else None)
        row=dict(trade_date=b.day,sleeve_id=self.id,component_id=self.component,ts_code=self.symbol,
            sequence=self.sequence,formation_date=formation_date,order_id=f'family-{b.index}-{side}',side=side,
            requested_quantity=sign*request,fill_quantity=sign*quantity,cancelled_quantity=sign*(request-quantity),
            open=op,execution_price=price,fill_notional=value,cost=fee,slippage_cost=quantity*abs(price-op),
            intent_kind='family_reinvestment' if side=='buy' else 'family_withdrawal',
            funding_amount=amount,pre_funding_nav=pre_nav,cash_before=before_cash,cash_after=b.cash,
            tags_before_json=json.dumps(before_tags,sort_keys=True),tags_after_json=json.dumps(tags(b),sort_keys=True),
            reason=reason or ('filled' if quantity==request and request else 'lot_or_cash_limited'),parent_trade_id=None)
        self.sequence+=1;self.day_fills.append(row)
        assert b.cash>=-1e-8

    def transfer(self,amount):
        b=self.broker;before=b.cash;b.cash+=amount;self.day_transfer+=amount
        assert b.cash>=-1e-8
        row=dict(trade_date=b.day,sleeve_id=self.id,component_id=self.component,sequence=self.sequence,
            amount=amount,cash_before=before,cash_after=b.cash)
        self.transfers.append(row);self.sequence+=1

    def native_execute(self):
        for fill in self.broker.execute(self.q,self.events,self.cost):
            fill.update(sleeve_id=self.id,component_id=self.component,ts_code=self.symbol,sequence=self.sequence)
            self.sequence+=1;self.day_fills.append(fill)

    def close(self,i):
        b=self.broker;b.last_price=0. if bool(self.q.get('pre_inception',False)) else float(self.q.close)
        for event in self.events:
            if event['kind']=='cash_dividend' and b.day==event['record_date']:
                self.entitlements[event['ex_date']]=entitlement_shares(b.position.size,event)*event['cash_per_share']
        signed=sum(f['fill_quantity'] for f in self.day_fills);value=sum(f['fill_notional'] for f in self.day_fills)
        fees=sum(f['cost'] for f in self.day_fills)
        self.fills.extend(self.day_fills)
        self.positions.append(dict(trade_date=b.day,sleeve_id=self.id,component_id=self.component,ts_code=self.symbol,
            position_before=self.before_units,position_adjustment=self.adjustment,fill_quantity=signed,
            position_after=b.position.size,close=float(self.q.close),market_value=b.position.size*b.last_price,
            tags_json=json.dumps(tags(b),sort_keys=True)))
        self.account.append(dict(trade_date=b.day,sleeve_id=self.id,component_id=self.component,
            cash_before=self.before_cash,signed_fill_notional=value,cost=fees,settlement_cashflow=self.settlement,
            internal_transfer=self.day_transfer,cash_after=b.cash,receivables=b.receivables,market_value=b.position.size*b.last_price,
            reported_nav=b.equity,position_count=int(bool(b.position))))
        if i==len(self.dates)-1:return
        before={o.order_id:o.status for o in b.all_orders};si=self.signal_index.get(b.day)
        snapshot=dict(cash=b.cash,shares=b.position.size,total_value=b.equity,tags=tags(b))
        if self.strategy is not None and si is not None and si>=self.warmup:
            self.data._set_length(si+1);b.unit_ratio=float(self.signal.iloc[si].Close)/float(self.q.close)
            for attr,indicator in self.indicators:setattr(self.strategy,attr,indicator[...,:si+1])
            with np.errstate(invalid='ignore'):self.strategy.next()
        changes=[o.record() for o in b.all_orders if before.get(o.order_id)!=o.status]
        self.decisions.append(dict(formation_date=b.day,sleeve_id=self.id,component_id=self.component,
            portfolio_json=json.dumps(snapshot,sort_keys=True),result_json=json.dumps(dict(native_order_changes=changes,
            signal_bar=si,native_warmup=self.warmup),sort_keys=True)))


def relative_weights(history,base,policy):
    """The original strict comparisons, evaluated at this completed close."""
    signal=history[policy['signal_component_id']];benchmark=history[policy['benchmark_component_id']]
    n=int(policy['lookback_bars'])
    relative=signal.pct_change(n).iloc[-1]-benchmark.pct_change(n).iloc[-1]
    drawdown=(signal.iloc[-1]/signal.cummax().iloc[-1]-1)*100
    state=bool(relative*100>float(policy['outperformance_threshold_pct']) and drawdown>=-abs(float(policy['max_signal_drawdown_pct'])))
    chosen=policy['risk_on_weights'] if state else base
    total=sum(chosen.values());return {k:float(chosen[k])/total for k in base},state


def replay_family(specs,dates,base_weights,policy,*,delay=1,cost=1.,flow_state=None):
    """Daily family weight intentions trade at T+1/T+2 open with one shared total."""
    assert delay in (1,2) and cost in (1.,2.)
    dates=[str(d)[:10] for d in dates];assert dates==sorted(set(dates)) and len(dates)>=2
    sleeves=[NativeSleeve(s,dates,delay=delay,cost=cost) for s in specs]
    assert len({s.id for s in sleeves})==len(sleeves)
    groups={c:[s for s in sleeves if s.component==c] for c in base_weights}
    assert all(groups.values()) and abs(sum(base_weights.values())-1)<1e-12
    initial=fsum(s.initial_cash for s in sleeves);assert abs(initial-100000.)<1e-8
    fund_units={c:sum(s.initial_cash for s in group) for c,group in groups.items()}
    assert all(abs(fund_units[c]-initial*base_weights[c])<1e-8 for c in base_weights)
    curves=[];states=[];allocation=[];unit_events=[]
    for i,day in enumerate(dates):
        for s in sleeves:s.begin(i)
        values={c:sum(s.broker.equity for s in group) for c,group in groups.items()}
        total=sum(values.values());desired=states[i-delay]['weights'] if i>=delay else dict(base_weights)
        formation=dates[i-delay] if i>=delay else None
        requests={c:desired[c]*total-values[c] for c in groups}
        funding_before={s.id:s.broker.equity for s in sleeves};donations={};receivers={}
        if i>=delay:
            for c,amount in requests.items():
                if amount>=-1e-8:continue
                for s in groups[c]:
                    intended=-amount*funding_before[s.id]/values[c]
                    s.family_fill(intended,funding_before[s.id],formation,'sell')
                    donations[s.id]=min(intended,max(0.,s.broker.cash))
            pool=0.
            def move(s,amount):
                c=s.component;before=sum(t.broker.equity for t in groups[c]);old=fund_units[c]
                assert before>0 and old>0
                fund_units[c]+=amount/(before/old)
                assert fund_units[c]>0
                unit_events.append(dict(trade_date=day,sleeve_id=s.id,component_id=c,sequence=s.sequence,
                    amount=amount,fund_value_before=before,units_before=old,unit_price=before/old,units_after=fund_units[c]))
                s.transfer(amount)
            for s in sleeves:
                amount=donations.get(s.id,0.)
                if amount:move(s,-amount);pool+=amount
            wanted=sum(max(0.,v) for v in requests.values())
            destinations=[s for s in sleeves if requests[s.component]>1e-8]
            assert not pool or destinations
            unallocated=pool
            for j,s in enumerate(destinations):
                c=s.component;amount=(unallocated if j==len(destinations)-1 else
                    pool*requests[c]/wanted*funding_before[s.id]/values[c])
                if amount:move(s,amount);receivers[s.id]=amount;unallocated-=amount
            assert abs(unallocated)<1e-7
            for s in sleeves:
                if s.id in receivers:s.family_fill(receivers[s.id],funding_before[s.id],formation,'buy')
        for s in sleeves:s.native_execute();s.close(i)
        end_values={c:sum(s.broker.equity for s in group) for c,group in groups.items()}
        curves.append({c:end_values[c]/fund_units[c] for c in groups})
        history=pd.DataFrame(curves,index=pd.to_datetime(dates[:i+1]))
        if policy['policy_type']=='relative_momentum_drawdown_switch':weights,state=relative_weights(history,base_weights,policy)
        else:
            assert policy['policy_type']=='northbound_flow_regime_switch' and flow_state is not None
            assert day in flow_state.index and bool(flow_state.loc[day,'source_admitted'])
            state=bool(flow_state.loc[day,'state_raw']);chosen=policy['risk_on_weights'] if state else base_weights
            weights={c:float(chosen[c])/sum(chosen.values()) for c in groups}
        states.append(dict(formation_date=day,weights=weights,state=state))
        for c in groups:allocation.append(dict(trade_date=day,component_id=c,formation_date=formation,
            requested_weight=desired[c],opening_value=values[c],opening_total=total,requested_transfer=requests[c],
            actual_transfer=sum(s.day_transfer for s in groups[c]),closing_value=end_values[c],fund_units=fund_units[c],
            unit_nav=curves[-1][c],closing_total=sum(end_values.values()),next_formed_weight=weights[c],state_raw=state))
    account=pd.DataFrame([r for s in sleeves for r in s.account])
    columns=['cash_before','signed_fill_notional','cost','settlement_cashflow','internal_transfer','cash_after','receivables','market_value','reported_nav','position_count']
    aggregate=account.groupby('trade_date')[columns].sum().reset_index();aggregate['nav']=aggregate.reported_nav/initial
    sleeve_positions=pd.DataFrame([r for s in sleeves for r in s.positions])
    position_group=sleeve_positions.groupby(['trade_date','ts_code'],sort=True)
    positions=position_group[['position_before','position_adjustment','fill_quantity','position_after','market_value']].sum()
    positions['close']=position_group.close.first();positions=positions.reset_index()
    tables=dict(daily_account=aggregate,sleeve_accounts=account,sleeve_positions=sleeve_positions,positions=positions,
        fills=pd.DataFrame([r for s in sleeves for r in s.fills]),corporate_actions=pd.DataFrame([r for s in sleeves for r in s.actions]),
        transfers=pd.DataFrame([r for s in sleeves for r in s.transfers]),fund_unit_events=pd.DataFrame(unit_events),
        allocation=pd.DataFrame(allocation),decisions=pd.DataFrame([r for s in sleeves for r in s.decisions]),
        native_orders=pd.DataFrame([dict(sleeve_id=s.id,**o.record()) for s in sleeves for o in s.broker.all_orders]),
        daily_equity=pd.DataFrame(dict(trade_date=pd.to_datetime(aggregate.trade_date),equity=aggregate.reported_nav,
            daily_return=aggregate.reported_nav.pct_change().fillna(0.))),
        execution_contract=pd.DataFrame([dict(initial_cash=initial,delay=delay,cost=cost,engine_version='funded_dynamic_family_v3',
            base_weights_json=json.dumps(base_weights,sort_keys=True),policy_json=json.dumps(policy,sort_keys=True),
            terminal_policy='mark_final_close',transfer_policy='proportional_lot_trades_and_actual_cash_only',
            unitization='component_units_issued_redeemed_at_each_open_cash_transfer')]))
    from trend_account import FILL_COLUMNS,ACTION_COLUMNS
    required={'fills':[*FILL_COLUMNS,'sleeve_id','component_id','sequence','intent_kind','parent_trade_id'],
        'corporate_actions':[*ACTION_COLUMNS,'sleeve_id'],
        'transfers':['trade_date','sleeve_id','component_id','sequence','amount','cash_before','cash_after'],
        'fund_unit_events':['trade_date','sleeve_id','component_id','sequence','amount','fund_value_before','units_before','unit_price','units_after'],
        'native_orders':['sleeve_id','order_id','native_size','tag','parent_trade_id','formation_date','due_index','unit_ratio','status','cancellation_date']}
    for name,columns in required.items():
        if tables[name].empty:tables[name]=tables[name].reindex(columns=columns)
    return tables
