"""EP: accelerated execution kernels stay exact against the frozen pre-EP oracle (EP-6, EP-7)."""
import ast
import json
import math
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from reference_kernels import ROOT, reference
import quant_research.markets.weight_account as wa
import quant_research.markets.weight_integrity as wi
import quant_research_signal_runtime.market as market

SHA = 'c' * 64


# ---------------------------------------------------------------- synthetic markets
def synthetic(seed, *, symbols=10, days=150, rights=False, delisted=True):
    """A small market with suspensions, limit closes, a zero-recovery delisting and, optionally,
    locked valuation rights with a successor quote history that has gaps and starts late."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2024-01-02', periods=days)
    codes = [f'S{i:02d}.SZ' for i in range(symbols)]
    rows = []
    death = dates[int(days*.7)]
    lock = dates[int(days*.4)]
    for code in codes:
        close = 10.+rng.random()*20
        for day in dates:
            prev = close
            close = max(.5, prev*(1+rng.normal(0, .02)))
            open_ = max(.5, prev*(1+rng.normal(0, .01)))
            suspended = rng.random() < .03
            up, down = prev*1.1, prev*.9
            if rng.random() < .02:
                open_ = up  # limit-locked open
            dead = delisted and code == codes[-1] and day >= death
            locked_old = rights and code in codes[:2] and day >= lock
            if dead or locked_old:
                open_ = close = 0.
            rows.append(dict(trade_date=day, ts_code=code, open=float(open_), close=float(close),
                             up_limit=float(up), down_limit=float(down), is_suspended=bool(suspended or dead or locked_old),
                             is_delisted=bool(dead or locked_old), adv20=float(1e9*rng.random()+1e6)))
    prices = pd.DataFrame(rows)
    formations = dates[5:-3:9]
    targets = []
    for formation in formations:
        # Positions in the delisting and the locked old symbols are bought until shortly before
        # those dates and then held through them (zero recovery, locked units, cash rights).
        held = ([codes[-1]] if delisted and formation < death - pd.Timedelta(days=7) else []) + \
               (list(codes[:2]) if rights and formation < lock - pd.Timedelta(days=7) else [])
        live = [c for c in codes if not (delisted and c == codes[-1]) and not (rights and c in codes[:2])]
        chosen = list(rng.choice(live, size=min(len(live), int(rng.integers(3, 7))), replace=False)) + held
        weights = rng.random(len(chosen))
        weights = weights/weights.sum()*float(rng.choice([1., .95, .7]))
        targets += [(formation, str(c), float(w)) for c, w in zip(chosen, weights)]
    targets = pd.DataFrame(targets, columns=['formation_date', 'ts_code', 'target_weight'])
    extra = {}
    if rights:
        quotes = []
        for successor, start in (('R0.SZ', 0), ('R1.SZ', 3)):
            price = 7.+rng.random()
            for day in dates[dates >= lock][start:]:
                price = max(.5, price*(1+rng.normal(0, .02)))
                if rng.random() < .15:
                    continue  # missing successor print: carry the last known close
                quotes.append(dict(trade_date=day, ts_code=successor, open=float(price*(1+rng.normal(0, .005))), close=float(price)))
        extra = dict(raw=pd.DataFrame(quotes), lock=lock, anchor=dates[int(days*.4)-2], codes=codes[:2], dates=dates)
    return prices, targets, extra


def kwargs(module, extra):
    if not extra:
        return {}
    rights = tuple(module.LockedValuationRight(f'right-{i}', old, succ, str(extra['lock'].date()), str(extra['anchor'].date()),
                                               factor, close, SHA)
                   for i, (old, succ, factor, close) in enumerate(((extra['codes'][0], 'R0.SZ', .37, 7.5),
                                                                    (extra['codes'][1], 'R1.SZ', 1.9, 8.25))))
    dates = extra['dates']
    record, ex = dates[dates > extra['lock']][10], dates[dates > extra['lock']][14]
    cash = (module.SegregatedCashRight('cash-0', extra['codes'][0], str(record.date()), str(record.date()), str(ex.date()), .12, SHA),)
    return dict(valuation_rights=rights, valuation_quotes=extra['raw'], segregated_cash_rights=cash)


def equal(left, right):
    assert len(left) == len(right)
    for a, b in zip(left, right):
        if isinstance(a, pd.DataFrame):
            pd.testing.assert_frame_equal(a, b, check_exact=True)
        else:
            frames = {k for k, v in a.items() if isinstance(v, pd.DataFrame)}
            assert frames == {k for k, v in b.items() if isinstance(v, pd.DataFrame)}
            for k in frames:
                pd.testing.assert_frame_equal(a[k], b[k], check_exact=True)
            plain = lambda d: json.dumps({k: v for k, v in d.items() if k not in frames}, sort_keys=True, default=str)
            assert plain(a) == plain(b)


def both(seed, *, rights, cost=20, lag=1, prepared=False, **market_options):
    ref = reference().account
    prices, targets, extra = synthetic(seed, rights=rights, **market_options)
    new_kw, old_kw = kwargs(wa, extra), kwargs(ref, extra)
    if prepared:
        new_kw['prepared'], old_kw['prepared'] = wa.PreparedWeightMarket(prices), ref.PreparedWeightMarket(prices)
    common = dict(cost_bps=cost, declared_aum=1e8, return_integrity=True, execution_lag=lag)
    new = wa.simulate_weight_target_portfolio(prices, targets, **common, **new_kw)
    old = ref.simulate_weight_target_portfolio(prices, targets, **common, **old_kw)
    return new, old, prices, targets, extra


# ---------------------------------------------------------------- EP-A3: kernels exact against the oracle
@pytest.mark.parametrize('seed', range(6))
@pytest.mark.parametrize('rights', [False, True])
def test_engine_matches_reference_on_synthetic_markets(seed, rights):
    new, old, prices, targets, extra = both(seed, rights=rights, cost=[0, 20, 60][seed % 3], lag=1+seed % 2,
                                            prepared=seed % 2 == 0)
    equal(new, old)
    # The scenario must actually exercise the rare paths it is meant to cover.
    daily, holdings, trades, integrity = new
    dead = prices.ts_code.iloc[-1]
    assert holdings[holdings.ts_code.eq(dead) & holdings.shares.gt(0)].trade_date.max() > \
        prices[prices.ts_code.eq(dead) & prices.is_delisted].trade_date.min()
    if rights:
        locked = holdings[holdings.ts_code.isin(extra['codes']) & holdings.trade_date.ge(extra['lock'])]
        assert locked.shares.gt(0).any() and locked.valuation_stale_days.gt(0).any()
        assert integrity['segregated_cash_rights'].amount_cny.gt(0).any()
        assert trades.reason.eq('locked_valuation_right').any()


def test_repeated_accounts_reuse_invariant_views_and_stay_exact(monkeypatch):
    prices, targets, extra = synthetic(11, rights=True)
    calls = []
    original = wa._derive_locked_valuation
    monkeypatch.setattr(wa, '_derive_locked_valuation', lambda *a, **k: calls.append(1) or original(*a, **k))
    wa.clear_invariant_cache()
    prepared = wa.PreparedWeightMarket(prices)
    first = wa.simulate_weight_target_portfolio(prices, targets, cost_bps=20, declared_aum=1e8, return_integrity=True,
                                                prepared=prepared, **kwargs(wa, extra))
    second = wa.simulate_weight_target_portfolio(prices, targets, cost_bps=60, declared_aum=1e8, return_integrity=True,
                                                 prepared=prepared, **kwargs(wa, extra))
    assert len(calls) == 1, 'an account-invariant view was rebuilt for a second account'
    ref = reference().account
    for result, cost in ((first, 20), (second, 60)):
        old = ref.simulate_weight_target_portfolio(prices, targets, cost_bps=cost, declared_aum=1e8, return_integrity=True,
                                                   **kwargs(ref, extra))
        equal(result, old)
    # Mutating a returned view never leaks into the next account.
    args = tuple(kwargs(wa, extra).values())
    view = wa.prepare_locked_valuation(prices, *args)
    view.loc[:, 'close'] = -1.
    again = wa.prepare_locked_valuation(prices, *args)
    assert (again.close >= 0).all() and len(calls) == 1


def test_content_keyed_results_are_copies_and_follow_content():
    from test_weight_locked_old_mark import market as board_market, event as board_event
    prices, event = board_market(), board_event()
    first = wa.prepare_share_exchange_prices(prices, [event])
    first.loc[:, 'close'] = -1.
    again = wa.prepare_share_exchange_prices(prices, [event])
    assert (again.close >= 0).all()
    marks = wi.validate_share_exchange_marks(again, [event])
    marks['status'] = 'tampered'
    assert wi.validate_share_exchange_marks(again, [event])['status'] == 'passed'
    again.loc[again.ts_code.eq('OLD') & again.trade_date.eq(pd.Timestamp('2025-05-27')), 'close'] = 0.
    with pytest.raises(wi.ExecutionIntegrityError, match='SHARE_EXCHANGE_MARK_AUDIT'):
        wi.validate_share_exchange_marks(again, [event])  # changed content is checked afresh
    synthetic_prices, targets, _ = synthetic(4, rights=False)
    one = wa.locked_target_coverage(synthetic_prices, targets, synthetic_prices, ())
    one['audit_rows'][0]['covered'] = 'tampered'
    two = wa.locked_target_coverage(synthetic_prices, targets, synthetic_prices, ())
    assert two['audit_rows'][0]['covered'] is True and two == wi.validate_target_execution_coverage(
        synthetic_prices, targets, required_fields=('open',))


def test_locked_valuation_view_matches_reference():
    prices, _, extra = synthetic(5, rights=True)
    ref = reference().account
    new = wa._derive_locked_valuation(prices, *kwargs(wa, extra).values())
    old = ref.prepare_locked_valuation(prices, *kwargs(ref, extra).values())
    pd.testing.assert_frame_equal(new, old, check_exact=True)


def test_share_exchange_fixtures_match_reference():
    from test_weight_share_exchange import market as exchange_market
    from test_weight_locked_old_mark import market as board_market
    ref = reference().account
    cases = [
        (exchange_market(), [('2025-02-28', 'OLD', .6), ('2025-02-28', 'NEW', .2), ('2025-03-03', 'OLD', 0.), ('2025-03-03', 'NEW', .1)],
         lambda m: m.ShareExchange('haitong-2025', 'OLD', 'NEW', '2025-03-03', '2025-03-04', '2025-03-17', 5., 2., .62, 'a'*64)),
        (board_market(), [('2025-05-23', 'OLD', .5), ('2025-05-26', 'OLD', 0.)],
         lambda m: m.ShareExchange('board', 'OLD', 'BOARD', '2025-05-26', '2025-05-27', '2025-07-18', 2., 1., 1., 'b'*64, 20.)),
    ]
    for prices, rows, event in cases:
        targets = pd.DataFrame(rows, columns=['formation_date', 'ts_code', 'target_weight'])
        for cost, lag in ((0, 1), (20, 2)):
            new = wa.simulate_weight_target_portfolio(prices, targets, cost_bps=cost, declared_aum=1e8, return_integrity=True,
                                                      execution_lag=lag, share_exchanges=[event(wa)])
            old = ref.simulate_weight_target_portfolio(prices, targets, cost_bps=cost, declared_aum=1e8, return_integrity=True,
                                                       execution_lag=lag, share_exchanges=[event(ref)])
            equal(new, old)


def _outcome(call):
    try:
        return 'passed', json.dumps(call(), sort_keys=True, default=str)
    except Exception as error:  # the same failure: type, message and context
        return type(error).__name__, str(error), repr(getattr(error, 'args', ()))


def test_locked_valuation_audit_matches_reference_on_tampered_books():
    from copy import deepcopy
    ref = reference().account
    prices, targets, extra = synthetic(13, rights=True)
    new_kw, old_kw = kwargs(wa, extra), kwargs(ref, extra)
    daily, holdings, trades, integrity = wa.simulate_weight_target_portfolio(
        prices, targets, cost_bps=20, declared_aum=1e8, return_integrity=True, **new_kw)
    book = {'daily_equity': daily, 'holdings': holdings, 'trade_ledger': trades,
            'segregated_cash_rights': integrity['segregated_cash_rights']}
    cases = [book]
    scaled = deepcopy(book)  # marks stay consistent, so only quantity conservation can fail
    row = scaled['holdings'].index[scaled['holdings'].ts_code.ne(extra['codes'][0])][50]
    scaled['holdings'].loc[row, ['shares', 'market_value']] *= 1.001
    cases.append(scaled)
    filled = deepcopy(book)
    traded = filled['trade_ledger'].index[filled['trade_ledger'].fill_quantity.ne(0)][3]
    filled['trade_ledger'].loc[traded, 'fill_quantity'] *= 1.5
    cases.append(filled)
    repeated = deepcopy(book)
    repeated['holdings'] = pd.concat([repeated['holdings'], repeated['holdings'].iloc[[60]]], ignore_index=True)
    cases.append(repeated)
    outcomes = []
    for case in cases:
        new = _outcome(lambda: wa.audit_locked_valuation(case, prices, *new_kw.values()))
        old = _outcome(lambda: ref.audit_locked_valuation(case, prices, *old_kw.values()))
        assert new == old
        outcomes.append(new[0])
    assert outcomes[0] == 'passed' and outcomes[1:3] == ['ExecutionIntegrityError']*2 and outcomes[3] != 'passed'


def test_shared_successor_audit_matches_reference_on_tampered_books():
    from copy import deepcopy
    from test_fsta_shared_successor import example
    import quant_research.core.share_exchange_audit as successor
    ref = reference().successor
    account, book, _, _ = example()
    cases = [book]
    for field in ('position_adjustment', 'noncash_transfer_cny', 'shares'):
        changed = deepcopy(book)
        held = changed['holdings']
        held.loc[held.trade_date.eq(pd.Timestamp('2026-10-29')) & held.ts_code.eq('NEW'), field] *= .5
        cases.append(changed)
    filled = deepcopy(book)
    filled['trade_ledger'].loc[filled['trade_ledger'].fill_quantity.ne(0).idxmax(), 'fill_quantity'] *= 1.5
    cases.append(filled)
    outcomes = []
    for case in cases:
        new = _outcome(lambda: successor.audit_weight_shared_successor(case, account.prices, account.share_exchanges))
        old = _outcome(lambda: ref.audit_weight_shared_successor(case, account.prices, account.share_exchanges))
        assert new == old
        outcomes.append(new[0])
    assert outcomes[0] == 'passed' and all(o != 'passed' for o in outcomes[1:])


def _ledgers():
    (daily, _, trades, _), *_ = both(3, rights=False)
    yield trades, daily.cash_weight
    yield trades.drop(columns=['price']), daily.cash_weight
    broken = trades.copy(deep=True)
    broken.loc[broken.index[::7], 'cumulative_fill_quantity'] += 1.
    broken.loc[broken.index[::5], 'fill_notional'] *= 1.01
    broken.loc[broken.index[::11], 'price'] = np.nan
    yield broken, daily.cash_weight
    yield trades.assign(method_id=np.where(np.arange(len(trades)) % 2, 'm1', 'm2')), daily.cash_weight
    yield trades.iloc[:0], daily.cash_weight
    yield trades.drop(columns=['remaining_notional']), daily.cash_weight
    yield trades, pd.Series([-1.]+list(daily.cash_weight))


def test_ledger_validator_matches_reference():
    ref = reference().account
    for trades, cash in _ledgers():
        new = wa.validate_one_shot_ledger(trades, cash_values=cash)
        old = ref.validate_one_shot_ledger(trades, cash_values=cash)
        assert json.dumps(new, sort_keys=True, default=str) == json.dumps(old, sort_keys=True, default=str)


def test_target_coverage_matches_reference():
    ref = reference().integrity
    prices, targets, _ = synthetic(7, rights=False)
    gaps = prices.drop(prices.index[::13]).reset_index(drop=True)
    gaps.loc[gaps.index[::17], 'open'] = 0.
    gaps.loc[gaps.index[::19], 'open'] = np.nan
    for frame in (prices, gaps):
        for strict in (False, True):
            new = old = None
            try:
                new = wi.validate_target_execution_coverage(frame, targets, strict=strict)
            except wi.ExecutionIntegrityError as error:
                new = ('error', error.code if hasattr(error, 'code') else str(error), str(error))
            try:
                old = ref.validate_target_execution_coverage(frame, targets, strict=strict)
            except ref.ExecutionIntegrityError as error:
                old = ('error', error.code if hasattr(error, 'code') else str(error), str(error))
            assert json.dumps(new, sort_keys=True, default=repr) == json.dumps(old, sort_keys=True, default=repr)


def test_position_coverage_matches_reference():
    ref = reference().integrity
    prices, _, _ = synthetic(9, rights=False)
    day = prices.trade_date.iloc[-1]
    rows = prices[prices.trade_date.eq(day)].set_index('ts_code')
    rows.loc[rows.index[1], 'close'] = np.nan
    cases = [{rows.index[0]: 2.}, {rows.index[1]: 1.}, {'MISSING': 1.}, {rows.index[-1]: 3., rows.index[2]: 0.}, {}]
    for positions in cases:
        results = []
        for module in (wi, ref):
            try:
                results.append(module.require_position_price_coverage(rows, positions, price_field='close', trade_date=day))
            except module.ExecutionIntegrityError as error:
                results.append(('error', str(error)))
        assert json.dumps(results[0], sort_keys=True, default=str) == json.dumps(results[1], sort_keys=True, default=str)


def test_board_execution_marks_match_reference():
    from test_signal_market import inputs
    ref = reference().market
    prices, events, history = inputs()
    others = prices.assign(ts_code='KEEP', open=3., close=3.5)
    prices = pd.concat([prices, others], ignore_index=True).sample(frac=1, random_state=3).reset_index(drop=True)
    new = market.board_execution_marks(prices, events, history, end=prices.trade_date.max())
    old = ref.board_execution_marks(prices, events, history, end=prices.trade_date.max())
    for a, b in zip(new, old):
        pd.testing.assert_frame_equal(a, b, check_exact=True)


# ---------------------------------------------------------------- EP-A4: performance gate and hot-path rules
def test_account_kernel_is_at_least_three_times_faster_than_reference():
    ref = reference().account
    prices, targets, extra = synthetic(21, symbols=40, days=500, rights=True)
    timings = {}
    for name, module in (('new', wa), ('old', ref)):
        prepared = module.PreparedWeightMarket(prices)
        call = lambda: module.simulate_weight_target_portfolio(prices, targets, cost_bps=20, declared_aum=1e8,
                                                               return_integrity=True, prepared=prepared, **kwargs(module, extra))
        call()  # warm the shared day lookups, as a cohort's later accounts are
        begin = time.perf_counter(); call(); timings[name] = time.perf_counter()-begin
    assert timings['new']*3 <= timings['old'], timings


HOT = {
    'src/quant_research/markets/weight_account.py': {'simulate_weight_target_portfolio', '_derive_locked_valuation',
                                                     'validate_one_shot_ledger', 'audit_locked_valuation'},
    'src/quant_research/core/share_exchange_audit.py': {'audit_weight_shared_successor'},
    'src/quant_research/markets/weight_integrity.py': {'require_position_price_coverage', 'validate_target_execution_coverage'},
    'src/quant_research_signal_runtime/market.py': {'board_execution_marks'},
    # EP phase 2 (record section 8): the cash, trend and stock-input engines.
    'src/quant_research/markets/cash_account.py': {'replay', 'held', 'recount'},
    'src/quant_research/markets/trend_account.py': {'replay', 'audit', '_quote_records', '_event_days', '_rows_by'},
    'src/quant_research/adapters/market_inputs.py': {'stock_actions', 'load_stock_market'},
    # Trend pilot (docs/research-framework/trend-pilot-20261108.md): the public trend provider.
    'src/quant_research_signal_runtime/trend_provider.py': {'replay', 'preflight', '_check', '_closes'},
}


TIME_AXES = {'calendar', 'dates', 'days', 'active'}
INDEXERS = {'loc', 'at', 'iloc', 'iat'}


def _row_wise(loop, nested):
    """A loop over sessions, rows or groups, or any loop inside another loop."""
    it = loop.iter
    base = it.value if isinstance(it, ast.Subscript) else it
    return (nested or (isinstance(base, ast.Name) and base.id in TIME_AXES) or
            (isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and
             it.func.attr in {'iterrows', 'itertuples', 'groupby'}))


def _violations(function):
    """Per-row pandas access: iterrows, apply(axis=1) or an indexer inside a row-wise loop.

    Per-event or per-right loops may index whole frames; loops over sessions, rows, groups
    or nested loops must use precomputed dicts or arrays (EP-3)."""
    found = []
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute) and node.attr == 'iterrows':
            found.append(('iterrows', node.lineno))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'apply' and \
                any(k.arg == 'axis' and getattr(k.value, 'value', None) in (1, 'columns') for k in node.keywords):
            found.append(('apply(axis=1)', node.lineno))

    def visit(node, depth):
        loops = []
        if isinstance(node, (ast.For, ast.AsyncFor)):
            loops = [(node, node.body + node.orelse)]
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            parts = [node.elt] if hasattr(node, 'elt') else [node.key, node.value]
            loops = [(g, parts + g.ifs) for g in node.generators]
        for loop, body in loops:
            if _row_wise(loop, depth > 0):
                for part in body:
                    for sub in ast.walk(part):
                        if isinstance(sub, ast.Subscript) and isinstance(sub.value, ast.Attribute) and sub.value.attr in INDEXERS:
                            found.append(('indexer in row-wise loop', sub.lineno))
        for child in ast.iter_child_nodes(node):
            visit(child, depth + (1 if loops else 0))

    visit(function, 0)
    return sorted(set(found))


def test_hot_paths_have_no_row_wise_pandas():
    bad = {}
    for path, names in HOT.items():
        tree = ast.parse((ROOT/path).read_text(encoding='utf-8'))
        functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        assert names <= set(functions), (path, names-set(functions))
        for name in names:
            if found := _violations(functions[name]):
                bad[f'{path}:{name}'] = found
    assert not bad, bad


def test_concurrent_account_tables_commit_only_with_the_manifest(tmp_path, monkeypatch):
    """EP-4: tables are written concurrently under final names; the manifest is the commit point."""
    from quant_research.adapters.storage import RunStore
    from quant_research.core.experiment import EvidenceError
    tables = {name: pd.DataFrame({'x': np.arange(5.)+i}) for i, name in enumerate(('a', 'b', 'c', 'd'))}
    store = RunStore(tmp_path/'cache')
    manifest = store.save_account('one', tables, {'identity': 1}, {'status': 'passed'})
    assert list(manifest['tables']) == list(tables)
    loaded, _ = store.load_account('one', {'identity': 1}, required=True)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(loaded[name], frame, check_exact=True)
    original_open = type(tmp_path).open
    def failing(path, *args, **kwargs):
        if path.name == 'c.parquet':
            raise OSError('NAS write unavailable')
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(type(tmp_path), 'open', failing)
    with pytest.raises(OSError, match='NAS write unavailable'):
        store.save_account('two', tables, {'identity': 2}, {'status': 'passed'})
    monkeypatch.undo()
    assert not (store.root/'accounts/two/manifest.json').exists()
    assert store.load_account('two', {'identity': 2}) is None
    (store.root/'accounts/one/b.parquet').write_bytes(b'partial')
    with pytest.raises(EvidenceError, match='corrupted'):
        store.load_account('one', {'identity': 1}, required=True)


def _tiny_job(index=0):
    import parallel_accounts_fixture as fixture
    from quant_research import runner
    from quant_research.core.experiment import canonical_hash
    adapter = fixture.TinyAdapter()
    targets = pd.DataFrame({'formation_date': pd.to_datetime(['2024-01-01']*2), 'ts_code': ['A', 'B'],
                            'target_weight': [0.5, 0.5]})
    details = {'receipt': pd.DataFrame({'formation_date': pd.to_datetime(['2024-01-01']), 'source_qualified': [2]}),
               'decisions': [pd.Timestamp('2024-01-01')]}
    identity = runner.account_identity(adapter, targets, details, cost=1.+index, delay=1, withdrawal=False,
                                       computation_files={'lanes/fixture.py': 'f'*64})
    return adapter, canonical_hash(identity), identity, targets, details, dict(cost=1.+index, delay=1, withdrawal=False)


def test_background_verification_keeps_books_reference_and_publish(tmp_path):
    """EP-4: readback and publish run in order in the background, before any result is used."""
    from quant_research import runner
    from quant_research.adapters.storage import RunStore, event_streams
    adapter, account_id, identity, targets, details, arguments = _tiny_job()
    serial = runner.execute_account(adapter, RunStore(tmp_path/'serial'), RunStore(tmp_path/'e1'), account_id, identity,
                                    targets, details, **arguments, shared_cache=str(tmp_path/'shared1'))
    queue = runner._AccountVerification()
    with event_streams():
        queued = runner.execute_account(adapter, RunStore(tmp_path/'queued'), RunStore(tmp_path/'e2'), account_id, identity,
                                        targets, details, **arguments, shared_cache=str(tmp_path/'shared2'),
                                        verification=queue)
        # A second job for the same account waits for its own check, then reads the saved book.
        again = runner.execute_account(adapter, RunStore(tmp_path/'queued'), RunStore(tmp_path/'e2'), account_id, identity,
                                       targets, details, **arguments, shared_cache=str(tmp_path/'shared2'),
                                       verification=queue)
        queue.close()
    assert queued[1] == serial[1] and again[1]['cache_origin'] == 'run'
    pd.testing.assert_frame_equal(queued[0]['daily_equity'], serial[0]['daily_equity'], check_exact=True)
    assert (tmp_path/'shared2'/'accounts'/account_id/'manifest.json').is_file()
    stages = [json.loads(x).get('stage') for x in (tmp_path/'e2'/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    assert {'account_readback', 'account_cache_publish'} <= set(stages)


def test_background_readback_failure_stops_the_campaign(tmp_path, monkeypatch):
    from quant_research import runner
    from quant_research.adapters.storage import RunStore
    from quant_research.core.experiment import EvidenceError
    adapter, account_id, identity, targets, details, arguments = _tiny_job(1)
    original = RunStore.load_account
    def corrupt(self, name, identity=None, *, required=False):
        loaded = original(self, name, identity, required=required)
        if loaded is not None and required:  # the readback after a write
            tables, manifest = loaded
            tables['daily_equity'] = tables['daily_equity'].assign(nav=tables['daily_equity'].nav+1e-9)
        return loaded
    monkeypatch.setattr(RunStore, 'load_account', corrupt)
    queue = runner._AccountVerification()
    runner.execute_account(adapter, RunStore(tmp_path/'run'), RunStore(tmp_path/'events'), account_id, identity,
                           targets, details, **arguments, verification=queue)
    with pytest.raises(AssertionError):
        queue.wait()
    queue.close()
    with runner._verification_scope(True) as scoped:
        scoped.submit('x', lambda: (_ for _ in ()).throw(EvidenceError('persistence', 'late failure')))
        with pytest.raises(EvidenceError, match='late failure'):
            scoped.wait()


def test_event_journal_stays_open_only_inside_its_scope(tmp_path):
    """EP-4: every event is on disk immediately; the journal closes when the scope ends."""
    from quant_research.adapters.storage import RunStore, event_streams
    store = RunStore(tmp_path/'run')
    store.event('outside', n=0)
    with event_streams():
        with event_streams():  # nested scopes share the outer journals
            for n in range(1, 4):
                store.event('inside', n=n)
                lines = (tmp_path/'run/events.jsonl').read_text(encoding='utf-8').splitlines()
                assert json.loads(lines[-1])['n'] == n  # flushed before the next event
    store.event('after', n=4)
    rows = [json.loads(x) for x in (tmp_path/'run/events.jsonl').read_text(encoding='utf-8').splitlines()]
    assert [r['n'] for r in rows] == [0, 1, 2, 3, 4]
    (tmp_path/'run').rename(tmp_path/'moved')  # no handle is left open


def test_quotes_match_reference_with_and_without_optional_fields():
    ref = reference().account
    prices, _, _ = synthetic(2, rights=False)
    rows = prices[prices.trade_date.eq(prices.trade_date.iloc[0])].set_index('ts_code')
    for frame in (rows, rows.drop(columns=['up_limit', 'adv20']), rows.assign(adv20=np.nan)):
        assert wa._quotes_for_rows(frame) == ref._quotes_for_rows(frame) or \
            repr(wa._quotes_for_rows(frame)) == repr(ref._quotes_for_rows(frame))


def test_tracked_text_has_no_control_characters():
    """Interpreted backslash escapes once corrupted UNC paths in docs; frozen tools history is exempt."""
    files = subprocess.check_output(['git', 'ls-files', 'AGENTS.md', 'README.md', 'docs', 'src', 'tests', 'reports'],
                                    cwd=ROOT, text=True).split()
    bad = []
    for name in files:
        if not name.endswith(('.md', '.py', '.json', '.ps1', '.txt', '.toml', '.yaml', '.yml')):
            continue
        data = (ROOT/name).read_bytes()
        if re.search(rb'[\x00-\x08\x0b\x0c\x0e-\x1f]', data):
            bad.append(name)
    assert not bad, bad
