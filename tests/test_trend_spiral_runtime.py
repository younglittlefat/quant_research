import json

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.markets import trend_account
from quant_research_signal_runtime.trend_spiral import MECHANISMS, TrendRoundAccount
from quant_research_signals import trend_spiral as spiral
from quant_research_signals import trend_price_direction as price_direction
from quant_research_backtest_service.trend_round import computation_files
from quant_research_backtest_service.trend_opening_policy import opening_policy


def account():
    days = pd.bdate_range('2024-01-02', periods=23)
    row = dict(ts_code='510300.SH', open=1., observed_open=1., close=1., pre_close=1.,
               high=1.01, low=.99, volume_shares=10000, up_limit=1.1, down_limit=.9,
               opening_halt=False, full_session_halt=False, valuation_only=False)
    quotes = pd.DataFrame([dict(row, trade_date=day) for day in days])
    a = TrendRoundAccount(quotes, [], days, ['510300.SH'], {}, opening_policy=opening_policy)
    targets = pd.DataFrame(.1, index=days, columns=['510300.SH'])
    details = dict(decision_mode='declared_target_policy', decisions=days[:-1:20])
    return a, targets, details


def test_next_round_functions_have_explicit_runtime_bindings():
    names = (
        'first_trade_direction', 'first_trade_high_q', 'first_trade_high_q_budgeted',
        'surprise_close_acceptance', 'close_acceptance_simple', 'coloss_soft_budget',
        'coloss_t43_budgeted', 'portfolio_tail_budget',
        'portfolio_tail_t43_budgeted', 'daily_leadership',
        'cumulative_strength_same_ready', 'positive_momentum_budgeted',
    )
    assert all(MECHANISMS[name] is getattr(spiral, name) for name in names)
    assert MECHANISMS['turnover_surprise'] is spiral.turnover_surprise
    assert MECHANISMS['downside_coloss_severity'] is spiral.downside_coloss_severity
    assert MECHANISMS['tail_es_redistribution'] is spiral.tail_es_redistribution


def test_normal_is_audited_and_fault_is_independent_cash_account():
    a, targets, details = account()
    tables, audit = a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='normal')
    assert audit == a.audit(tables, targets)
    assert tables['fills'].fill_quantity.iloc[0] == 10000
    suppressed = []
    def fault(day, symbol, buy):
        suppressed.append(day)
        return buy
    missed, audit = a.replay(targets, details, cost=1., delay=1, withdrawal=False,
                              account_id='missed', fault=fault)
    assert audit['status'] == 'passed'
    assert missed['fills'].empty
    assert missed['daily_account'].reported_nav.eq(100000.).all()
    assert suppressed[0] == '2024-01-03'


@pytest.mark.parametrize('cost,delay', [(1., 1), (2., 1), (1., 2)])
def test_each_frozen_scenario_keeps_its_own_execution_contract(cost, delay):
    a, targets, details = account()
    tables, review = a.replay(targets, details, cost=cost, delay=delay,
                              withdrawal=False, account_id='scenario')
    contract = tables['execution_contract'].iloc[0]
    assert (contract.cost, contract.delay, contract.initial_cash) == (cost, delay, 100000.)
    assert review == a.audit(tables, targets, cost=cost)


def test_audit_reforms_strategy_not_only_balances():
    a, targets, details = account()
    tables, _ = a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='normal')
    row = json.loads(tables['decisions'].iloc[0].result_json)
    row['decision_model'] = 'different_policy'
    tables['decisions'].loc[0, 'result_json'] = json.dumps(row)
    with pytest.raises(EvidenceError, match='orders differ from the frozen strategy'):
        a.audit(tables, targets)


def test_replay_rejects_changed_formation_phase():
    a, targets, details = account()
    details['decisions'] = a.sessions[1::20]
    with pytest.raises(EvidenceError, match='formation calendar'):
        a.replay(targets, details, cost=1., delay=1, withdrawal=False, account_id='bad')


