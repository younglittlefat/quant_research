"""Funded single-instrument boundary for frozen native early trend strategies.

Native indicator/state code runs on admitted adjusted signal bars. This broker
owns raw shares and spendable cash. Each instance is an isolated funded sleeve;
pool results must be added in currency, never averaged as percentage returns.
No strategy is imported by the new research kernel.
"""
from dataclasses import dataclass
import json
import math

import numpy as np
import pandas as pd

from trend_account import adjusted_shares, entitlement_shares


@dataclass
class NativeOrder:
    broker: object
    order_id: str
    size: float
    tag: object
    parent_trade: object
    formation_index: int
    formation_date: str
    due_index: int
    unit_ratio: float
    status: str = 'pending'
    cancellation_date: str = ''

    @property
    def is_contingent(self):
        # Native Trade.close is a discretionary order, not an SL/TP order.
        return False

    def cancel(self):
        assert self.status == 'pending'
        self.status = 'cancelled_by_strategy'
        self.cancellation_date = self.broker.day
        self.broker.orders.remove(self)

    def record(self):
        return dict(order_id=self.order_id, native_size=self.size, tag=self.tag,
            parent_trade_id=self.parent_trade.trade_id if self.parent_trade is not None else None,
            formation_date=self.formation_date, due_index=self.due_index,
            unit_ratio=self.unit_ratio, status=self.status,
            cancellation_date=self.cancellation_date)


@dataclass
class NativeTrade:
    broker: object
    trade_id: str
    size: int
    entry_price: float
    tag: object

    @property
    def pl(self):
        return self.size * (self.broker.last_price - self.entry_price)

    def close(self, portion=1.):
        assert portion == 1., 'Partial native trade exits need a separate admission'
        self.broker.new_order(-self.size, tag=self.tag, trade=self)


class NativePosition:
    trade_id = '__entire_account_position__'
    def __init__(self, broker):
        self.broker = broker

    @property
    def size(self):
        return sum(t.size for t in self.broker.trades)

    def __bool__(self):
        return bool(self.size)

    @property
    def is_long(self):
        return self.size > 0

    @property
    def is_short(self):
        return False

    @property
    def pl(self):
        return sum(t.pl for t in self.broker.trades)

    def close(self, portion=1.):
        assert portion == 1.
        if self.size:
            self.broker.new_order(-self.size, trade=self)


