import pandas as pd
import pytest

from quant_research.markets.weight_account import (
    ShareExchange, ExecutionQuote, FrozenOrder, _release_share_exchange,
    simulate_weight_target_portfolio, validate_one_shot_ledger,
)
from quant_research.markets.weight_integrity import ExecutionIntegrityError, validate_noncash_transfers


def event():
    return ShareExchange('haitong-2025', 'OLD', 'NEW', '2025-03-03',
                         '2025-03-04', '2025-03-17', 5., 2., .62, 'a' * 64)


def market():
    rows = []
    for d in ['2025-02-28', '2025-03-03', '2025-03-04', '2025-03-05',
              '2025-03-14', '2025-03-17', '2025-03-18']:
        for code, price in [('OLD', 31. if d <= '2025-03-03' else 0.), ('NEW', 20.)]:
            rows.append(dict(trade_date=pd.Timestamp(d), ts_code=code, open=price,
                close=price, is_suspended=code == 'OLD' and price == 0,
                is_delisted=code == 'OLD' and price == 0, adv20=1e12,
                up_limit=float('inf'), down_limit=-float('inf')))
    return pd.DataFrame(rows)


def test_locked_rights_incumbent_fill_release_and_value_conservation():
    prices = market(); original = prices.copy(deep=True)
    targets = pd.DataFrame([('2025-02-28', 'OLD', .6), ('2025-02-28', 'NEW', .2),
                            ('2025-03-03', 'OLD', 0.), ('2025-03-03', 'NEW', .1)],
                           columns=['formation_date', 'ts_code', 'target_weight'])
    daily, holdings, ledger, audit = simulate_weight_target_portfolio(prices, targets,
        cost_bps=0, declared_aum=1e8, return_integrity=True, share_exchanges=[event()])
    pd.testing.assert_frame_equal(prices, original)
    assert daily.nav.eq(1.).all()
    fills = ledger[ledger.fill_quantity.ne(0)]
    assert not ((fills.ts_code == 'OLD') & (fills.trade_date >= pd.Timestamp('2025-03-04'))).any()
    incumbent = fills[(fills.ts_code == 'NEW') & (fills.trade_date == pd.Timestamp('2025-03-04'))]
    assert incumbent.fill_notional.sum() == pytest.approx(-1e7)
    unlocked = fills[(fills.ts_code == 'NEW') & (fills.trade_date == pd.Timestamp('2025-03-17'))]
    assert unlocked.fill_notional.sum() == pytest.approx(-6e7)
    assert unlocked.source_order_id.notna().all()
    assert ledger[(ledger.ts_code == 'OLD') & ledger.status.eq('cancelled')].cancelled_quantity.sum() == pytest.approx(-6e7 / 31)
    transfer = holdings[holdings.trade_date == pd.Timestamp('2025-03-17')]
    assert transfer.noncash_transfer_cny.sum() == pytest.approx(0.)
    assert transfer.set_index('ts_code').loc['OLD', 'shares'] == 0.
    assert transfer.set_index('ts_code').loc['NEW', 'market_value'] == pytest.approx(1e7)
    assert audit['noncash_transfer_audit']['events'] == 1
    assert audit['status'] == 'passed'
    assert validate_one_shot_ledger(ledger, cash_values=daily.cash_weight)['status'] == 'passed'


def test_partial_old_sell_only_remaining_converts_and_second_call_cannot_duplicate():
    e = event(); old_quantity = 60. / e.old_factor
    old = FrozenOrder('sell-old', 'formation', pd.Timestamp('2025-03-03'), pd.Timestamp('2025-03-04'),
        'OLD', 'sell', -80. / e.old_factor, 31., -80. / e.old_factor * 31.,
        -40. / e.old_factor, cumulative_fill_quantity=-40. / e.old_factor)
    pos = {'OLD': old_quantity, 'NEW': 10. / e.new_factor}
    quotes = {'OLD': ExecutionQuote(31., 31., is_suspended=True), 'NEW': ExecutionQuote(20., 20.)}
    pending, closed, adjusts, transfer = _release_share_exchange(e, pos, [old], pd.Timestamp('2025-03-17'), quotes)
    assert pos['NEW'] == pytest.approx((10. + 60. * .62) / e.new_factor)
    assert pending[0].requested_quantity == pytest.approx(-40. * .62 / e.new_factor)
    assert pending[0].cumulative_fill_quantity == 0
    assert closed[0]['cumulative_fill_quantity'] == pytest.approx(-40. / e.old_factor)
    assert closed[0]['cancelled_quantity'] == pytest.approx(-40. / e.old_factor)
    before = dict(pos)
    second = _release_share_exchange(e, pos, pending, pd.Timestamp('2025-03-18'), quotes)
    assert pos == before and len(second[0]) == 1
    assert sum(transfer.values()) == 0


