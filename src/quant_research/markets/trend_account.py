"""Small cash/share account used at the trend migration boundary.

The decision callable receives actual close holdings. Orders are queued with
their formation date, then filled at the requested later raw open. No old NAV
or target path is shifted to simulate delayed execution.

EP phase 2 (execution-performance record section 8): the same account and audit as
tools/trend_account.py, which stays frozen as the oracle. Quotes are read from per-day
dictionaries instead of per-value pandas lookups, and each day visits only the corporate
actions that can act on it, in the original order; every value, sum and order is unchanged.
"""
import hashlib
import json
import math
from bisect import bisect_left
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from fractions import Fraction
from types import MappingProxyType

import numpy as np
import pandas as pd
from quant_research.lanes.capital import initial_cash_for

FILL_COLUMNS = ['trade_date', 'formation_date', 'order_id', 'ts_code', 'side', 'requested_quantity',
    'fill_quantity', 'cancelled_quantity', 'open', 'execution_price', 'fill_notional', 'cost',
    'slippage_cost', 'reason', 'status']
POSITION_COLUMNS = ['trade_date', 'ts_code', 'position_before', 'position_adjustment', 'fill_quantity',
    'position_after', 'close', 'market_value']
ACTION_COLUMNS = ['trade_date', 'ts_code', 'kind', 'quantity_before', 'quantity_after',
    'position_adjustment', 'share_ratio', 'rounding', 'cash_paid', 'receivable_delta']


CEILING_RULES = ('ceil', 'ceiling_integer', 'ceiling_integer_after_decimal_multiplication')
FLOOR_RULES = ('floor', 'floor_integer')


def rounded_quantity(quantity, ratio, rounding):
    assert isinstance(quantity, int) and quantity >= 0
    assert rounding in CEILING_RULES+FLOOR_RULES+('exact_integer',), 'unsupported issuer rounding: '+str(rounding)
    with localcontext() as context:
        context.prec = 50
        multiplier = Decimal(str(ratio))
        assert multiplier.is_finite() and multiplier > 0
        value = Decimal(quantity)*multiplier
        if rounding == 'exact_integer':
            assert value == value.to_integral_value(), 'exact-integer source produced fractional shares'
            return int(value)
        return int(value.to_integral_value(rounding=ROUND_CEILING if rounding in CEILING_RULES else ROUND_FLOOR))


def adjusted_shares(quantity, event):
    return rounded_quantity(quantity, event['share_ratio'], event['rounding'])


def entitlement_shares(quantity, event):
    # Issuer-defined post-split entitlement basis, independently evidenced.
    if event.get('entitlement_basis'):
        basis = event['entitlement_basis']
        assert basis['status'] == 'confirmed' and basis['effective_date'] == event['ex_date']
        return rounded_quantity(quantity, basis['ratio'], basis['rounding'])
    return quantity


# The only quote fields the account and its audit read or test for.
QUOTE_FIELDS = ('open', 'close', 'high', 'low', 'pre_close', 'volume', 'volume_shares', 'valuation_only', 'up_limit', 'down_limit',
                'observed_open', 'opening_halt', 'full_session_halt')


_RECORDS = {}
_RECORDS_LIMIT = 2


def _quote_records(quotes, dates):
    """(trade_date, ts_code) -> that quote's fields as a plain mapping, as .loc gave them value by value.

    Only the account's sessions are ever looked up, so only their rows are converted. Every
    account of a trial converts the same rows, so the conversion is kept once per process (EP-2):
    a content hash selects the entry and an exact frame comparison (labels, dtypes, values and
    order) admits it, never an object, name or path. Replay and audit only read these quotes, and
    the mappings are read-only, so a reused entry cannot be changed by any account."""
    frame = quotes[quotes.trade_date.isin(set(dates))]
    frame = frame[['trade_date', 'ts_code', *[name for name in QUOTE_FIELDS if name in frame.columns]]]
    key = (tuple(frame.columns), tuple(str(dtype) for dtype in frame.dtypes), len(frame),
           hashlib.sha256(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes()).hexdigest())
    entry = _RECORDS.get(key)
    if entry is not None and entry[0].equals(frame) and entry[0].index.equals(frame.index):
        return entry[1]
    records = MappingProxyType({(record.pop('trade_date'), record.pop('ts_code')): MappingProxyType(record)
                                for record in frame.to_dict('records')})
    _RECORDS.pop(key, None)
    if len(_RECORDS) >= _RECORDS_LIMIT:
        _RECORDS.pop(next(iter(_RECORDS)))
    _RECORDS[key] = (frame.copy(), records)
    return records