def test_independent_basis_audit_catches_saved_portfolio_tampering_after_split_and_reentry():
    days = pd.bdate_range('2024-01-02', periods=7)
    labels = days.strftime('%Y-%m-%d').tolist()
    code = '510300.SH'
    quotes = pd.DataFrame([dict(trade_date=day, ts_code=code,
        open=1. if index < 3 else .5, observed_open=1. if index < 3 else .5,
        close=1. if index < 3 else .5, pre_close=1. if index < 3 else .5,
        high=1.01 if index < 3 else .51, low=.99 if index < 3 else .49,
        volume_shares=10000, up_limit=1.1 if index < 3 else .55,
        down_limit=.9 if index < 3 else .45,
        opening_halt=False, full_session_halt=False, valuation_only=False)
        for index, day in enumerate(days)])
    events = [dict(kind='split', symbol=code, ex_date=labels[3], share_ratio=2.,
                   rounding='exact_integer')]
    schedule = {labels[0]: ('buy', 200), labels[1]: ('sell', 100),
                labels[3]: ('sell', 200), labels[4]: ('buy', 100)}
    def decide(day, portfolio):
        action = schedule.get(day)
        return {'orders': [] if action is None else [dict(symbol=code, action=action[0], shares=action[1])],
                'target_portfolio': {'target_positions': {}}}
    a = TrendRoundAccount(quotes, events, days, [code], {}, opening_policy=opening_policy)
    a._decision = lambda targets: decide
    targets = pd.DataFrame(index=days)
    tables, original = trend_account.replay(quotes, events, labels, decide,
        initial_cash=100000., opening_rejection=a.opening_rejection)
    assert original['status'] == a.audit(tables, targets)['status'] == 'passed'
    snapshots = {row.formation_date: json.loads(row.portfolio_json)['holdings']
                 for row in tables['decisions'].itertuples()}
    assert snapshots[labels[0]] == {}
    assert snapshots[labels[2]][code]['cost_basis'] == pytest.approx(1.0005)
    assert snapshots[labels[2]][code]['entry_date'] == labels[1]
    assert snapshots[labels[3]][code]['cost_basis'] == pytest.approx(.50025)
    assert snapshots[labels[4]] == {}
    assert snapshots[labels[5]][code]['entry_date'] == labels[5]

    for day, field, wrong in ((labels[3], 'cost_basis', 2.), (labels[5], 'entry_date', labels[1])):
        changed = dict(tables, decisions=tables['decisions'].copy())
        row = changed['decisions'].index[changed['decisions'].formation_date.eq(day)][0]
        portfolio = json.loads(changed['decisions'].loc[row, 'portfolio_json'])
        portfolio['holdings'][code][field] = wrong
        changed['decisions'].loc[row, 'portfolio_json'] = json.dumps(portfolio)
        # The original cash/share auditor accepts this corrupted decision state.
        assert trend_account.audit(changed, quotes, events, cost=1., initial_cash=100000.,
                                   opening_rejection=a.opening_rejection)['status'] == 'passed'
        with pytest.raises(EvidenceError, match='cost basis or entry date'):
            a.audit(changed, targets)

    changed = dict(tables, decisions=tables['decisions'].copy())
    portfolio = json.loads(changed['decisions'].loc[1, 'portfolio_json'])
    portfolio['metadata']['execution_policy_history'] = [{'action': 'sell', 'symbol': code}]
    changed['decisions'].loc[1, 'portfolio_json'] = json.dumps(portfolio)
    assert trend_account.audit(changed, quotes, events, cost=1., initial_cash=100000.,
                               opening_rejection=a.opening_rejection)['status'] == 'passed'
    with pytest.raises(EvidenceError, match='holdings or metadata'):
        a.audit(changed, targets)

    changed = dict(tables, decisions=tables['decisions'].copy())
    portfolio = json.loads(changed['decisions'].loc[1, 'portfolio_json'])
    portfolio['holdings'][code]['stop_level'] = 100.
    changed['decisions'].loc[1, 'portfolio_json'] = json.dumps(portfolio)
    assert trend_account.audit(changed, quotes, events, cost=1., initial_cash=100000.,
                               opening_rejection=a.opening_rejection)['status'] == 'passed'
    with pytest.raises(EvidenceError, match='cost basis or entry date'):
        a.audit(changed, targets)


@pytest.mark.parametrize('kind,field', [('dividend_ex', 'receivable_delta'),
                                        ('dividend_pay', 'cash_paid')])
