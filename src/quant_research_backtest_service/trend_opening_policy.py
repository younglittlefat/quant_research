"""Shared market preparation and the opening proxy for the byte-pinned trend account."""

import ast
from contextlib import contextmanager
from functools import cached_property, partial
from hashlib import sha256
from pathlib import Path
from types import ModuleType

import pandas as pd

from quant_research.continuity.contracts import require
from quant_research.markets import trend_account
from quant_research.markets.trend_opening_policy import DEPTH_LIMITATION, POLICY, opening_policy


ENGINE_SHA256 = '89659f2e93f29ff95d0178038ba9615981602357d112fec789c2860245862d86'
def _statement(source):
    statement, = ast.parse(source).body
    return statement


class _StatementReplacement(ast.NodeTransformer):
    def __init__(self, replacements):
        self.replacements = {ast.dump(_statement(old)): new for old, new in replacements.items()}

    def generic_visit(self, node):
        key = ast.dump(node)
        if key in self.replacements:
            source = self.replacements.pop(key)
            return [ast.copy_location(statement, node) for statement in ast.parse(source).body]
        return super().generic_visit(node)


def _correct_replay(function):
    guard_assignment = ast.dump(_statement("quantity, reason = 0, 'conservative_daily_bar_guard'"))
    guards = [node for node in ast.walk(function) if isinstance(node, ast.If)
              and ast.dump(node.body[0]) == guard_assignment]
    require(len(guards) == 1, 'pinned historical replay opening guard changed')
    guard, = guards
    limit_guard, = guard.orelse
    require(ast.dump(limit_guard.body[0]) == ast.dump(_statement("quantity, reason = 0, 'opening_price_at_limit'")),
            'pinned historical replay limit guard changed')
    guard.test = ast.parse('(opening_reason := opening_rejection(quote, side, price)) is not None', mode='eval').body
    guard.body = [_statement('quantity, reason = 0, opening_reason')]
    guard.orelse = limit_guard.orelse
    return {'volume = quote.volume_shares if "volume_shares" in quote else quote.volume': ''}


def _correct_audit():
    return {
        'volume = q.volume_shares if "volume_shares" in q else q.volume': '',
        'assert not bool(q.get("valuation_only", False)) and volume > 0 and q.high != q.low':
            'assert opening_reason is None',
        'assert abs(float(q.open) / q.pre_close - 1) < .095': '',
        'assert "up_limit" not in q or q.open < q.up_limit - 1e-9': '',
        'assert "down_limit" not in q or q.open > q.down_limit + 1e-9': '',
        'assert abs(fill.fill_notional - fill.fill_quantity * price) < 1e-8': '''
assert abs(fill.fill_notional - fill.fill_quantity * price) < 1e-8
opening_reason = opening_rejection(q, fill.side, price)
if opening_reason is not None:
    split_cancel = open_policy is None and any(
        e['kind'] == 'split' and e['symbol'] == fill.ts_code and fill.formation_date < e['ex_date'] <= day
        for e in events)
    assert fill.fill_quantity == 0 and fill.reason == (
        'cancel_pre_split_quantity' if split_cancel else opening_reason)
''',
    }


class _QuoteViews:
    def __init__(self, quotes):
        self.quotes = quotes

    @cached_property
    def normalized(self):
        quotes = self.quotes.copy()
        quotes['trade_date'] = pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')
        return quotes

    @cached_property
    def by_date(self):
        quotes = self.normalized
        assert not quotes.duplicated(['trade_date', 'ts_code']).any()
        return {d: f.set_index('ts_code') for d, f in quotes.groupby('trade_date')}

    @cached_property
    def by_key(self):
        return self.normalized.set_index(['trade_date', 'ts_code'])


_REPLAY_PREPARATION = {
    'quotes = quotes.copy()': '',
    "quotes['trade_date'] = pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')": '',
    "assert not quotes.duplicated(['trade_date', 'ts_code']).any()": '',
    "by_date = {d: f.set_index('ts_code') for d, f in quotes.groupby('trade_date')}": 'by_date = quote_views(quotes).by_date',
}
_AUDIT_PREPARATION = {
    'source = quotes.copy()': '',
    "source['trade_date'] = pd.to_datetime(source.trade_date).dt.strftime('%Y-%m-%d')": '',
    "source = source.set_index(['trade_date', 'ts_code'])": 'source = quote_views(quotes).by_key',
    'actual = actual_orders.get(decision.formation_date, pd.DataFrame(columns=FILL_COLUMNS))':
        'actual = actual_orders.get(decision.formation_date, empty_fills)',
    'actual_orders_today = by_day.get(day, pd.DataFrame(columns=FILL_COLUMNS))':
        'actual_orders_today = by_day.get(day, empty_fills)',
    'actual = marked.get(day, pd.DataFrame(columns=POSITION_COLUMNS))':
        'actual = marked.get(day, empty_positions)',
}
_FILL_ITERATION = ast.parse('by_day.get(day, pd.DataFrame(columns=FILL_COLUMNS)).itertuples()', mode='eval').body