class FundedBroker:
    """The small native API surface actually consumed by the frozen strategies."""
    def __init__(self, initial_cash, delay, exclusive_orders):
        assert np.isfinite(initial_cash) and initial_cash > 0
        assert delay in (1, 2) and type(exclusive_orders) is bool
        self.cash, self.initial_cash = float(initial_cash), float(initial_cash)
        self.delay, self.exclusive_orders = delay, exclusive_orders
        self.trades, self.closed_trades, self.orders, self.all_orders = [], [], [], []
        self.position = NativePosition(self)
        self.day, self.index, self.last_price, self.unit_ratio = '', -1, 0., 1.
        self.receivables = 0.

    @property
    def equity(self):
        return self.cash + self.position.size*self.last_price + self.receivables

    def new_order(self, size, limit=None, stop=None, sl=None, tp=None, tag=None, *, trade=None):
        assert all(x is None for x in (limit, stop, sl, tp)), 'Unadmitted native order type'
        size = float(size)
        assert np.isfinite(size) and size != 0 and self.index >= 0
        assert trade is not None or size > 0, 'Short orders are not admitted'
        if trade is None:
            assert 0 < size < 1 or size == int(size)
            if self.exclusive_orders:
                for old in list(self.orders):
                    if not old.is_contingent:
                        old.cancel()
                for held in list(self.trades):
                    held.close()
        order = NativeOrder(self, f'native-{len(self.all_orders):06d}', size, tag, trade,
            self.index, self.day, self.index+self.delay, self.unit_ratio)
        self.all_orders.append(order)
        # Native Trade.close inserts at the front; buys append in call order.
        self.orders.insert(0, order) if trade is not None else self.orders.append(order)
        return order

    def split(self, event):
        """Apply issuer rounding to the total account, then allocate its units."""
        old = self.position.size
        new = adjusted_shares(old, event)
        if old:
            cumulative, assigned = 0, 0
            for i, trade in enumerate(self.trades):
                cumulative += trade.size
                endpoint = new if i == len(self.trades)-1 else new*cumulative//old
                trade.size = endpoint-assigned
                trade.entry_price /= float(event['share_ratio'])
                assigned = endpoint
            self.trades = [t for t in self.trades if t.size]
        assert self.position.size == new
        return old, new

    def execute(self, quote, events, cost):
        fills = []
        for order in list(self.orders):
            if order.due_index != self.index:
                continue
            op = float(quote.open)
            side = 'sell' if order.parent_trade is not None else 'buy'
            sign = -1 if side == 'sell' else 1
            price = op*(1+sign*5*cost/10000)
            if order.parent_trade is not None:
                request = (self.position.size if order.parent_trade is self.position else
                    order.parent_trade.size if order.parent_trade in self.trades else 0)
                kind = 'close_trade_at_open'
            elif order.size < 1:
                # Fraction is formed now; cash and raw price are observed at the
                # later execution open. Minimum fees remain payable in currency.
                budget = self.cash*order.size
                request = max(0, math.floor((budget-5)/(price*1.0003)/100)*100)
                kind = 'fraction_of_available_open_cash'
            else:
                request = math.floor(order.size*order.unit_ratio/100)*100
                kind = 'formation_adjusted_units_to_raw_lots'
            quantity, reason = request, 'filled'
            volume = float(quote.get('volume_shares', quote.get('volume', 0.)))
            split_since = any(e['kind']=='split' and order.formation_date < e['ex_date'] <= self.day for e in events)
            if request == 0:
                quantity, reason = 0, 'no_funded_round_lot_or_closed_trade'
            elif split_since and kind == 'formation_adjusted_units_to_raw_lots':
                quantity, reason = 0, 'cancel_pre_split_quantity'
            elif bool(quote.get('valuation_only', False)) or volume <= 0 or quote.high == quote.low or abs(op/float(quote.pre_close)-1) >= .095:
                quantity, reason = 0, 'conservative_daily_bar_guard'
            elif ('up_limit' in quote and side=='buy' and op>=quote.up_limit-1e-9) or ('down_limit' in quote and side=='sell' and op<=quote.down_limit+1e-9):
                quantity, reason = 0, 'opening_price_at_limit'
            elif side == 'buy':
                quantity = min(quantity, max(0, math.floor((self.cash-5)/(price*1.0003)/100)*100))
                if quantity < request:
                    reason = 'cash_limited'
            elif quantity != self.position.size:
                quantity = quantity//100*100
                if quantity < request:
                    reason = 'partial_trade_round_lot_limited'
            value = sign*quantity*price
            fee = max(5., abs(value)*.0003) if quantity else 0.
            self.cash -= value+fee
            if quantity and side == 'buy':
                self.trades.append(NativeTrade(self, order.order_id, quantity, price, order.tag))
            elif quantity:
                trade = order.parent_trade
                if trade is self.position:
                    assert quantity == self.position.size
                    self.closed_trades.extend(self.trades)
                    self.trades=[]
                else:
                    trade.size -= quantity
                    if not trade.size:
                        self.trades.remove(trade)
                        self.closed_trades.append(trade)
            order.status = 'filled' if quantity == request and request else 'partial_or_cancelled'
            self.orders.remove(order)
            fills.append(dict(trade_date=self.day, formation_date=order.formation_date,
                order_id=order.order_id, side=side, requested_quantity=sign*request,
                fill_quantity=sign*quantity, cancelled_quantity=sign*(request-quantity),
                open=op, execution_price=price, fill_notional=value, cost=fee,
                slippage_cost=quantity*abs(price-op), reason=reason, status=order.status,
                intent_kind=kind, tag=order.tag,
                parent_trade_id=order.parent_trade.trade_id if order.parent_trade is not None else None))
            assert self.cash >= -1e-8 and self.position.size >= 0
        return fills