def _event_days(events, dates):
    """Per day: the actions a day's open loop acts on, the dividends whose record date it is or that
    accrue over it, both in event order, and the dividend keys accruing over it, in event order."""
    acting = {}
    closing = {day: [] for day in dates}
    accruing = {day: [] for day in dates}
    for event in events:
        if event['kind'] == 'split':
            acting.setdefault(event['ex_date'], []).append(event)
        elif event['kind'] == 'cash_dividend':
            for day in dict.fromkeys((event['ex_date'], event['pay_date'])):
                acting.setdefault(day, []).append(event)
            key = event['symbol'] + '_' + event['ex_date']
            record = event['record_date']
            if record in closing and not event['ex_date'] <= record < event['pay_date']:
                closing[record].append((event, key))
            start = bisect_left(dates, event['ex_date'])
            end = bisect_left(dates, event['pay_date'])
            for day in dates[start:end]:
                closing[day].append((event, key))
                accruing[day].append(key)
    return acting, closing, accruing


def _rows_by(frame, column):
    """frame.groupby(column) as lists of the same itertuples rows, in frame order, built in one pass."""
    groups = {}
    for row in frame.itertuples():
        groups.setdefault(getattr(row, column), []).append(row)
    return groups


def _splits(events):
    by_symbol = {}
    for event in events:
        if event['kind'] == 'split':
            by_symbol.setdefault(event['symbol'], []).append(event)
    return by_symbol


class PreparedQuotes:
    """The account-invariant quote view of one session list, built once per account adapter (EP-2),
    as FSTA's PreparedWeightMarket is: replay's duplicate check, the per-session quote records and
    the quoted codes, derived exactly as replay and audit derive them from the same quotes."""

    def __init__(self, quotes, dates):
        frame = quotes.copy()
        frame['trade_date'] = pd.to_datetime(frame.trade_date).dt.strftime('%Y-%m-%d')
        assert not frame.duplicated(['trade_date', 'ts_code']).any()
        self.dates = tuple(str(d)[:10] for d in dates)
        self.records = _quote_records(frame, list(self.dates))
        self.codes = frozenset(frame.ts_code)
        by_date = {}
        for (day, code), record in self.records.items():
            by_date.setdefault(day, {})[code] = record
        self.by_date = MappingProxyType({day: MappingProxyType(rows) for day, rows in by_date.items()})