def _scalar_quote_prices(function, variable):
    # Row reads still use the original Series, including optional field membership.
    prices = [node.value for node in ast.walk(function) if isinstance(node, ast.Subscript)
              and isinstance(node.value, ast.Attribute) and node.value.attr == 'loc'
              and isinstance(node.value.value, ast.Name) and node.value.value.id == variable
              and isinstance(node.slice, ast.Tuple) and len(node.slice.elts) == 2
              and isinstance(node.slice.elts[1], ast.Constant) and node.slice.elts[1].value in ('open', 'close')]
    require(len(prices) == 5, 'pinned historical price lookup changed', function=function.name)
    for access in prices:
        access.attr = 'at'


def prepare_account_engine(engine, *quote_frames, policy=None):
    """Reuse indexes of admitted quote frames inside one replay or verification phase."""
    source = Path(engine.replay.__code__.co_filename)
    archive = source.read_bytes() if source == Path(engine.audit.__code__.co_filename) else b''
    if sha256(archive).hexdigest() != ENGINE_SHA256:
        require(policy is None, 'unrecognized historical trend execution engine for corrected opening')
        return engine
    if policy is None:
        # The native daily-bar kernel implements this particular frozen source.
        # Each worker phase owns its views; no cash, signals or decisions enter them.
        frames = {id(q): q for q in quote_frames}
        prepared = {}

        def market(quotes, dates):
            bound = frames.get(id(quotes)) is quotes
            view = prepared.get(id(quotes)) if bound else None
            if view is None or view.dates != dates:
                view = trend_account.PreparedQuotes(quotes, dates)
                if bound:
                    prepared[id(quotes)] = view
            return view

        def replay(quotes, events, dates, decision, **kwargs):
            dates = tuple(str(day)[:10] for day in dates)
            return trend_account.replay(quotes, events, dates, decision, prepared=market(quotes, dates), **kwargs)

        def audit(tables, quotes, events, **kwargs):
            dates = tuple(tables['daily_account'].trade_date.astype(str))
            return trend_account.audit(tables, quotes, events, prepared=market(quotes, dates), **kwargs)

        module = ModuleType(f'{engine.__name__}_prepared')
        module.__dict__.update(vars(engine), replay=replay, audit=audit, prepared_kernel_file=trend_account.__file__)
        return module
    functions = {node.name: node for node in ast.parse(archive).body if isinstance(node, ast.FunctionDef)}
    views = {id(frame): _QuoteViews(frame) for frame in quote_frames}

    def quote_views(frame):
        cached = views.get(id(frame))
        return _QuoteViews(frame) if cached is None else cached

    module = ModuleType(f'{engine.__name__}_prepared')
    module.__dict__.update(vars(engine), __name__=module.__name__, opening_rejection=policy, quote_views=quote_views,
                           empty_fills=pd.DataFrame(columns=engine.FILL_COLUMNS),
                           empty_positions=pd.DataFrame(columns=engine.POSITION_COLUMNS))
    replay_changes = dict(_REPLAY_PREPARATION)
    audit_changes = dict(_AUDIT_PREPARATION)
    if policy is not None:
        replay_changes.update(_correct_replay(functions['replay']))
        audit_changes.update(_correct_audit())
    # The empty default was built even on every session with a nonempty fill group.
    fill_loop, = [node for node in ast.walk(functions['audit'])
                  if isinstance(node, ast.For) and ast.dump(node.iter) == ast.dump(_FILL_ITERATION)]
    fill_loop.iter = ast.parse('by_day.get(day, empty_fills).itertuples()', mode='eval').body
    _scalar_quote_prices(functions['replay'], 'rows')
    _scalar_quote_prices(functions['audit'], 'source')
    for name, changes in (('replay', replay_changes), ('audit', audit_changes)):
        replacement = _StatementReplacement(changes)
        tree = ast.Module(body=[replacement.visit(functions[name])], type_ignores=[])
        require(not replacement.replacements, 'pinned historical account transformation did not match', function=name)
        exec(compile(ast.fix_missing_locations(tree), str(source), 'exec'), module.__dict__)
    return module


def corrected_engine(engine, policy, *quote_frames):
    """Apply the opening proxy to the pinned account."""
    return prepare_account_engine(engine, *quote_frames, policy=policy)


@contextmanager
def priced_account(account, slippage_bps):
    """Use the verified price-only feature of the admitted historical market kernel."""
    from quant_research_signal_runtime.trend_provider import SignalTrend

    field = 'engine'
    if type(account) is SignalTrend and account.market_engine is trend_account and not hasattr(account, 'engine'):
        require(account.mode != 'native' or getattr(account, 'native_decision', None) is not None,
                'historical trend Base cannot price stored books')
        field = 'market_engine'
    original = getattr(account, field, None)
    require(original is trend_account or getattr(original, 'prepared_kernel_file', None) == trend_account.__file__,
            'historical trend account cannot apply the price-only cost policy')
    priced = ModuleType(original.__name__)
    priced.__dict__.update(vars(original), replay=partial(original.replay, slippage_bps=slippage_bps),
                           audit=partial(original.audit, slippage_bps=slippage_bps))
    setattr(account, field, priced)
    try:
        yield
    finally:
        setattr(account, field, original)
