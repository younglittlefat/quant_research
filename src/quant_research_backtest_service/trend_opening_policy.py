"""An opening-price proxy for the byte-pinned historical trend account."""

import ast
from math import isfinite
from pathlib import Path
from types import ModuleType

import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import require


ENGINE_SHA256 = '89659f2e93f29ff95d0178038ba9615981602357d112fec789c2860245862d86'
POLICY = 'trend_observed_open_v1'
DEPTH_LIMITATION = 'opening_first_trade_time_and_available_queue_unverified'

_HALT_FLAGS = ('opening_halt', 'full_session_halt')
_PRICE_FIELDS = ('open', 'observed_open', 'pre_close', 'up_limit', 'down_limit')
_EPSILON = 1e-9


def opening_policy(quotes, dates):
    """Use a first-trade reference and contemporaneous controls for queued orders."""
    require(set((*_HALT_FLAGS, *_PRICE_FIELDS, 'trade_date', 'valuation_only')) <= set(quotes.columns),
            'historical quote table lacks required opening evidence fields')
    sessions = pd.to_datetime(dates)
    labels = pd.to_datetime(quotes.trade_date)
    require(set(sessions) <= set(labels.unique()),
            'historical opening evidence lacks a cohort session')
    evidence = quotes.loc[labels.isin(sessions), [*_HALT_FLAGS, 'valuation_only']]
    require(evidence.notna().all().all() and evidence.valuation_only.eq(evidence.opening_halt).all()
            and (~evidence.full_session_halt | evidence.opening_halt).all(),
            'historical valuation flags disagree with pre-open halt evidence')

    def rejection(quote, side, price):
        halt_status = [quote[field] for field in _HALT_FLAGS]
        if any(pd.isna(value) for value in halt_status):
            return 'opening_halt_status_missing'
        if any(halt_status):
            return 'known_opening_halt'
        opening, observed, previous, upper, lower = (quote[field] for field in _PRICE_FIELDS)
        if not (isfinite(observed) and observed > 0 and abs(observed - opening) <= _EPSILON):
            return 'observed_open_missing_or_mismatch'
        if not (isfinite(upper) and isfinite(lower) and 0 < lower < upper):
            return 'opening_price_band_missing_or_invalid'
        if opening < lower - _EPSILON or opening > upper + _EPSILON:
            return 'observed_open_outside_price_band'
        if not (isfinite(previous) and previous > 0):
            return 'opening_reference_price_missing_or_invalid'
        if abs(opening / previous - 1) >= .095:
            return 'opening_gap_risk_guard'
        if (side == 'buy' and opening >= upper - _EPSILON) or (side == 'sell' and opening <= lower + _EPSILON):
            return 'opening_price_at_directional_limit'
        if price > upper + _EPSILON or price < lower - _EPSILON:
            return 'opening_model_price_outside_band'
        return None

    return rejection


def _statement(source):
    statement, = ast.parse(source).body
    return statement


class _OpeningReplacement(ast.NodeTransformer):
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


def corrected_engine(engine, policy):
    """Replace the two opening guards in the pinned source for this account only."""
    source = Path(engine.replay.__code__.co_filename)
    require(source == Path(engine.audit.__code__.co_filename) and file_hash(source) == ENGINE_SHA256,
            'unrecognized historical trend execution engine for corrected opening')
    functions = {node.name: node for node in ast.parse(source.read_bytes()).body if isinstance(node, ast.FunctionDef)}
    module = ModuleType(f'{engine.__name__}_{POLICY}')
    module.__dict__.update(vars(engine), __name__=module.__name__, opening_rejection=policy)
    for name, changes in (('replay', _correct_replay(functions['replay'])), ('audit', _correct_audit())):
        replacement = _OpeningReplacement(changes)
        tree = ast.Module(body=[replacement.visit(functions[name])], type_ignores=[])
        require(not replacement.replacements, 'pinned historical opening transformation did not match', function=name)
        exec(compile(ast.fix_missing_locations(tree), str(source), 'exec'), module.__dict__)
    return module