def replay_native(strategy_class, parameters, signal_bars, quotes, events, dates, *,
                  initial_cash, delay=1, cost=1., exclusive_orders=True, policy_kind='native'):
    """Replay one isolated sleeve; no candidate data may be passed before admission."""
    # Import the original Strategy runtime only at this migration boundary.
    from backtesting._util import _Data, _indicator_warmup_nbars, _strategy_indicators
    assert cost in (1., 2.)
    assert policy_kind in ('native','buy_hold')
    assert policy_kind=='native' or (strategy_class is None and not parameters)
    assert not parameters.get('allow_short', getattr(strategy_class, 'allow_short', False))
    dates = [str(d)[:10] for d in dates]
    assert len(dates) >= 2 and dates == sorted(set(dates))
    source = quotes.copy()
    source.trade_date = pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d')
    assert source.ts_code.nunique() == 1 and not source.trade_date.duplicated().any()
    symbol = source.ts_code.iloc[0]
    source = source.set_index('trade_date').reindex(dates)
    pre_inception=source.get('pre_inception',pd.Series(False,index=source.index))
    assert pre_inception.isin([True,False]).all()
    pre_inception=pre_inception.astype(bool)
    if pre_inception.any():
        assert 'listed_date' in source and source.listed_date.notna().all()
        assert pd.to_datetime(source.listed_date).nunique()==1
        assert (pre_inception.to_numpy()==(pd.to_datetime(source.index)<pd.to_datetime(source.listed_date.iloc[0]))).all()
        assert source.loc[pre_inception,['open','high','low','close','pre_close']].isna().all().all()
    listed=source.loc[~pre_inception]
    assert not listed[['open','high','low','close','pre_close']].isna().any().any()
    assert np.isfinite(listed[['open','close','pre_close']]).all().all()
    assert listed[['open','close','pre_close']].gt(0).all().all()
    assert all(e['symbol']==symbol for e in events)
    signal = signal_bars.copy()
    assert signal.index.is_unique and signal.index.is_monotonic_increasing
    signal = signal.loc[(signal.index >= pd.Timestamp(dates[0])) & (signal.index <= pd.Timestamp(dates[-1]))]
    assert set(signal.index.strftime('%Y-%m-%d')) <= set(listed.index)
    assert not signal[['Open','High','Low','Close','Volume']].isna().any().any()
    broker = FundedBroker(initial_cash, delay, exclusive_orders)
    data,strategy,indicators,warmup=None,None,[],2
    if policy_kind=='native' and len(signal)>=2:
        data = _Data(signal)
        strategy = strategy_class(broker, data, parameters)
        strategy.init()
        assert not broker.all_orders, 'Native init submitted an order'
        data._update()
        indicators = _strategy_indicators(strategy)
        warmup = int(1+_indicator_warmup_nbars(strategy))
    signal_index = {str(d.date()): i for i,d in enumerate(signal.index)}
    rows, fills, positions, actions, decisions = [], [], [], [], []
    entitlements = {}
    for i, day in enumerate(dates):
        broker.index, broker.day = i, day
        q = source.loc[day]
        if pre_inception.loc[day]:
            assert not broker.position and not broker.orders
        broker.last_price = 0. if pre_inception.loc[day] else float(q.close)
        before_cash, before_units = broker.cash, broker.position.size
        flow, adjustment = 0., 0
        for event in events:
            if event['kind']=='split' and day==event['ex_date'] and i:
                old,new = broker.split(event)
                adjustment += new-old
                actions.append(dict(trade_date=day,ts_code=symbol,kind='split',quantity_before=old,
                    quantity_after=new,position_adjustment=new-old,share_ratio=str(event['share_ratio']),
                    rounding=event['rounding'],cash_paid=0.,receivable_delta=0.))
            elif event['kind']=='cash_dividend':
                amount = entitlements.get(event['ex_date'],0.)
                if day==event['ex_date']:
                    actions.append(dict(trade_date=day,ts_code=symbol,kind='dividend_ex',quantity_before=0,
                        quantity_after=0,position_adjustment=0,share_ratio='1',rounding='none',
                        cash_paid=0.,receivable_delta=amount))
                if day==event['pay_date']:
                    broker.cash += amount
                    flow += amount
                    actions.append(dict(trade_date=day,ts_code=symbol,kind='dividend_pay',quantity_before=0,
                        quantity_after=0,position_adjustment=0,share_ratio='1',rounding='none',
                        cash_paid=amount,receivable_delta=-amount))
        day_fills = broker.execute(q, events, cost)
        for fill in day_fills:
            fill['ts_code'] = symbol
        fills.extend(day_fills)
        for event in events:
            if event['kind']=='cash_dividend' and day==event['record_date']:
                entitlements[event['ex_date']] = entitlement_shares(broker.position.size,event)*event['cash_per_share']
        broker.receivables = sum(entitlements.get(e['ex_date'],0.) for e in events
            if e['kind']=='cash_dividend' and e['ex_date']<=day<e['pay_date'])
        signed = sum(f['fill_quantity'] for f in day_fills)
        positions.append(dict(trade_date=day,ts_code=symbol,position_before=before_units,
            position_adjustment=adjustment,fill_quantity=signed,position_after=broker.position.size,
            close=float(q.close),market_value=broker.position.size*broker.last_price))
        rows.append(dict(trade_date=day,cash_before=before_cash,
            signed_fill_notional=sum(f['fill_notional'] for f in day_fills),cost=sum(f['cost'] for f in day_fills),
            settlement_cashflow=flow,cash_after=broker.cash,receivables=broker.receivables,
            market_value=broker.position.size*broker.last_price,reported_nav=broker.equity,
            nav=broker.equity/initial_cash,position_count=int(bool(broker.position))))
        if i == len(dates)-1:
            break
        snapshot = dict(as_of_date=day,cash=broker.cash,total_value=broker.equity,
            shares=broker.position.size,active_trades=[dict(trade_id=t.trade_id,size=t.size,tag=t.tag) for t in broker.trades],
            pending_orders=[o.record() for o in broker.orders])
        previous_states = {o.order_id:o.status for o in broker.all_orders}
        si = signal_index.get(day)
        if policy_kind=='buy_hold' and si is not None and not broker.position and not broker.orders:
            broker.unit_ratio=float(signal.iloc[si].Close)/float(q.close)
            broker.new_order(float(np.nextafter(1.,0.)),tag='funded_buy_hold')
        elif strategy is not None and si is not None and si >= warmup:
            data._set_length(si+1)
            broker.unit_ratio = float(signal.iloc[si].Close)/float(q.close)
            for attr,indicator in indicators:
                setattr(strategy,attr,indicator[..., :si+1])
            with np.errstate(invalid='ignore'):
                strategy.next()
        changes = [o.record() for o in broker.all_orders if previous_states.get(o.order_id) != o.status]
        decisions.append(dict(formation_date=day,portfolio_json=json.dumps(snapshot,sort_keys=True),
            result_json=json.dumps(dict(native_order_changes=changes,signal_bar=si,native_warmup=warmup),sort_keys=True),
            execution_in_window=i+delay<len(dates)))
    account = pd.DataFrame(rows)
    from trend_account import FILL_COLUMNS, POSITION_COLUMNS, ACTION_COLUMNS
    tables = dict(daily_account=account,
        fills=pd.DataFrame(fills,columns=FILL_COLUMNS+['intent_kind','tag','parent_trade_id']),
        positions=pd.DataFrame(positions,columns=POSITION_COLUMNS),
        targets=pd.DataFrame(columns=['formation_date','ts_code','target_weight']),
        corporate_actions=pd.DataFrame(actions,columns=ACTION_COLUMNS),
        decisions=pd.DataFrame(decisions),
        execution_contract=pd.DataFrame([dict(initial_cash=initial_cash,delay=delay,cost=cost,
            engine_version='early_native_funded_v3',exclusive_orders=exclusive_orders,policy_kind=policy_kind,
            terminal_policy='mark_at_final_raw_close_no_same_bar_finalization',
            fractional_sizing='available_open_cash_net_minimum_fee_and_100_share_lots')]),
        daily_equity=pd.DataFrame(dict(trade_date=pd.to_datetime(account.trade_date),equity=account.reported_nav,
            daily_return=account.reported_nav.pct_change().fillna(0.))),
        native_orders=pd.DataFrame([o.record() for o in broker.all_orders],columns=[
            'order_id','native_size','tag','parent_trade_id','formation_date','due_index',
            'unit_ratio','status','cancellation_date']))
    return tables, audit_native(tables,quotes,events,signal)