def replay(quotes, events, dates, decision, *, delay=1, cost=1., initial_cash=None, progress=None, open_target_policy=None,
           prepared=None, opening_rejection=None, strict_corporate_actions=False, slippage_bps=None):
    assert delay in (1, 2) and cost in (1., 2.)
    assert slippage_bps is None or (type(slippage_bps) in (int, float) and 0 <= slippage_bps < 10000)
    applied_slippage = 5. * cost if slippage_bps is None else slippage_bps
    initial_cash=initial_cash_for('trend_following',initial_cash)
    if open_target_policy is not None:
        assert set(open_target_policy)=={'minimum_order_notional','symbol_order','preserve_odd_lot_residue'}
        assert np.isfinite(open_target_policy['minimum_order_notional']) and open_target_policy['minimum_order_notional']>=0
        assert type(open_target_policy['preserve_odd_lot_residue']) is bool
        assert open_target_policy['symbol_order'] and len(open_target_policy['symbol_order'])==len(set(open_target_policy['symbol_order']))
    dates = [str(d)[:10] for d in dates]
    if prepared is None:
        prepared = PreparedQuotes(quotes, dates)
    assert prepared.dates == tuple(dates), 'prepared quotes belong to other sessions'
    by_date = prepared.by_date
    assert dates == sorted(set(dates))
    acting, closing, accruing = _event_days(events, dates)
    splits = _splits(events)
    cash = float(initial_cash)
    holdings, costs, entries, entitlement, queue = {}, {}, {}, {}, {}
    daily, fills, positions, targets, actions, decisions = [], [], [], [], [], []
    for i, day in enumerate(dates):
        rows = by_date[day]
        previous, before_cash = dict(holdings), cash
        flow, adjustments = 0., {}
        for event in acting.get(day, ()):
            symbol = event['symbol']
            if event['kind'] == 'split' and event['ex_date'] == day and i:
                old = holdings.get(symbol, 0)
                new = adjusted_shares(old, event)
                adjustments[symbol] = new-old
                if old:
                    holdings[symbol] = new
                    costs[symbol] /= float(event['share_ratio'])
                    if not new:
                        holdings.pop(symbol); costs.pop(symbol); entries.pop(symbol)
                actions.append(dict(trade_date=day, ts_code=symbol, kind='split', quantity_before=old,
                    quantity_after=new, position_adjustment=new-old, share_ratio=float(event['share_ratio']),
                    rounding=event['rounding'], cash_paid=0., receivable_delta=0.))
            elif event['kind'] == 'cash_dividend':
                amount = entitlement.get(symbol+'_'+event['ex_date'], 0.)
                if day == event['ex_date']:
                    actions.append(dict(trade_date=day, ts_code=symbol, kind='dividend_ex', quantity_before=0,
                        quantity_after=0, position_adjustment=0, share_ratio=1., rounding='none',
                        cash_paid=0., receivable_delta=amount))
                if day == event['pay_date']:
                    cash += amount
                    flow += amount
                    actions.append(dict(trade_date=day, ts_code=symbol, kind='dividend_pay', quantity_before=0,
                        quantity_after=0, position_adjustment=0, share_ratio=1., rounding='none',
                        cash_paid=amount, receivable_delta=-amount))
        pending=queue.pop(i, [])
        if open_target_policy is not None and pending:
            assert len(pending)==1
            intent=pending[0];pending=[]
            open_due=sum(entitlement.get(key,0.) for key in accruing[day])
            open_nav=cash+open_due+sum(q*float(rows[s]['open']) for s,q in holdings.items())
            for symbol in open_target_policy['symbol_order']:
                weight=intent['weights'].get(symbol,0.);current=holdings.get(symbol,0)
                if weight==0. and current==0:continue
                op=float(rows[symbol]['open']);assert np.isfinite(op) and op>0
                residue=current%100 if weight>0 and open_target_policy['preserve_odd_lot_residue'] else 0
                target=math.floor(weight*open_nav/op/100)*100+residue
                delta=target-current
                if delta and (target==0 or abs(delta)*op>=open_target_policy['minimum_order_notional']):
                    pending.append({'symbol':symbol,'action':'buy' if delta>0 else 'sell','shares':abs(delta),
                        'formation_date':intent['formation_date'],'reason':'frozen_weight_sized_at_execution_open'})
        fill_deltas, notional_sum, fee_sum = {}, 0., 0.
        rank={s:n for n,s in enumerate(open_target_policy['symbol_order'])} if open_target_policy is not None else None
        for j, order in enumerate(sorted(pending, key=lambda o: (o['action'].lower() == 'buy', rank[o['symbol']] if rank is not None else o['symbol']))):
            symbol, side, formation = order['symbol'], order['action'].lower(), order['formation_date']
            request = int(order['shares'])
            assert request > 0 and side in ('buy', 'sell')
            assert symbol in rows, 'missing execution quote'
            quote = rows[symbol]
            op = float(quote['open'])
            assert np.isfinite(op) and op > 0
            sign = 1 if side == 'buy' else -1
            price = op*(1+sign*applied_slippage/10000)
            quantity, reason = request, 'filled'
            split_since = any(formation < e['ex_date'] <= day for e in splits.get(symbol, ()))
            opening_reason = opening_rejection(quote, side, price) if opening_rejection is not None else None
            volume = (quote['volume_shares'] if 'volume_shares' in quote else quote['volume']) if opening_rejection is None else None
            if split_since and open_target_policy is None:
                quantity, reason = 0, 'cancel_pre_split_quantity'
            elif opening_reason is not None:
                quantity, reason = 0, opening_reason
            elif opening_rejection is None and (bool(quote.get('valuation_only', False)) or volume <= 0 or quote['high'] == quote['low'] or abs(op/float(quote['pre_close'])-1) >= .095):
                quantity, reason = 0, 'conservative_daily_bar_guard'
            elif opening_rejection is None and (('up_limit' in quote and side == 'buy' and op >= quote['up_limit']-1e-9) or ('down_limit' in quote and side == 'sell' and op <= quote['down_limit']+1e-9)):
                quantity, reason = 0, 'opening_price_at_limit'
            elif side == 'buy':
                quantity = min(quantity, max(0, int((cash-5)/(price*1.0003)//100)*100))//100*100
            else:
                quantity = min(quantity, holdings.get(symbol, 0))
                if quantity != holdings.get(symbol, 0):
                    quantity = quantity//100*100
            if quantity < request and reason == 'filled':
                reason = 'cash_position_or_lot_limited'
            signed = quantity*sign
            value = signed*price
            fee = max(5., abs(value)*.0003) if quantity else 0.
            cash -= value+fee
            old = holdings.get(symbol, 0)
            if quantity:
                holdings[symbol] = old+signed
                if side == 'buy':
                    costs[symbol] = (costs.get(symbol, 0)*old+quantity*price)/holdings[symbol]
                    entries.setdefault(symbol, day)
                if not holdings[symbol]:
                    holdings.pop(symbol); costs.pop(symbol, None); entries.pop(symbol, None)
            assert cash >= -1e-8 and all(isinstance(q, int) and q >= 0 for q in holdings.values())
            fill_deltas[symbol] = fill_deltas.get(symbol, 0)+signed
            notional_sum += value
            fee_sum += fee
            fills.append(dict(trade_date=day, formation_date=formation, order_id=f'{day}-{j}', ts_code=symbol,
                side=side, requested_quantity=sign*request, fill_quantity=signed, cancelled_quantity=sign*(request-quantity),
                open=op, execution_price=price, fill_notional=value, cost=fee, slippage_cost=quantity*abs(price-op),
                reason=reason, status='filled' if quantity == request else 'partial_or_cancelled'))
        receivable = 0.
        for event, key in closing[day]:
            if day == event['record_date']:
                entitlement[key] = entitlement_shares(holdings.get(event['symbol'], 0), event)*event['cash_per_share']
            if event['ex_date'] <= day < event['pay_date']:
                receivable += entitlement.get(key, 0.)
        assert set(holdings) <= set(rows), 'missing valuation quote'
        mv = sum(q*float(rows[s]['close']) for s, q in holdings.items())
        nav = cash+mv+receivable
        for symbol in sorted(set(previous) | set(holdings) | set(fill_deltas) | set(adjustments)):
            close = float(rows[symbol]['close'])
            assert np.isfinite(close) and close > 0
            positions.append(dict(trade_date=day, ts_code=symbol, position_before=previous.get(symbol, 0),
                position_adjustment=adjustments.get(symbol, 0), fill_quantity=fill_deltas.get(symbol, 0),
                position_after=holdings.get(symbol, 0), close=close, market_value=holdings.get(symbol, 0)*close))
        daily.append(dict(trade_date=day, cash_before=before_cash, signed_fill_notional=notional_sum, cost=fee_sum,
            settlement_cashflow=flow, cash_after=cash, receivables=receivable, market_value=mv,
            reported_nav=nav, nav=nav/initial_cash, position_count=len(holdings)))
        if i == len(dates)-1:
            break
        portfolio = dict(as_of_date=day, cash=cash, total_value=nav,
            holdings={s: dict(shares=q, cost_basis=costs[s], entry_date=entries[s], value=q*float(rows[s]['close']))
                      for s, q in holdings.items()}, cluster_assignments={},
            metadata=dict(initial_capital=initial_cash, cash_source='trade_history_ledger', ledger_scope='trend_current_default_family_mix'))
        core = decision(day, portfolio)
        orders = core['orders']
        target_positions = core['target_portfolio'].get('target_positions', {})
        target_weights = {s: float(t.get('target_weight', t.get('weight', 0))) for s, t in target_positions.items()}
        assert all(np.isfinite(w) and w >= 0 for w in target_weights.values()) and sum(target_weights.values()) <= 1.+1e-8
        if open_target_policy is not None:
            assert orders==[] and type(core.get('rebalance')) is bool
            assert set(target_weights)<=set(open_target_policy['symbol_order'])
        for s, weight in target_weights.items():
            targets.append(dict(formation_date=day, ts_code=s, target_weight=weight))
        decisions.append(dict(formation_date=day, portfolio_json=json.dumps(portfolio, sort_keys=True),
            result_json=json.dumps(core, ensure_ascii=False, sort_keys=True), execution_in_window=i+delay < len(dates)))
        if i+delay < len(dates):
            queue[i+delay] = ([{'formation_date':day,'weights':target_weights}] if core['rebalance'] else []) if open_target_policy is not None else [{**o, 'formation_date': day} for o in orders]
        if progress and i % 100 == 0:
            progress(day, i+1, len(dates))
    account = pd.DataFrame(daily)
    tables = {'daily_account': account, 'fills': pd.DataFrame(fills, columns=FILL_COLUMNS),
        'positions': pd.DataFrame(positions, columns=POSITION_COLUMNS),
        'targets': pd.DataFrame(targets, columns=['formation_date', 'ts_code', 'target_weight']),
        'corporate_actions': pd.DataFrame(actions, columns=ACTION_COLUMNS),
        'decisions': pd.DataFrame(decisions, columns=['formation_date', 'portfolio_json', 'result_json', 'execution_in_window']),
        'execution_contract': pd.DataFrame([dict(delay=delay, cost=cost, initial_cash=initial_cash, engine_version='trend_cash_share_v2_decimal')]),
        'daily_equity': pd.DataFrame({'trade_date': pd.to_datetime(account.trade_date), 'equity': account.reported_nav,
                                    'daily_return': account.reported_nav.pct_change().fillna(0.)})}
    if open_target_policy is not None:
        tables['execution_contract']['open_target_policy_json']=json.dumps(open_target_policy,sort_keys=True)
        tables['execution_contract']['engine_version']='trend_cash_share_v3_open_target'
    if opening_rejection is not None:
        tables['execution_contract']['opening_guard']='service_supplied'
    if slippage_bps is not None:
        tables['execution_contract']['slippage_bps'] = applied_slippage
    return tables, audit(tables, quotes, events, cost=cost, initial_cash=initial_cash, prepared=prepared,
                         opening_rejection=opening_rejection, strict_corporate_actions=strict_corporate_actions,
                         slippage_bps=slippage_bps)


def audit(tables, quotes, events, *, cost, initial_cash=None, prepared=None, opening_rejection=None,
          strict_corporate_actions=False, slippage_bps=None):
    """Rebuild balances independently, checking actual sources and decisions."""
    account, fills, positions = [tables[n] for n in ('daily_account', 'fills', 'positions')]
    contract = tables['execution_contract'].iloc[0]
    assert ('slippage_bps' in contract.index) == (slippage_bps is not None)
    if slippage_bps is not None:
        assert type(slippage_bps) in (int, float) and 0 <= slippage_bps < 10000
        assert contract.slippage_bps == slippage_bps
    applied_slippage = cost * 5. if slippage_bps is None else slippage_bps
    open_policy=json.loads(contract.open_target_policy_json) if 'open_target_policy_json' in contract.index else None
    assert ('opening_guard' in contract.index) == (opening_rejection is not None)
    if opening_rejection is not None:
        assert contract.opening_guard == 'service_supplied'
    expected_cash=initial_cash_for('trend_following',initial_cash)
    assert contract.cost == cost and contract.delay in (1, 2) and contract.initial_cash == expected_cash
    dates = account.trade_date.astype(str).tolist()
    assert len(dates) >= 2 and dates == sorted(set(dates))
    delay = int(contract.delay)
    execution = dict(zip(dates[:-delay], dates[delay:]))
    if prepared is not None and prepared.dates == tuple(dates):
        source, codes = prepared.records, prepared.codes
    else:
        source = quotes.copy()
        source['trade_date'] = pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d')
        source = _quote_records(source, dates)
        codes = set(quotes.ts_code)
    acting, _, accruing = _event_days(events, dates)
    splits = _splits(events)
    actual_orders = _rows_by(fills, 'formation_date')
    expected_dates = set()
    decision_table = tables['decisions']
    assert decision_table.formation_date.tolist() == dates[:-1]
    portfolio_inputs = {r.formation_date: json.loads(r.portfolio_json) for r in decision_table.itertuples()}
    expected_targets = []
    open_intents={}
    for decision in tables['decisions'].itertuples():
        core = json.loads(decision.result_json)
        for symbol, target in core['target_portfolio'].get('target_positions', {}).items():
            expected_targets.append((decision.formation_date, symbol, float(target.get('target_weight', target.get('weight', 0)))))
        if not decision.execution_in_window:
            assert decision.formation_date not in execution
            continue
        expected_dates.add(decision.formation_date)
        requested = core['orders']
        actual = actual_orders.get(decision.formation_date, [])
        if open_policy is None:
            expected = sorted((o['symbol'], o['action'].lower(), int(o['shares'])) for o in requested)
            assert expected == sorted((r.ts_code, r.side, abs(int(r.requested_quantity))) for r in actual)
        else:
            assert requested==[] and type(core.get('rebalance')) is bool
            if core['rebalance']:
                open_intents[execution[decision.formation_date]]={s:float(v['target_weight']) for s,v in core['target_portfolio']['target_positions'].items()}
            else:assert not actual
        assert all(r.trade_date == execution[decision.formation_date] for r in actual)
    assert set(actual_orders) <= expected_dates
    units, history, due = {}, {}, {}
    expected_actions = [] if strict_corporate_actions else None
    def source_quantity(quantity, ratio, rounding):
        # A separate exact-rational implementation audits Decimal arithmetic.
        result = quantity*Fraction(str(ratio))
        assert rounding in CEILING_RULES+FLOOR_RULES+('exact_integer',)
        if rounding == 'exact_integer':
            assert result.denominator == 1
            return result.numerator
        if rounding in CEILING_RULES:
            return -(-result.numerator//result.denominator)
        return result.numerator//result.denominator
    cash, worst = float(contract.initial_cash), 0.
    by_day = _rows_by(fills, 'trade_date')
    marked = _rows_by(positions, 'trade_date')
    for row in account.itertuples():
        day = row.trade_date
        for event in acting.get(day, ()):
            symbol = event['symbol']
            key = symbol+'_'+event['ex_date']
            if event['kind'] == 'split' and event['ex_date'] == day and day != dates[0]:
                old = units.get(symbol, 0)
                updated = source_quantity(old, event['share_ratio'], event['rounding'])
                units[symbol] = updated
                if expected_actions is not None:
                    expected_actions.append(dict(trade_date=day, ts_code=symbol, kind='split',
                        quantity_before=old, quantity_after=updated, position_adjustment=updated-old,
                        share_ratio=float(event['share_ratio']), rounding=event['rounding'],
                        cash_paid=0., receivable_delta=0.))
            if event['kind'] == 'cash_dividend' and event['ex_date'] == day:
                quantity = history.get(event['record_date'], {}).get(symbol, 0)
                if event.get('entitlement_basis'):
                    basis = event['entitlement_basis']
                    quantity = source_quantity(quantity, basis['ratio'], basis['rounding'])
                due[key] = quantity*event['cash_per_share']
                if expected_actions is not None:
                    expected_actions.append(dict(trade_date=day, ts_code=symbol, kind='dividend_ex',
                        quantity_before=0, quantity_after=0, position_adjustment=0,
                        share_ratio=1., rounding='none', cash_paid=0., receivable_delta=due[key]))
            if event['kind'] == 'cash_dividend' and event['pay_date'] == day:
                amount = due.get(key, 0.)
                cash += amount
                if expected_actions is not None:
                    expected_actions.append(dict(trade_date=day, ts_code=symbol, kind='dividend_pay',
                        quantity_before=0, quantity_after=0, position_adjustment=0,
                        share_ratio=1., rounding='none', cash_paid=amount, receivable_delta=-amount))
        if open_policy is not None:
            actual_orders_today=by_day.get(day,[])
            intended=[]
            if day in open_intents:
                receivable_at_open=sum(due.get(key,0.) for key in accruing[day])
                equity_at_open=cash+receivable_at_open+sum(q*float(source[(day,s)]['open']) for s,q in units.items() if q)
                weights=open_intents[day]
                for symbol in open_policy['symbol_order']:
                    current=units.get(symbol,0);weight=weights.get(symbol,0.)
                    if current==0 and weight==0.:continue
                    opening=float(source[(day,symbol)]['open'])
                    requested_units=int(weight*equity_at_open/opening/100)*100
                    if weight>0 and open_policy['preserve_odd_lot_residue']:requested_units+=current%100
                    delta=requested_units-current
                    if delta and (requested_units==0 or abs(delta)*opening>=open_policy['minimum_order_notional']):
                        intended.append((symbol,delta))
                ranks={s:i for i,s in enumerate(open_policy['symbol_order'])}
                intended.sort(key=lambda r:(r[1]>0,ranks[r[0]]))
            assert intended==[(r.ts_code,int(r.requested_quantity)) for r in actual_orders_today]
        for fill in by_day.get(day, []):
            assert fill.requested_quantity == fill.fill_quantity+fill.cancelled_quantity
            assert np.sign(fill.requested_quantity) == (1 if fill.side == 'buy' else -1)
            q = source[(day, fill.ts_code)]
            assert abs(fill.open-q['open']) < 1e-10
            price = float(q['open'])*(1+(1 if fill.side == 'buy' else -1)*applied_slippage/10000)
            assert abs(fill.execution_price-price) < 1e-10
            if slippage_bps is not None:
                assert abs(fill.slippage_cost-abs(fill.fill_quantity*(price-float(q['open'])))) < 1e-8
            if opening_rejection is not None:
                opening_reason = opening_rejection(q, fill.side, price)
                split_since = any(fill.formation_date < e['ex_date'] <= day for e in splits.get(fill.ts_code, ()))
                if split_since and open_policy is None:
                    assert fill.fill_quantity == 0 and fill.reason == 'cancel_pre_split_quantity'
                elif opening_reason is not None:
                    assert fill.fill_quantity == 0 and fill.reason == opening_reason
                elif fill.fill_quantity:
                    assert fill.reason != 'conservative_daily_bar_guard'
            fee = max(5., abs(fill.fill_quantity*price)*.0003) if fill.fill_quantity else 0.
            assert abs(fill.cost-fee) < 1e-9
            assert abs(fill.fill_notional-fill.fill_quantity*price) < 1e-8
            if fill.fill_quantity:
                if opening_rejection is None:
                    volume = q['volume_shares'] if 'volume_shares' in q else q['volume']
                    assert not bool(q.get('valuation_only', False)) and volume > 0 and q['high'] != q['low']
                    assert abs(float(q['open'])/q['pre_close']-1) < .095
                assert open_policy is not None or not any(fill.formation_date < e['ex_date'] <= day for e in splits.get(fill.ts_code, ()))
                if fill.side == 'buy':
                    assert fill.fill_quantity % 100 == 0
                    assert opening_rejection is not None or 'up_limit' not in q or q['open'] < q['up_limit']-1e-9
                else:
                    assert abs(fill.fill_quantity) <= units.get(fill.ts_code, 0)
                    assert opening_rejection is not None or 'down_limit' not in q or q['open'] > q['down_limit']+1e-9
            cash -= fill.fill_quantity*price+fee
            units[fill.ts_code] = units.get(fill.ts_code, 0)+int(fill.fill_quantity)
            assert cash >= -1e-8 and all(x >= 0 for x in units.values())
        actual = marked.get(day, [])
        assert {s: v for s, v in units.items() if v} == {r.ts_code: int(r.position_after) for r in actual if r.position_after}
        for position in actual:
            assert abs(position.close-source[(day, position.ts_code)]['close']) < 1e-10
            assert position.position_before+position.position_adjustment+position.fill_quantity == position.position_after
        mv = sum(q*float(source[(day, s)]['close']) for s, q in units.items() if q)
        receivable = sum(due.get(key, 0.) for key in accruing[day])
        worst = max(worst, abs(cash-row.cash_after), abs(mv-row.market_value), abs(receivable-row.receivables), abs(cash+mv+receivable-row.reported_nav))
        if day in portfolio_inputs:
            portfolio = portfolio_inputs[day]
            assert portfolio['as_of_date'] == day
            assert abs(portfolio['cash']-cash) <= .01 and abs(portfolio['total_value']-row.reported_nav) <= .01
            assert {s: q for s, q in units.items() if q} == {s: v['shares'] for s, v in portfolio['holdings'].items()}
            assert all(abs(v['value']-units[s]*float(source[(day, s)]['close'])) <= .01 for s, v in portfolio['holdings'].items())
        history[day] = dict(units)
    assert worst <= .01
    np.testing.assert_allclose(tables['daily_equity'].daily_return, account.reported_nav.pct_change().fillna(0.), rtol=0, atol=1e-12)
    targets = tables['targets']
    assert sorted(expected_targets) == sorted((r.formation_date, r.ts_code, r.target_weight) for r in targets.itertuples())
    assert (not len(targets) or (np.isfinite(targets.target_weight.astype(float)).all()
                                 and targets.target_weight.astype(float).ge(0).all()))
    assert targets.groupby('formation_date').target_weight.sum().le(1.+1e-8).all()
    assert set(targets.ts_code) <= codes
    if expected_actions is not None:
        actual_actions = tables['corporate_actions'].reset_index(drop=True)
        expected = pd.DataFrame(expected_actions, columns=ACTION_COLUMNS)
        pd.testing.assert_frame_equal(actual_actions, expected, check_dtype=False, check_exact=True)
    scope = ('observed first-trade opening proxy; opening depth and historical first release remain uncertified'
             if opening_rejection is not None else
             'raw daily-bar simulation with conservative limits; opening depth and historical first release remain uncertified')
    return {'status': 'passed', 'days': len(account), 'orders': len(fills), 'max_cash_nav_error': worst,
        'delay_sessions': delay, 'all_in_window_orders_accounted': True, 'scope': scope}