def test_strict_actions_reject_equal_total_wrong_etf_dividend_allocation(kind, field):
    days = pd.bdate_range('2024-01-02', periods=8)
    labels = days.strftime('%Y-%m-%d').tolist()
    symbols = ['510300.SH', '518880.SH']
    quotes = pd.DataFrame([dict(trade_date=day, ts_code=symbol,
        open=price, observed_open=price, close=price, pre_close=price,
        high=price * 1.01, low=price * .99, volume_shares=10000,
        up_limit=price * 1.1, down_limit=price * .9,
        opening_halt=False, full_session_halt=False, valuation_only=False)
        for index, day in enumerate(days) for symbol in symbols
        for price in [(.5 if symbol == symbols[1] and index >= 4 else 1.)]])
    events = [dict(kind='cash_dividend', symbol=symbol, record_date=labels[2],
                   ex_date=labels[3], pay_date=labels[5], cash_per_share=rate)
              for symbol, rate in zip(symbols, (.1, .2))]
    events.append(dict(kind='split', symbol=symbols[1], ex_date=labels[4],
                       share_ratio=2., rounding='exact_integer'))
    def decide(day, portfolio):
        return {'orders': ([dict(symbol=symbol, action='buy', shares=100) for symbol in symbols]
                           if day == labels[0] else []),
                'target_portfolio': {'target_positions': {}}}
    a = TrendRoundAccount(quotes, events, days, symbols, {}, opening_policy=opening_policy)
    a._decision = lambda targets: decide
    targets = pd.DataFrame(index=days)
    tables, review = trend_account.replay(quotes, events, labels, decide,
        initial_cash=100000., opening_rejection=a.opening_rejection,
        strict_corporate_actions=True)
    assert review['status'] == a.audit(tables, targets)['status'] == 'passed'
    actions = tables['corporate_actions']
    assert set(actions.kind) == {'dividend_ex', 'dividend_pay', 'split'}
    assert actions.loc[actions.kind.eq('dividend_ex'), 'receivable_delta'].sum() == 30.
    assert actions.loc[actions.kind.eq('dividend_pay'), 'cash_paid'].sum() == 30.

    changed = dict(tables, corporate_actions=actions.copy())
    rows = changed['corporate_actions'].index[changed['corporate_actions'].kind.eq(kind)].tolist()
    assert len(rows) == 2
    changed['corporate_actions'].loc[rows, field] = changed['corporate_actions'].loc[rows[::-1], field].to_numpy()
    if kind == 'dividend_pay':
        changed['corporate_actions'].loc[rows, 'receivable_delta'] = -changed['corporate_actions'].loc[rows, field]
    assert changed['corporate_actions'].loc[rows, field].sum() == actions.loc[rows, field].sum()
    # The old account audit ignores the action table; the optional new check binds each ETF.
    assert trend_account.audit(changed, quotes, events, cost=1., initial_cash=100000.,
                               opening_rejection=a.opening_rejection)['status'] == 'passed'
    with pytest.raises(AssertionError):
        a.audit(changed, targets)



def test_r65_named_pure_mechanisms_are_explicitly_registered():
    names = ('trend58_close_overlay', 'trend58_close_overlay_simple',
             'trend58_strength_tilt', 'trend58_strength_neutral',
             'trend58_strength_reverse', 'trend58_age_persistence',
             'trend58_age_reverse', 'trend58_class_budget',
             'trend58_class_budgeted_parent', 'trend58_coloss_blend',
             'trend58_coloss_budgeted_parent')
    assert all(MECHANISMS[name] is getattr(spiral, name) for name in names)
def test_r66_named_mechanisms_are_explicitly_registered():
    names = ('trend_cost_basis_above', 'trend_cost_equal_amount',
             'trend_fast_risk_cap', 'trend_lagged_risk_cap',
             'trend_channel_fast_exit', 'trend_channel_slow_exit',
             'trend_metal_gold_cycle', 'trend_metal_gold_cycle_reverse',
             'trend_metal_gold_cycle_budgeted_parent',
             'trend_market_residual', 'trend_unadjusted_mean')
    assert all(MECHANISMS[name] is getattr(price_direction, name) for name in names)


def test_r66_pure_module_is_part_of_native_account_computation_identity():
    assert 'quant_research_signals.trend_price_direction' in computation_files()