def audit_native(tables, quotes, events, signal_bars):
    """Independent currency/share reconstruction, plus formation-to-fill checks."""
    from fractions import Fraction
    contract = tables['execution_contract'].iloc[0]
    cash, units, history, due, worst = float(contract.initial_cash), 0, {}, {}, 0.
    source = quotes.copy()
    source.trade_date = pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d')
    source = source.set_index('trade_date')
    account = tables['daily_account']
    dates = account.trade_date.tolist()
    decision_records = {r.formation_date:r for r in tables['decisions'].itertuples()}
    assert list(decision_records) == dates[:-1]
    orders = {r.order_id:r for r in tables['native_orders'].itertuples()}
    assert len(orders) == len(tables['native_orders'])
    creation, cancellations = {}, {}
    for day,record in decision_records.items():
        for order in json.loads(record.result_json)['native_order_changes']:
            oid = order['order_id']
            if oid not in creation:
                assert order['formation_date']==day
                creation[oid] = order
                assert order['due_index']==dates.index(day)+int(contract.delay)
                if order['parent_trade_id'] is None:
                    ratio = float(signal_bars.loc[pd.Timestamp(day),'Close'])/float(source.loc[day,'close'])
                    assert abs(order['unit_ratio']-ratio)<1e-12
            if order['status']=='cancelled_by_strategy':
                assert order['cancellation_date']==day
                cancellations[oid]=day
    if contract.get('policy_kind','native')=='buy_hold':
        assert not cancellations
        assert all(o.parent_trade_id is None and o.tag=='funded_buy_hold'
            and o.native_size==float(np.nextafter(1.,0.)) for o in orders.values())
    assert set(orders)==set(creation)
    by_day={d:f for d,f in tables['fills'].groupby('trade_date')}
    held_trades = {}
    seen = set()
    expected_actions=[]
    def source_units(q,e):
        x = q*Fraction(str(e['share_ratio']))
        if e['rounding'] in ('ceil','ceiling_integer','ceiling_integer_after_decimal_multiplication'):
            return -(-x.numerator//x.denominator)
        if e['rounding'] in ('floor','floor_integer'):
            return x.numerator//x.denominator
        assert e['rounding']=='exact_integer' and x.denominator==1
        return x.numerator
    for i,row in enumerate(account.itertuples()):
        day, before_cash, before_units = row.trade_date, cash, units
        q = source.loc[day]
        pre_inception=bool(q.get('pre_inception',False))
        if pre_inception:
            assert day<str(pd.Timestamp(q.listed_date).date()) and units==0
            assert q[['open','high','low','close','pre_close']].isna().all()
            assert day not in by_day
        else:
            assert np.isfinite(q[['open','high','low','close','pre_close']].astype(float)).all()
        paid = 0.
        for event in events:
            if event['kind']=='split' and day==event['ex_date'] and i:
                old=units
                new = source_units(units,event)
                if units:
                    cumulative, assigned = 0, 0
                    for trade_id,quantity in list(held_trades.items()):
                        cumulative += quantity
                        endpoint = new*cumulative//units
                        held_trades[trade_id]=endpoint-assigned
                        assigned=endpoint
                held_trades={k:v for k,v in held_trades.items() if v}
                units=new
                expected_actions.append((day,'split',old,new,new-old,str(event['share_ratio']),event['rounding'],0.,0.))
            elif event['kind']=='cash_dividend':
                if day==event['ex_date']:
                    entitled = history.get(event['record_date'],0)
                    if event.get('entitlement_basis'):
                        basis=event['entitlement_basis']
                        entitled=source_units(entitled,dict(share_ratio=basis['ratio'],rounding=basis['rounding']))
                    due[event['ex_date']]=entitled*event['cash_per_share']
                    expected_actions.append((day,'dividend_ex',0,0,0,'1','none',0.,due[event['ex_date']]))
                if day==event['pay_date']:
                    amount=due.get(event['ex_date'],0.)
                    cash+=amount;paid+=amount
                    expected_actions.append((day,'dividend_pay',0,0,0,'1','none',amount,-amount))
        adjustment=units-before_units
        net_quantity, net_value, fees = 0,0.,0.
        for fill in by_day.get(day,pd.DataFrame()).itertuples():
            oid=fill.order_id
            assert oid in orders and oid not in seen and oid not in cancellations
            seen.add(oid);order=orders[oid]
            assert day==dates[order.due_index] and fill.formation_date==order.formation_date
            sign=1 if fill.side=='buy' else -1
            price=float(q.open)*(1+sign*float(contract.cost)*.0005)
            assert abs(fill.open-q.open)<1e-10 and abs(fill.execution_price-price)<1e-10
            if order.parent_trade_id:
                request=units if order.parent_trade_id==NativePosition.trade_id else held_trades.get(order.parent_trade_id,0)
            elif order.native_size < 1:
                request=max(0,int((cash*order.native_size-5)/(price*1.0003)/100))*100
            else:
                request=int(order.native_size*order.unit_ratio/100)*100
            assert abs(fill.requested_quantity)==request
            assert fill.requested_quantity==fill.fill_quantity+fill.cancelled_quantity
            assert abs(fill.fill_quantity)<=request and fill.fill_quantity*sign>=0
            quantity=abs(int(fill.fill_quantity))
            executable=request
            volume=float(q.get('volume_shares',q.get('volume',0.)))
            if (bool(q.get('valuation_only',False)) or volume<=0 or q.high==q.low
                    or abs(float(q.open)/float(q.pre_close)-1)>=.095
                    or ('up_limit' in q and sign>0 and q.open>=q.up_limit-1e-9)
                    or ('down_limit' in q and sign<0 and q.open<=q.down_limit+1e-9)):
                executable=0
            elif sign>0:
                executable=min(executable,max(0,int((cash-5)/(price*1.0003)/100))*100)
                if order.native_size>=1 and any(e['kind']=='split' and order.formation_date<e['ex_date']<=day for e in events):
                    executable=0
            elif request!=units:
                executable=request//100*100
            assert quantity==executable, 'Filled quantity differs from independent cash/lot/guard decision'
            assert fill.status==orders[oid].status
            if quantity:
                volume=float(q.get('volume_shares',q.get('volume',0.)))
                assert not bool(q.get('valuation_only',False)) and volume>0 and q.high!=q.low
                assert abs(float(q.open)/float(q.pre_close)-1)<.095
                assert not ('up_limit' in q and sign>0 and q.open>=q.up_limit-1e-9)
                assert not ('down_limit' in q and sign<0 and q.open<=q.down_limit+1e-9)
                if sign>0:
                    assert quantity%100==0
                    assert fill.intent_kind!='formation_adjusted_units_to_raw_lots' or not any(e['kind']=='split' and order.formation_date<e['ex_date']<=day for e in events)
                    held_trades[oid]=quantity
                else:
                    assert quantity==units or quantity%100==0
                    if order.parent_trade_id==NativePosition.trade_id:
                        assert quantity==units
                        held_trades={}
                    else:
                        assert quantity<=held_trades.get(order.parent_trade_id,0)
                        held_trades[order.parent_trade_id]-=quantity
            value=fill.fill_quantity*price
            fee=max(5.,abs(value)*.0003) if quantity else 0.
            assert abs(fill.cost-fee)<1e-8 and abs(fill.fill_notional-value)<1e-8
            cash-=value+fee;units+=int(fill.fill_quantity)
            net_quantity+=fill.fill_quantity;net_value+=value;fees+=fee
            assert cash>=-1e-8 and units>=0
        held_trades={k:v for k,v in held_trades.items() if v}
        assert sum(held_trades.values())==units
        receivable=sum(due.get(e['ex_date'],0.) for e in events if e['kind']=='cash_dividend' and e['ex_date']<=day<e['pay_date'])
        mv=0. if pre_inception else units*float(q.close)
        expected=[before_cash,net_value,fees,paid,cash,receivable,mv,cash+receivable+mv]
        observed=[row.cash_before,row.signed_fill_notional,row.cost,row.settlement_cashflow,row.cash_after,row.receivables,row.market_value,row.reported_nav]
        worst=max(worst,max(abs(a-b) for a,b in zip(expected,observed)))
        position=tables['positions'].iloc[i]
        assert position.trade_date==day and position.position_before==before_units
        assert position.position_adjustment==adjustment and position.fill_quantity==net_quantity
        assert position.position_after==units
        assert (pd.isna(position.close) and pd.isna(q.close)) if pre_inception else abs(position.close-q.close)<1e-10
        if day in decision_records:
            portfolio=json.loads(decision_records[day].portfolio_json)
            assert portfolio['shares']==units and abs(portfolio['cash']-cash)<1e-8
            assert abs(portfolio['total_value']-row.reported_nav)<1e-8
            assert {t['trade_id']:t['size'] for t in portfolio['active_trades']}==held_trades
            if contract.get('policy_kind','native')=='buy_hold':
                changes=json.loads(decision_records[day].result_json)['native_order_changes']
                pending=[o for o in portfolio['pending_orders'] if o['status']=='pending']
                eligible=pd.Timestamp(day) in signal_bars.index and units==0 and not pending
                assert len(changes)==int(eligible), 'Buy/hold control changed its first available close or retry rule'
        history[day]=units
    expected_fills={oid for oid,o in orders.items() if o.due_index<len(dates) and oid not in cancellations}
    assert seen==expected_fills and worst<=.01
    actual_actions=[(r.trade_date,r.kind,r.quantity_before,r.quantity_after,r.position_adjustment,r.share_ratio,r.rounding,r.cash_paid,r.receivable_delta)
        for r in tables['corporate_actions'].itertuples()]
    assert actual_actions==expected_actions
    np.testing.assert_allclose(tables['daily_equity'].daily_return,account.reported_nav.pct_change().fillna(0.),rtol=0,atol=1e-12)
    return dict(status='passed',days=len(dates),orders=len(orders),fills=len(seen),
        max_cash_nav_error=worst,native_order_lifecycle_reconciled=True,
        scope='Raw funded sleeve; original signal formula with normalized lot/cost/corporate-action rules. No terminal lookahead liquidation.')