def test_delayed_old_buy_expires_without_trading_rights():
    target = pd.DataFrame([('2025-02-28', 'OLD', 1.)], columns=['formation_date', 'ts_code', 'target_weight'])
    daily, holdings, ledger = simulate_weight_target_portfolio(market(), target,
        cost_bps=20, declared_aum=1e8, execution_lag=2, share_exchanges=[event()])
    assert ledger.fill_quantity.eq(0).all()
    assert ledger.reason.eq('old_share_exchange').all()
    assert daily.cash_weight.eq(1).all()
    assert ledger.iloc[0].trade_date == pd.Timestamp('2025-03-04')


def test_missing_same_day_quote_and_duplicate_event_fail_closed():
    target = pd.DataFrame([('2025-02-28', 'OLD', 1.)], columns=['formation_date', 'ts_code', 'target_weight'])
    with pytest.raises(ExecutionIntegrityError, match='SHARE_EXCHANGE_MARK_MISSING'):
        p = market(); p = p[~(p.ts_code.eq('NEW') & p.trade_date.eq(pd.Timestamp('2025-03-04')))]
        simulate_weight_target_portfolio(p, target, cost_bps=0, share_exchanges=[event()])
    with pytest.raises(ExecutionIntegrityError, match='SHARE_EXCHANGE_DUPLICATE'):
        simulate_weight_target_portfolio(market(), target, cost_bps=0, share_exchanges=[event(), event()])
    with pytest.raises(ExecutionIntegrityError, match='SHARE_EXCHANGE_INVALID'):
        ShareExchange('x', 'OLD', 'NEW', '2025-03-03', '2025-03-04', '2025-03-17', 5., 2., .62, '')


def test_default_no_events_preserves_existing_output():
    target = pd.DataFrame([('2025-02-28', 'NEW', .5)], columns=['formation_date', 'ts_code', 'target_weight'])
    a = simulate_weight_target_portfolio(market(), target, cost_bps=20, declared_aum=1e8, return_integrity=True)
    b = simulate_weight_target_portfolio(market(), target, cost_bps=20, declared_aum=1e8, return_integrity=True, share_exchanges=[])
    for old, new in zip(a[:3], b[:3]): pd.testing.assert_frame_equal(old, new)
    assert a[3] == b[3] and 'noncash_transfer_cny' not in a[1]


def test_transfer_audit_rejects_cash_or_created_value():
    rows = pd.DataFrame([dict(trade_date='2025-03-17', event_id='x', ts_code=c,
                            position_adjustment=q, noncash_transfer_cny=v, cash_delta=0.)
                         for c, q, v in [('OLD', -10., -100.), ('NEW', 20., 100.)]])
    assert validate_noncash_transfers(rows)['status'] == 'passed'
    rows.loc[1, 'noncash_transfer_cny'] = 101.
    with pytest.raises(ExecutionIntegrityError, match='NONCASH_TRANSFER_UNBALANCED'):
        validate_noncash_transfers(rows)


def test_period_attribution_removes_non_cash_transfer(tmp_path):
    from quant_research.continuity.period_coverage import analyze
    prices = market()
    target = pd.DataFrame([('2025-02-28', 'OLD', .6), ('2025-02-28', 'NEW', .2)], columns=['formation_date', 'ts_code', 'target_weight'])
    daily, holdings, ledger = simulate_weight_target_portfolio(prices, target, cost_bps=0, declared_aum=1e8, share_exchanges=[event()])
    plan = {'sessions': list(daily.trade_date.astype(str).str[:10]), 'as_of': '2025-03-18', 'regimes': [], 'plan_sha256': 'fixture'}
    result = analyze({'daily_equity': daily, 'holdings': holdings, 'trade_ledger': ledger}, {'initial_cash': 1e8}, plan)
    assert all(abs(v) < 1e-6 for v in result['periods']['continuous']['asset_pnl_cny'].values())