def test_full_history_rules_bind_official_prewarm_before_any_signal(tmp_path, monkeypatch):
    from quant_research.core.experiment import canonical_hash
    from quant_research_signal_runtime import trend_spiral as runtime

    official = ['2019-12-09', '2019-12-10', '2019-12-11', '2020-01-02', '2020-01-03']
    dates = official[-2:]
    paths = {key: tmp_path / key for key in ('quotes', 'events', 'calendar')}
    paths['calendar'].write_text(json.dumps({'sessions': dates}), encoding='utf8')
    paths['events'].write_text('[]', encoding='utf8')
    refs = {key: {'sha256': key} for key in paths}
    source = {'initial_cash': 100000., 'dates': dates, 'sources': refs, 'limitations': ['fixture']}
    roles = {name: {'mechanism': 'trend58_reference', 'parameters': {}}
             for name in ('candidate', 'trend58', 't43', 'cash', 'passive')}
    roles['family_mix'] = {'mechanism': 'family_mix', 'parameters': {}}
    definition = {'initial_cash': 100000., 'source_identity': canonical_hash(source), 'roles': roles,
                  'symbols': list(spiral.SYMBOLS), 'calendar_policy': 'independent_cohort_first_session_then_20',
                  'full_formation_calendar_sha256': canonical_hash(official),
                  'experiments': {}, 'experiment': {}, 'clock': {}}
    def write_dates(rows):
        pd.DataFrame([dict(trade_date=day, ts_code=code, adjusted_close=1., close=1., observed_close=1.,
                           observed_open=1., volume_shares=100., amount_cny=100., source_admitted=True,
                           source_checks_passed=True) for day in rows for code in spiral.SYMBOLS]
                     ).to_parquet(paths['quotes'])

    class ReachedBuilder(Exception):
        pass

    def stop_before_signals(specs, data):
        raise ReachedBuilder

    monkeypatch.setattr(runtime.adapter, 'build_signals_once', stop_before_signals)
    monkeypatch.setattr(runtime.adapter, 'source_identity', lambda: {})
    monkeypatch.setattr(runtime, 'environment_identity', lambda: {})
    def prepare():
        runtime.prepare(source, definition, 'continuous', lambda ref: paths[ref['sha256']],
                        opening_policy=lambda *_: None)

    for corrupted in (official[:1] + official[2:], official[:2] + ['2019-12-15'] + official[2:]):
        write_dates(corrupted)
        for function in runtime.FULL_CALENDAR_RULES:
            roles['candidate']['mechanism'] = function.__name__
            with pytest.raises(EvidenceError, match='complete formation calendar differs'):
                prepare()
    write_dates(official)
    with pytest.raises(ReachedBuilder):
        prepare()
    definition.pop('full_formation_calendar_sha256')
    with pytest.raises(EvidenceError, match='complete formation calendar differs'):
        prepare()
    roles['candidate']['mechanism'] = 'trend58_reference'
    with pytest.raises(ReachedBuilder):
        prepare()


def test_nine_market_and_mature_industry_source_contracts_keep_separate_asset_lists():
    from quant_research.core.experiment import EvidenceError
    from quant_research_signal_runtime import trend_growth_sources as growth
    from quant_research_signal_runtime import trend_mature_sources as mature
    from quant_research_signals.trend_mature_industries import SYMBOLS

    extra = {name: {'sha256': name} for name in mature.KEYS}
    legacy = {'growth_market_extension': {**dict.fromkeys(growth._INPUTS, {}), 'asset': growth.SYMBOL}}
    nine = {'suite_pool': growth.POOL, 'symbols': list(growth.SYMBOLS)}
    full = {'suite_pool': mature.POOL, 'symbols': list(SYMBOLS)}
    runtime = {**legacy, 'mature_sector_extension': extra}
    assert not any(key.startswith('sector_') for key in growth.source_refs(legacy, nine))
    assert growth.source_refs(runtime, full) == {
        **growth.source_refs(legacy, nine), **{'sector_' + k: v for k, v in extra.items()}}
    with pytest.raises(EvidenceError, match='outside its declared pool'):
        growth.source_refs(runtime, nine)
    with pytest.raises(EvidenceError, match='fixed source inventory'):
        growth.source_refs(legacy, full)
    with pytest.raises(EvidenceError, match='pool or source inventory'):
        growth.source_refs(legacy, {**nine, 'symbols': list(SYMBOLS)})