def test_fsta_admits_exact_source_bytes_and_rechecks_original_book(tmp_path):
    import hashlib
    import json
    from quant_research.lanes.fsta import FSTAResearch, LANE
    from quant_research.core.experiment import EvidenceError
    evidence = tmp_path / 'evidence.txt'; evidence.write_text('frozen fixture evidence')
    def ref(p): return {'path':str(p), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    source = tmp_path / 'source.json'; facts = dict(event().__dict__); facts.pop('source_sha256')
    source.write_text(json.dumps({'schema':'share_exchange_source_v1',
        'valuation_policy':'same_day_new_quote_locked_right_v1',
        'events':[facts], 'evidence_refs':[ref(evidence)]}))
    adapter = FSTAResearch.__new__(FSTAResearch); adapter.prices = market(); adapter.sources = {}
    adapter.initial_cash = 1e8; adapter.lane = LANE
    reference = ref(source); adapter.admit_share_exchange_source(reference)
    assert adapter.sources['share_exchange_source'] == reference['sha256']
    target = pd.DataFrame([('2025-02-28', 'OLD', .6), ('2025-02-28', 'NEW', .2),
                           ('2025-03-03', 'OLD', 0.), ('2025-03-03', 'NEW', .1)],
                          columns=['formation_date','ts_code','target_weight'])
    tables, audit = adapter.replay(target, {'receipt':pd.DataFrame()}, cost=1., delay=1,
                                   withdrawal=False, account_id='fixture')
    assert audit['status'] == 'passed'
    assert audit['engine_integrity']['noncash_transfer_audit']['status'] == 'passed'
    assert adapter.audit(tables, target, cost=1.)['status'] == 'passed'
    source.write_text(source.read_text()+' ')
    with pytest.raises(EvidenceError): adapter.admit_share_exchange_source(reference)


def test_rights_price_extension_never_weakens_other_zero_quote_guard():
    from quant_research.markets.weight_account import prepare_share_exchange_prices
    from quant_research.markets.weight_integrity import require_position_price_coverage
    p = market().drop(columns='is_delisted')
    p = pd.concat([p, pd.DataFrame([dict(trade_date=pd.Timestamp('2025-03-04'), ts_code='UNRESOLVED',
                                       open=0., close=0., is_suspended=True, adv20=0.)])], ignore_index=True)
    marked = prepare_share_exchange_prices(p, [event()])
    day = marked[marked.trade_date.eq(pd.Timestamp('2025-03-04'))].set_index('ts_code')
    with pytest.raises(ExecutionIntegrityError, match='HOLDING_SYMBOL_MISSING_VALUATION_PANEL'):
        require_position_price_coverage(day, {'UNRESOLVED':1.}, price_field='close', trade_date=pd.Timestamp('2025-03-04'))


def test_incumbent_new_position_cannot_back_excess_old_sell():
    e = event(); pos = {'OLD': 1., 'NEW': 1000.}
    order = FrozenOrder('excess', 'f', pd.Timestamp('2025-03-03'), pd.Timestamp('2025-03-04'),
                         'OLD', 'sell', -2., 31., -62., -2.)
    quotes = {'OLD':ExecutionQuote(31.,31.,is_suspended=True), 'NEW':ExecutionQuote(20.,20.)}
    with pytest.raises(ExecutionIntegrityError, match='SHARE_EXCHANGE_PENDING_EXCEEDS_RIGHTS'):
        _release_share_exchange(e, pos, [order], pd.Timestamp('2025-03-17'), quotes)
    assert pos == {'OLD':1., 'NEW':1000.} and order.remaining_quantity == -2.


def test_direct_release_boundary_rejects_registration_day():
    e = event(); pos = {'OLD':1., 'NEW':10.}; quotes = {'NEW':ExecutionQuote(20.,20.)}
    with pytest.raises(ExecutionIntegrityError, match='SHARE_EXCHANGE_NOT_RELEASED'):
        _release_share_exchange(e, pos, [], pd.Timestamp('2025-03-13'), quotes)
    assert pos == {'OLD':1., 'NEW':10.}
