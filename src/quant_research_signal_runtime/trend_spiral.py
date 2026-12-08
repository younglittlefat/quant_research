"""Frozen ETF signals and the deployed family mix on one independent cash account.

The service injects both content resolution and its approved opening rule. This
module performs source IO and account adaptation; pure hypotheses stay in signals.
"""
import json

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import environment_identity, require
from quant_research.core.experiment import canonical_hash
from quant_research.markets import trend_account
from quant_research_signal_runtime import adapter, trend_deployed, trend_growth_sources, trend_macro_sources, trend_mature_sources
from quant_research_signal_runtime.trend_provider import SignalTrend, declared_close_orders
from quant_research_signals import trend_spiral as signals
from quant_research_signals import trend_price_direction as price_direction
from quant_research_signals import trend_recovery_allocation as recovery_allocation
from quant_research_signals import trend_horizon_allocation as horizon_allocation
from quant_research_signals import trend_phase_allocation as phase_allocation
from quant_research_signals import trend_forecast_allocation as forecast_allocation
from quant_research_signals import trend_market_clock as market_clock
from quant_research_signals import trend_traded_price as traded_price
from quant_research_signals import trend_loss_state_allocation as loss_state_allocation
from quant_research_signals import trend_support_allocation as support_allocation
from quant_research_signals import trend_entry_exit as entry_exit
from quant_research_signals import trend_equity_state_switch as equity_state_switch
from quant_research_signals import trend_path_risk as path_risk
from quant_research_signals import trend_dual_confirmation as dual_confirmation
from quant_research_signals import trend_diversification as diversification
from quant_research_signals import trend_financed_exit as financed_exit
from quant_research_signals import trend_breakout_leadership
from quant_research_signals import trend_holding_shortfall
from quant_research_signals import trend_calendar_signals
from quant_research_signals import trend_full_capital_rotation
from quant_research_signals import trend_eight_universe as eight_universe
from quant_research_signals import trend_global_rotation, trend_global_breakout, trend_global_equity_budget
from quant_research_signals import trend_offensive, trend_industry_rotation, trend_leadership, trend_growth, trend_macro_offense, trend_mature_industries, trend_listed_industries, trend_drawdown, trend_market_confirmation, trend_opportunity_followup, trend_industrial_opportunity, trend_held_commodity_protection
from quant_research_signals.model import AdmittedInput, SignalSpec
from quant_research_signals import trend_conditional_confirmation, trend_industrial_risk_allocation, trend_offensive_protection
from quant_research_signals.trend_orders import execution_policy
from quant_research_signals.dynamic_etf import affordable_lots


INDUSTRY_POOL = 'fixed_original_eight_plus_base20'
INDUSTRY_REFERENCES = {role: 'trend_industry_' + role for role in ('passive28', 'leader28', 'leader8')}
INDUSTRY_RULES = (*trend_industry_rotation.INDUSTRY_RULES, *trend_leadership.LEADERSHIP_RULES)
LISTED_DOMAIN_RULES = (*trend_listed_industries.LISTED_RULES, *trend_drawdown.DRAWDOWN_RULES,
                       *trend_market_confirmation.MARKET_CONFIRMATION_RULES,
                       *trend_opportunity_followup.FOLLOWUP_RULES,
                       *trend_industrial_opportunity.INDUSTRIAL_OPPORTUNITY_RULES,
                       *trend_held_commodity_protection.HELD_COMMODITY_PROTECTION_RULES,
                       *trend_offensive_protection.OFFENSIVE_PROTECTION_RULES,
                       *trend_conditional_confirmation.CLOSE_RULES,
                       *trend_industrial_risk_allocation.RISK_ALLOCATION_RULES)
COMMON_ROLES = {'t43', 'trend58', 'family_mix', 'passive', 'cash'}


def suite_binding(definition):
    """Declare the frozen pool's funded controls and required source family."""
    pool = definition.get('suite_pool')
    sector_references = trend_mature_sources.references(definition)
    industry = pool == INDUSTRY_POOL
    growth = pool == trend_growth_sources.POOL or bool(sector_references)
    eight = industry or growth or definition.get('symbols') == list(eight_universe.EIGHT_SYMBOLS)
    references = (trend_growth_sources.REFERENCES if growth else
                  INDUSTRY_REFERENCES if industry else {})
    if sector_references:
        references = {**references, **sector_references}
    return {'industry': industry, 'growth': growth, 'sector_references': sector_references,
            'eight': eight, 'references': references,
            'common_roles': COMMON_ROLES | ({'passive8'} if eight else set()) | set(references)}


def is_industry_pool(definition, runtime):
    if definition.get('suite_pool') != INDUSTRY_POOL:
        return False
    symbols = [*eight_universe.EIGHT_SYMBOLS, *runtime['base_symbols']]
    require(len(symbols) == len(set(symbols)) == 28 and definition['symbols'] == symbols,
            'industry universe must contain the complete ordered eight and Base20 pools')
    return True


EIGHT_RULES = (
    *eight_universe.EIGHT_RULES,
    *trend_offensive.OFFENSIVE_RULES,
    trend_global_rotation.trend_global_class_strength,
    trend_global_rotation.trend_global_class_equal,
    trend_global_rotation.trend_global_class_winner,
    trend_global_rotation.trend_global_downside_pair,
    trend_global_rotation.trend_global_raw_class_pair,
    trend_global_rotation.trend_global_downside_two,
    trend_global_rotation.trend_global_challenger,
    trend_global_rotation.trend_global_reselect,
    trend_global_rotation.trend_global_hold_positive,
    trend_global_breakout.trend_global_relative_breakout,
    trend_global_breakout.trend_global_relative_equal,
    trend_global_breakout.trend_global_gross_leader,
    trend_global_equity_budget.trend_global_us_substitution,
    trend_global_equity_budget.trend_global_us_unconditional,
    trend_global_equity_budget.trend_global_asia_substitution,
)


FULL_CALENDAR_RULES = (
    trend_global_rotation.trend_global_seven_class_strength,
    trend_breakout_leadership.trend_breakout_leader,
    trend_breakout_leadership.trend_breakout_active_equal,
    trend_breakout_leadership.trend_breakout_gross_leader,
    trend_holding_shortfall.trend_joint_holding_shortfall,
    trend_holding_shortfall.trend_marginal_holding_shortfall,
    trend_holding_shortfall.trend_tail_risk_matched_variance,
    trend_calendar_signals.trend_completed_up_full,
    trend_calendar_signals.trend_completed_ready_full,
    trend_calendar_signals.trend_completed_up_fixed_slots,
    trend_calendar_signals.trend_completed_up_risk_capped,
    *trend_full_capital_rotation.OFFENSIVE_ROTATION_RULES,
)

CALENDAR_CHECKED_RULES = (
    *FULL_CALENDAR_RULES, *EIGHT_RULES, *INDUSTRY_RULES, *trend_growth.GROWTH_RULES, *trend_macro_offense.MACRO_RULES,
    *trend_mature_industries.MATURE_RULES, *LISTED_DOMAIN_RULES, *trend_conditional_confirmation.OPEN_RULES,
    *phase_allocation.R69_FUNCTIONS, *forecast_allocation.R70_FUNCTIONS,
    *market_clock.MARKET_CLOCK_RULES, *traded_price.TRADED_PRICE_RULES,
    loss_state_allocation.trend_parent_loss_weighted_variance,
    loss_state_allocation.trend_parent_gain_weighted_variance,
    *support_allocation.SUPPORT_ALLOCATION_RULES, *entry_exit.ENTRY_EXIT_RULES,
    equity_state_switch.trend_equity_state_switch,
    equity_state_switch.trend_equity_state_reverse,
    equity_state_switch.trend_equity_state_half,
    equity_state_switch.trend_equity_state_budgeted_minimum,
    *path_risk.PATH_RULES,
    dual_confirmation.trend_dual_confirmed_reinvestment,
    dual_confirmation.trend_parent_leg_reinvestment,
    dual_confirmation.trend_t43_disagreed_reinvestment,
    dual_confirmation.trend_r70_budgeted_reinvestment,
    *diversification.DIVERSIFICATION_RULES,
    financed_exit.trend_financed_profitable_exit,
    financed_exit.trend_financed_all_exits,
    financed_exit.trend_financed_entry_gain_exits,
)

MECHANISMS = {function.__name__: function for function in (
    *CALENDAR_CHECKED_RULES,
    horizon_allocation.trend_horizon_sleeves,
    horizon_allocation.trend_horizon_long_only,
    horizon_allocation.trend_loss_share_trim,
    horizon_allocation.trend_loss_share_budgeted_parent,
    horizon_allocation.trend_economic_buckets,
    horizon_allocation.trend_economic_single_bucket,
    horizon_allocation.trend_range_expansion,
    horizon_allocation.trend_range_close63,
    horizon_allocation.trend_episode_anchor,
    horizon_allocation.trend_episode_budgeted_parent,
    recovery_allocation.trend_long_decline_recovery,
    recovery_allocation.trend_recovery_no_short_gate,
    recovery_allocation.trend_tail_hedge_overlay,
    recovery_allocation.trend_tail_hedge_reverse,
    recovery_allocation.trend_tail_hedge_budgeted_parent,
    recovery_allocation.trend_reverse_downside_cap,
    recovery_allocation.trend_reverse_upside_cap,
    recovery_allocation.trend_equity_slot_redeploy,
    recovery_allocation.trend_equity_slot_cash,
    recovery_allocation.trend_amount_recency,
    recovery_allocation.trend_amount_reverse_decay,
    price_direction.trend_cost_basis_above, price_direction.trend_cost_equal_amount,
    price_direction.trend_fast_risk_cap, price_direction.trend_lagged_risk_cap,
    price_direction.trend_channel_fast_exit, price_direction.trend_channel_slow_exit,
    price_direction.trend_metal_gold_cycle, price_direction.trend_metal_gold_cycle_reverse,
    price_direction.trend_metal_gold_cycle_budgeted_parent,
    price_direction.trend_market_residual, price_direction.trend_unadjusted_mean,
    signals.trend58_close_overlay, signals.trend58_close_overlay_simple,
    signals.trend58_strength_tilt, signals.trend58_strength_neutral,
    signals.trend58_strength_reverse, signals.trend58_age_persistence,
    signals.trend58_age_reverse, signals.trend58_class_budget,
    signals.trend58_class_budgeted_parent, signals.trend58_coloss_blend,
    signals.trend58_coloss_budgeted_parent,
    signals.first_trade_direction, signals.first_trade_high_q,
    signals.first_trade_high_q_budgeted, signals.surprise_close_acceptance,
    signals.close_acceptance_simple, signals.coloss_soft_budget,
    signals.coloss_t43_budgeted, signals.portfolio_tail_budget,
    signals.portfolio_tail_t43_budgeted, signals.daily_leadership,
    signals.cumulative_strength_same_ready, signals.positive_momentum_budgeted,
    signals.turnover_surprise, signals.downside_coloss_severity,
    signals.equity_gold_response, signals.synchronous_sell_pressure,
    signals.tail_es_redistribution, signals.trend58_reference,
    signals.trend58_unweighted, signals.trend58_no_trend,
    signals.low_correlation_reference, signals.low_correlation_no_selection,
    signals.equity_gold_fixed, signals.equity_gold_reverse,
    signals.sell_pressure_equal, signals.sell_pressure_equal_gross,
    signals.tail_es_equal_gross, signals.t43_reference,
    signals.cash_reference, signals.passive_seven,
    signals.trend58_reverse, signals.t43_no_trend,
)}


def _audit_portfolio_basis(tables, events, sessions, initial_cash):
    """Rebuild decision-time basis and entry dates from verified fills and split sources."""
    dates = pd.DatetimeIndex(sessions).strftime('%Y-%m-%d').tolist()
    splits = {}
    for event in events:
        if event['kind'] == 'split':
            splits.setdefault(event['ex_date'], []).append(event)
    fills = {}
    for fill in tables['fills'].itertuples():
        fills.setdefault(fill.trade_date, []).append(fill)
    decisions = {row.formation_date: row for row in tables['decisions'].itertuples()}
    shares, costs, entries = {}, {}, {}
    expected_metadata = {'initial_capital': initial_cash, 'cash_source': 'trade_history_ledger',
                         'ledger_scope': 'trend_current_default_family_mix'}
    for index, day in enumerate(dates):
        if index:
            for event in splits.get(day, ()):
                symbol = event['symbol']
                old = shares.get(symbol, 0)
                if old:
                    updated = trend_account.adjusted_shares(old, event)
                    if updated:
                        shares[symbol] = updated
                        costs[symbol] /= float(event['share_ratio'])
                    else:
                        shares.pop(symbol)
                        costs.pop(symbol)
                        entries.pop(symbol)
        for fill in fills.get(day, ()):
            symbol, quantity = fill.ts_code, int(fill.fill_quantity)
            if quantity > 0:
                old = shares.get(symbol, 0)
                updated = old + quantity
                costs[symbol] = (costs.get(symbol, 0.) * old + quantity * float(fill.execution_price)) / updated
                shares[symbol] = updated
                entries.setdefault(symbol, day)
            elif quantity < 0:
                updated = shares.get(symbol, 0) + quantity
                require(updated >= 0, 'basis audit sale exceeds actual holdings', day=day, symbol=symbol)
                if updated:
                    shares[symbol] = updated
                else:
                    shares.pop(symbol, None)
                    costs.pop(symbol, None)
                    entries.pop(symbol, None)
        if day not in decisions:
            continue
        portfolio = json.loads(decisions[day].portfolio_json)
        holdings = portfolio['holdings']
        require(set(holdings) == set(shares) and portfolio.get('metadata') == expected_metadata,
                'saved portfolio holdings or metadata differ from audited account state', day=day)
        for symbol, holding in holdings.items():
            require(set(holding) == {'shares', 'cost_basis', 'entry_date', 'value'}
                    and int(holding['shares']) == shares[symbol]
                    and abs(float(holding['cost_basis']) - costs[symbol]) <= 1e-10
                    and holding['entry_date'] == entries[symbol],
                    'saved portfolio cost basis or entry date differs from audited fills', day=day, symbol=symbol)


def minimum_trade_rule(rule, close, minimum):
    if minimum is None:
        return rule

    def decide(day, portfolio):
        result = rule(day, portfolio)
        orders = []
        holdings = portfolio['holdings']
        deferred = []
        settings = {'min_notional': minimum, 'reversal_lookback_days': 0, 'deferred_accumulation_enabled': False}
        for order in result['orders']:
            shares, symbol = abs(int(order['shares'])), order['symbol']
            full_exit = (order['action'] == 'sell'
                         and shares == int(holdings.get(symbol, {}).get('shares', 0)))
            price = close.get((day, symbol))
            if not full_exit and price is not None and np.isfinite(price) and price > 0:
                priced = dict(order, estimated_value=shares*float(price))
                if execution_policy([priced], day, settings=settings)['deferred_orders']:
                    deferred.append(priced)
                    continue
            orders.append(order)
        return dict(result, orders=orders, minimum_trade_deferred=deferred)

    return decide


class TrendRoundAccount(SignalTrend):
    """Reuse the native ETF books and independent audit, with explicit order admission."""

    def __init__(self, quotes, events, sessions, assets, source_refs, *, opening_policy, native=None,
                 formation_step=20, pre_open_buy_ceilings=None):
        require(formation_step in (1, 3, 5, 20), 'unsupported trend formation step')
        self.formation_step = formation_step
        self.pre_open_buy_ceilings = pre_open_buy_ceilings
        self.assets, self.sessions = list(assets), pd.DatetimeIndex(sessions)
        self.initial_cash = 100000.
        self.quotes = quotes.loc[quotes.ts_code.isin(assets)].copy()
        self.events = [event for event in events if event['symbol'] in assets]
        self.sources = {name: ref['sha256'] for name, ref in source_refs.items()}
        self.source_gate = canonical_hash(source_refs)
        self.execution_sources = dict(self.sources)
        if native:
            self.sources['native_config'] = canonical_hash(native)
        self.account_window = dict(start=str(sessions[0].date()), end=str(sessions[-1].date()))
        self.session = dict(calendar=pd.DataFrame({'trade_date': sessions}),
                            initial_positions={}, initial_cash=self.initial_cash)
        self.native = native
        self.mode = 'native' if native else 'weights'
        self.opening_rejection = opening_policy(self.quotes, self.sessions.strftime('%Y-%m-%d').tolist())
        self._native_policy = trend_deployed.FrozenFamilyMix(self.quotes, assets, native) if native else None

    def audit(self, tables, targets, cost=1., *, slippage_bps=None, minimum_rebalance_notional=None):
        self._check(tables, targets)
        result = trend_account.audit(tables, self.quotes, self.events, cost=cost,
                                     initial_cash=self.initial_cash, prepared=self._prepared(),
                                     opening_rejection=self.opening_rejection,
                                     strict_corporate_actions=True, slippage_bps=slippage_bps)
        _audit_portfolio_basis(tables, self.events, self.sessions, self.initial_cash)
        decide = self._decision(targets)
        if minimum_rebalance_notional is not None:
            decide = minimum_trade_rule(decide, self._closes(), minimum_rebalance_notional)
        for row in tables['decisions'].itertuples():
            formed = decide(row.formation_date, json.loads(row.portfolio_json))
            require(json.loads(json.dumps(formed, sort_keys=True, default=str)) == json.loads(row.result_json),
                    'orders differ from the frozen strategy and actual account state', day=row.formation_date)
        return result

    def _decision(self, targets):
        if self.native:
            return self._native_policy.decision
        dates = self.sessions.strftime('%Y-%m-%d').tolist()
        rows = dict(zip(dates, targets.to_dict('records')))
        decisions = set(dates[:-1:self.formation_step])
        close = self._closes()

        def decide(day, portfolio):
            weights = rows[day]
            orders = declared_close_orders(weights, portfolio['holdings'], portfolio['total_value'],
                lambda symbol: close[day, symbol]) if day in decisions else []
            if self.pre_open_buy_ceilings is not None and orders:
                # Only settled cash is available before the auction. A rejected sale
                # must not leave a sequential, symbol-ordered race for buy cash.
                ceilings = self.pre_open_buy_ceilings.get(day, {})
                desired = {o['symbol']:o['shares'] for o in orders
                           if o['action']=='buy' and o['symbol'] in ceilings}
                funded = affordable_lots(desired, ceilings, portfolio['cash'])
                buys = [dict(o, shares=funded[o['symbol']]) for o in orders if o['action']=='buy'
                        and o['symbol'] in funded and funded[o['symbol']]*close[day,o['symbol']] >= 500.]
                orders = [o for o in orders if o['action']=='sell'] + buys
            return {'orders': orders,
                    'target_portfolio': {'target_positions': {
                        symbol: {'target_weight': float(weight)} for symbol, weight in weights.items()}},
                    'decision_model': 'declared_close_target_policy', 'decision_date': day}
        return decide

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id, fault=None, slippage_bps=None,
               minimum_rebalance_notional=None):
        require(not withdrawal and (cost, delay) in ((1., 1), (2., 1), (1., 2)),
                'trend round execution leaves frozen scenarios')
        self.preflight(targets, details)
        dates = self.sessions.strftime('%Y-%m-%d').tolist()
        expected = self.sessions[:-1] if self.native else self.sessions[:-1:self.formation_step]
        require(pd.DatetimeIndex(details['decisions']).equals(expected), 'account formation calendar differs')
        execution_days = {day: dates[i+delay] for i, day in enumerate(dates[:-delay])}
        form = self._decision(targets)
        if minimum_rebalance_notional is not None:
            form = minimum_trade_rule(form, self._closes(), minimum_rebalance_notional)

        def decide(day, portfolio):
            result = form(day, portfolio)
            # Faults suppress intentions before execution. The evolving account
            # then forms subsequent orders from its actual cash and holdings.
            if fault is not None and day in execution_days:
                result = dict(result, orders=[order for order in result['orders'] if not fault(
                    execution_days[day], order['symbol'], order['action'] == 'buy')])
            return result

        tables, audit = trend_account.replay(self.quotes, self.events, dates, decide,
            cost=cost, delay=delay, initial_cash=self.initial_cash,
            prepared=self._prepared(), opening_rejection=self.opening_rejection,
            strict_corporate_actions=True, slippage_bps=slippage_bps)
        if minimum_rebalance_notional is not None:
            tables['execution_contract']['minimum_rebalance_notional'] = minimum_rebalance_notional
        self._check(tables, targets)
        return tables, audit


def _read(ref, resolve):
    return json.loads(resolve(ref).read_bytes())


def _eight_source(runtime, quotes, events, resolve):
    """Add the one separately frozen ETF without altering the legacy 27 rows."""
    extension = runtime['eight_asset_extension']
    require(set(extension) == {'symbol', 'manifest_ref', 'old_prefix_quotes_ref',
                               'full_calendar_ref', 'sources'}
            and extension['symbol'] == '513500.SH'
            and set(extension['sources']) == {'quotes', 'events', 'calendar', 'event_proofs'},
            'eight-ETF source declaration differs')
    manifest = _read(extension['manifest_ref'], resolve)
    require(manifest['schema'] == 'sp500_513500_through_20261202_source_manifest_v1'
            and manifest['source_rows'] == {'old_exact': 2123, 'added': 40, 'total': 2163,
                                            'calendar_sessions': 1676,
                                            'pre2020_warmup_quote_rows_retained': 487}
            and manifest['preflight']['corrected_quotes_ref']['sha256'] ==
                extension['sources']['quotes']['sha256']
            and manifest['old95_source']['sources']['quotes']['sha256'] ==
                extension['old_prefix_quotes_ref']['sha256'],
            'eight-ETF corrected source manifest differs')
    sources = extension['sources']
    for ref in (*sources.values(), extension['old_prefix_quotes_ref'],
                extension['full_calendar_ref']):
        resolve(ref)
    added = pd.read_parquet(resolve(sources['quotes']))
    prefix = pd.read_parquet(
        resolve(extension['old_prefix_quotes_ref']),
        filters=[('ts_code', '==', '513500.SH')],
    ).reset_index(drop=True)
    require(len(added) == 2163 and len(prefix) == 2123
            and added.ts_code.eq('513500.SH').all()
            and added.trade_date.is_unique and not quotes.ts_code.eq('513500.SH').any()
            and added.source_admitted.all() and added.source_checks_passed.all(),
            'eight-ETF quote coverage or source gate differs')
    added['trade_date'] = pd.to_datetime(added.trade_date)
    require(added.trade_date.is_monotonic_increasing
            and added.iloc[:len(prefix)].reset_index(drop=True).equals(prefix),
            'eight-ETF old95 quote prefix differs')
    full_calendar = _read(extension['full_calendar_ref'], resolve)
    full_dates = pd.DatetimeIndex(day for day in full_calendar['full_sessions']
                                  if day <= runtime['dates'][-1])
    require(added.trade_date.reset_index(drop=True).equals(pd.Series(full_dates))
            and full_dates[0] == pd.Timestamp('2018-01-02'),
            'eight-ETF full official quote calendar differs')
    calendar = _read(sources['calendar'], resolve)
    require(calendar['sessions'] == runtime['dates'],
            'eight-ETF financial calendar differs')
    added_events = _read(sources['events'], resolve)
    require(all(event['symbol'] == '513500.SH' for event in added_events),
            'eight-ETF corporate actions leave the single-source scope')
    extended_refs = {**runtime['sources'], 'eight_manifest': extension['manifest_ref'],
                     'eight_old_prefix_quotes': extension['old_prefix_quotes_ref'],
                     'eight_full_calendar': extension['full_calendar_ref'],
                     **{'eight_' + name: ref for name, ref in sources.items()}}
    return pd.concat([quotes, added], ignore_index=True), [*events, *added_events], extended_refs


def _industry_values(quotes, definition, sessions, dates):
    symbols = definition['symbols']
    groups = definition['industry_groups']
    members = [symbol for group in groups.values() for symbol in group['members']]
    require(len(groups) == 14 and len(members) == len(set(members)) == 17 and
            set(members) == set(symbols[8:]) - {'159901.SZ', '159845.SZ', '159866.SZ'} and
            all(group['members'] and group['region_reference'] in ('510300.SH', '159920.SZ')
                for group in groups.values()), 'industry index or regional reference inventory differs')
    require(set(quotes.ts_code) == set(symbols), 'industry market does not cover all frozen slots')
    def panel(field):
        return quotes.pivot(index='trade_date', columns='ts_code', values=field).reindex(columns=symbols)
    close, factor = panel('observed_close'), panel('observed_adj_factor')
    prices = close * factor
    observed = (np.isfinite(prices) & close.gt(0) & factor.gt(0) & prices.eq(panel('adjusted_close')))
    amount = panel('observed_amount') * 1000.
    require(amount.equals(panel('amount_cny').where(amount.notna())),
            'industry observed amount units differ from admitted CNY')
    require(prices.index.equals(dates), 'industry observations do not match the frozen calendar')
    return {'prices': prices.where(observed), 'observed': observed, 'amount': amount,
            'industry_groups': groups, 'sessions': sessions, 'decision_dates': sessions[:-1:20]}


def prepare(runtime, definition, cohort, resolve, *, opening_policy):
    """Rebuild signal targets from operator-pinned raw inputs, never client weights."""
    require(runtime['initial_cash'] == definition['initial_cash'] == 100000., 'trend round capital differs')
    binding = suite_binding(definition)
    industry_mode = is_industry_pool(definition, runtime)
    growth_mode = bool(trend_growth_sources.source_refs(runtime, definition))
    sector_references = binding['sector_references']
    mature_mode = bool(sector_references)
    require(industry_mode == binding['industry'] and growth_mode == binding['growth'],
            'trend round pool and source family differ')
    expanded_mode = industry_mode or growth_mode
    eight_mode = binding['eight']
    require(definition['symbols'] == list(signals.SYMBOLS) or eight_mode,
            'trend round pool differs')
    require(('eight_asset_extension' in runtime) == eight_mode,
            'eight-ETF source and definition scope differ')
    require(definition['calendar_policy'] == 'independent_cohort_first_session_then_20',
            'trend round formation calendar differs')
    require(definition['source_identity'] == canonical_hash(runtime), 'trend definition source changed')
    all_dates = pd.DatetimeIndex(runtime['dates'])
    require(all_dates.is_unique and all_dates.is_monotonic_increasing
            and str(all_dates[0].date()) == '2020-01-02', 'trend round source calendar differs')
    cohorts = {'continuous': all_dates, **{f'cash_start_{year}': all_dates[all_dates.year == year]
                                          for year in range(2020, 2027)}}
    require(cohort in cohorts and len(cohorts[cohort]) > 1, 'trend round cohort unavailable')
    sessions = cohorts[cohort]
    refs = runtime['sources']
    for ref in refs.values():
        resolve(ref)
    quotes = pd.read_parquet(resolve(refs['quotes']))
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    require(not quotes.duplicated(['trade_date', 'ts_code']).any(), 'duplicate trend round quote')
    require(quotes.source_admitted.all() and quotes.source_checks_passed.all(), 'unadmitted source row')
    events = _read(refs['events'], resolve)
    calendar = _read(refs['calendar'], resolve)
    require(calendar['sessions'] == runtime['dates'], 'source calendar and runtime differ')
    require(runtime['limitations'], 'source limitations must be retained')
    if eight_mode:
        extended_quotes, extended_events, eight_refs = _eight_source(
            runtime, quotes, events, resolve)
        if growth_mode:
            extended_quotes, extended_events, growth_refs, nav = trend_growth_sources.load_market(
                runtime, definition, extended_quotes, extended_events, resolve)
            eight_refs = {**eight_refs, **growth_refs}
            if mature_mode:
                extended_quotes, extended_events = trend_mature_sources.load_market(
                    runtime, definition, extended_quotes, extended_events, resolve)
    else:
        extended_quotes = extended_events = eight_refs = None
    source = quotes.loc[quotes.ts_code.isin(signals.SYMBOLS)]
    prices = source.pivot(index='trade_date', columns='ts_code', values='adjusted_close').reindex(
        columns=list(signals.SYMBOLS))
    amount = source.pivot(index='trade_date', columns='ts_code', values='amount_cny').reindex_like(prices)
    raw_close = source.pivot(index='trade_date', columns='ts_code', values='close').reindex_like(prices)
    observed_close = source.pivot(index='trade_date', columns='ts_code', values='observed_close').reindex_like(prices)
    require(raw_close.equals(observed_close), 'raw and observed close differ in admitted macro source')
    observed_open = source.pivot(index='trade_date', columns='ts_code', values='observed_open').reindex_like(prices)
    volume_shares = source.pivot(index='trade_date', columns='ts_code', values='volume_shares').reindex_like(prices)
    # Preserve admitted valuation bars exactly as the historical reference
    # formulas do. Opening tradability is an independent execution decision.
    values = dict(prices=prices, amount=amount, raw_close=raw_close, observed_open=observed_open,
                  volume_shares=volume_shares, observed=prices.notna() & prices.gt(0),
                  sessions=sessions, decision_dates=sessions[:-1:20])
    view_refs = {name: {**ref, 'path': str(resolve(ref))} for name, ref in refs.items()}
    view = AdmittedInput(values, view_refs, tuple(runtime['limitations']))
    base_hashes = {name: ref['sha256'] for name, ref in refs.items()}
    base_hashes['prepared_values'] = adapter.input_fingerprint(values)
    if eight_mode:
        eight_source = extended_quotes.loc[extended_quotes.ts_code.isin(eight_universe.EIGHT_SYMBOLS)]
        eight_prices = eight_source.pivot(index='trade_date', columns='ts_code',
                                          values='adjusted_close').reindex(
                                              columns=list(eight_universe.EIGHT_SYMBOLS))
        eight_values = dict(prices=eight_prices,
                            amount=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='amount_cny').reindex_like(eight_prices),
                            raw_close=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='close').reindex_like(eight_prices),
                            observed_close=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='observed_close').reindex_like(eight_prices),
                            observed_adj_factor=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='observed_adj_factor').reindex_like(eight_prices),
                            observed_open=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='observed_open').reindex_like(eight_prices),
                            volume_shares=eight_source.pivot(index='trade_date', columns='ts_code',
                                values='volume_shares').reindex_like(eight_prices),
                            observed=eight_prices.notna() & eight_prices.gt(0),
                            sessions=sessions, decision_dates=sessions[:-1:20],
                            seven_values=values)
        eight_view_refs = {name: {**ref, 'path': str(resolve(ref))}
                           for name, ref in eight_refs.items()}
        eight_view = AdmittedInput(eight_values, eight_view_refs,
                                   tuple(runtime['limitations']))
        eight_hashes = {name: ref['sha256'] for name, ref in eight_refs.items()}
        eight_hashes['prepared_values'] = adapter.input_fingerprint(eight_values)
    if expanded_mode:
        if growth_mode:
            # R81/R82 contain the earlier nine-market and 25-slot views. Validate
            # the widest frozen pool once, then retain each earlier ordered view.
            wide_growth_values = trend_growth_sources.formation_values(
                extended_quotes, nav, sessions, eight_prices.index,
                symbols=definition['symbols'] if mature_mode else trend_growth_sources.SYMBOLS)
            expanded_values = (trend_growth_sources.narrow_formation_values(
                wide_growth_values, trend_growth_sources.SYMBOLS)
                if mature_mode else wide_growth_values)
        else:
            expanded_values = _industry_values(extended_quotes, definition, sessions, eight_prices.index)
        if definition.get('macro_source_contract'):
            expanded_values['macro_facts'] = trend_macro_sources.formation_facts(
                runtime, definition, resolve, expanded_values['decision_dates'])
        expanded_view = AdmittedInput(expanded_values, eight_view_refs, tuple(runtime['limitations']))
        expanded_hashes = {**eight_hashes, 'prepared_values': adapter.input_fingerprint(expanded_values)}
    sector_domains = []
    if mature_mode:
        # A prior sector role still sees exactly its original symbols and group membership.
        domains = [(trend_mature_industries.MATURE_RULES, trend_mature_industries.SYMBOLS,
                    {key: list(definition['industry_groups'][key]) for key in trend_mature_industries.INDUSTRY_GROUPS}, False)]
        if definition.get('suite_pool') == trend_mature_sources.LISTED_POOL:
            domains.extend((
                (LISTED_DOMAIN_RULES, definition['symbols'], definition['industry_groups'], False),
                (trend_conditional_confirmation.OPEN_RULES, definition['symbols'],
                 definition['industry_groups'], True),
            ))
        for functions, assets, groups, needs_open in domains:
            selected = sorted(name for name, role in definition['roles'].items()
                              if MECHANISMS.get(role['mechanism']) in functions)
            if selected:
                inputs = trend_growth_sources.narrow_formation_values(wide_growth_values, assets)
                inputs['industry_groups'] = groups
                if needs_open:
                    inputs.update(trend_growth_sources.opening_observations(extended_quotes, inputs['prices']))
                sector_view = AdmittedInput(inputs, eight_view_refs, tuple(runtime['limitations']))
                hashes = {**eight_hashes, 'prepared_values': adapter.input_fingerprint(inputs)}
                sector_domains.append((selected, assets, sector_view, hashes))
    code = adapter.source_identity()
    environment = environment_identity()
    roles = definition['roles']
    require({'candidate', 't43', 'trend58', 'family_mix', 'passive', 'cash'} <= set(roles),
            'trend round misses a compulsory comparator')
    if eight_mode:
        require(roles.get('passive8') == {'mechanism': 'passive_eight', 'parameters': {}},
                'eight-ETF suite needs its same-pool passive comparator')
    eight_roles = {role for role, declaration in roles.items()
                   if MECHANISMS.get(declaration['mechanism']) in EIGHT_RULES}
    require(not eight_roles or eight_mode, 'eight-ETF role lacks the single-asset extension')
    industry_roles = {role for role, declaration in roles.items()
                      if MECHANISMS.get(declaration['mechanism']) in INDUSTRY_RULES}
    growth_roles = {role for role, declaration in roles.items()
                    if MECHANISMS.get(declaration['mechanism']) in trend_growth.GROWTH_RULES}
    macro_roles = {role for role, declaration in roles.items()
                   if MECHANISMS.get(declaration['mechanism']) in trend_macro_offense.MACRO_RULES}
    require(not macro_roles or (growth_mode and definition.get('macro_source_contract') == trend_macro_sources.CONTRACT),
            'US macro role lacks its nine-market observations')
    require(not industry_roles or industry_mode, 'industry roles need the fixed 28-ETF pool')
    require(not growth_roles or growth_mode, 'growth roles need the fixed nine-ETF pool')
    sector_rules = (*trend_mature_industries.MATURE_RULES, *LISTED_DOMAIN_RULES,
                    *trend_conditional_confirmation.OPEN_RULES)
    mature_roles = {role for role, declaration in roles.items() if MECHANISMS.get(declaration['mechanism']) in sector_rules}
    require(mature_roles == {name for selected, *_ in sector_domains for name in selected},
            'industry role requires its declared sector domain')
    expanded_roles = industry_roles | growth_roles | macro_roles
    if expanded_mode:
        require(all(roles.get(role) == {'mechanism': name, 'parameters': {}}
                    for role, name in binding['references'].items()), 'expanded suite lacks its funded controls')
    range_mechanisms = {'trend_range_expansion', 'trend_range_close63'}
    range_roles = {role for role, declaration in roles.items()
                   if declaration['mechanism'] in range_mechanisms}
    new_roles = {role for role, declaration in roles.items()
                 if MECHANISMS.get(declaration['mechanism']) in CALENDAR_CHECKED_RULES}
    if range_roles or new_roles:
        require(prices.index[prices.index >= pd.Timestamp(runtime['dates'][0])].equals(all_dates),
                'trend round quote dates differ from source calendar')
    if eight_roles or expanded_roles or mature_roles:
        require(eight_prices.index[eight_prices.index >= all_dates[0]].equals(all_dates),
                'eight-ETF quote dates differ from source calendar')
        require(canonical_hash(eight_prices.index.strftime('%Y-%m-%d').tolist()) ==
                definition.get('full_formation_calendar_sha256'),
                'eight-ETF complete formation calendar differs from the frozen official sessions')
    if any(MECHANISMS.get(roles[role]['mechanism']) in FULL_CALENDAR_RULES for role in new_roles):
        full_dates = prices.index.strftime('%Y-%m-%d').tolist()
        require(canonical_hash(full_dates) == definition.get('full_formation_calendar_sha256'),
                'trend round complete formation calendar differs from the frozen official sessions')
    range_view = None
    range_hashes = None
    if range_roles:
        range_values = dict(values)
        for name in ('observed_high', 'observed_low', 'observed_close', 'observed_adj_factor'):
            range_values[name] = source.pivot(index='trade_date', columns='ts_code', values=name).reindex_like(prices)
        require((range_values['observed_close'] * range_values['observed_adj_factor']).equals(prices),
                'observed adjusted close differs from admitted adjusted close')
        range_view = AdmittedInput(range_values, view_refs, tuple(runtime['limitations']))
        range_hashes = {**base_hashes, 'prepared_values': adapter.input_fingerprint(range_values)}
    base_roles = [role for role in roles if role != 'family_mix' and
                  role not in range_roles | eight_roles | expanded_roles | mature_roles]
    base_market = (quotes, events, refs)
    extended_market = (extended_quotes, extended_events, eight_refs)
    role_groups = []
    role_binding = {}

    def bind(selected, admitted, hashes, symbols, market, market_key, account_order):
        if not selected:
            return
        group = {'roles': selected, 'view': admitted, 'hashes': hashes,
                 'symbols': symbols, 'market': market, 'market_key': market_key,
                 'account_order': account_order}
        role_groups.append(group)
        role_binding.update(dict.fromkeys(selected, group))

    # Signal formation retains the prior sector, expanded, base, range, eight order.
    for selected, assets, sector_view, hashes in sector_domains:
        bind(selected, sector_view, hashes, assets, extended_market, 'extended', 3)
    bind(sorted(expanded_roles), expanded_view if expanded_mode else None,
         expanded_hashes if expanded_mode else None,
         trend_growth_sources.SYMBOLS if growth_mode else definition['symbols'],
         extended_market, 'extended', 2)
    bind(base_roles, view, base_hashes, signals.SYMBOLS, base_market, 'base', 0)
    bind([role for role in roles if role in range_roles], range_view, range_hashes,
         signals.SYMBOLS, base_market, 'base', 0)
    bind([role for role in roles if role in eight_roles], eight_view if eight_mode else None,
         eight_hashes if eight_mode else None, eight_universe.EIGHT_SYMBOLS,
         extended_market, 'extended', 1)
    specs = {}
    for role, declaration in roles.items():
        if role == 'family_mix':
            require(declaration == {'mechanism': 'family_mix', 'parameters': {}}, 'family mix definition changed')
            continue
        function = MECHANISMS.get(declaration['mechanism'])
        require(function is not None and declaration['parameters'] == {}, 'unapproved signal mechanism/parameters')
        group = role_binding[role]
        specs[role] = SignalSpec(definition=definition['experiments'].get(role, definition['experiment']), mechanism=function,
            parameters={'role': role, 'policy_config_sha256': canonical_hash(declaration),
                        'source_gate_sha256': canonical_hash(group['market'][2])},
            input_hashes=group['hashes'], code_files=code,
            clock=definition['clock'], roles=(role,), limitations=tuple(runtime['limitations']),
            environment=environment)
    bundles = {}
    for group in role_groups:
        selected = group['roles']
        bundles.update(zip(selected, adapter.build_signals_once(
            tuple(specs[role] for role in selected), group['view'])))
    accounts, account_cache = {}, {}
    for group in sorted(role_groups, key=lambda row: row['account_order']):
        key = (group['market_key'], tuple(group['symbols']))
        if key not in account_cache:
            quotes_for_group, events_for_group, refs_for_group = group['market']
            account_cache[key] = TrendRoundAccount(
                quotes_for_group, events_for_group, sessions, group['symbols'], refs_for_group,
                opening_policy=opening_policy)
        accounts.update(dict.fromkeys(group['roles'], account_cache[key]))
    result = {role: (accounts[role], *adapter.legacy_output(bundles[role], role)) for role in specs}
    base = TrendRoundAccount(extended_quotes if eight_mode else quotes,
                             extended_events if eight_mode else events,
                             sessions, runtime['base_symbols'],
                             eight_refs if eight_mode else refs,
                             opening_policy=opening_policy, native=runtime['configuration'])
    result['family_mix'] = (base, pd.DataFrame(index=sessions), {
        'decision_mode': 'stateful_native', 'decisions': sessions[:-1],
        'receipt': pd.DataFrame({'formation_date': sessions, 'decision_mode': 'stateful_native',
                                'source_gate_sha256': canonical_hash(eight_refs if eight_mode else refs)})})
    for role, (account, targets, details) in result.items():
        account.preflight(targets, details)
        if role != 'family_mix':
            from quant_research.continuity.implementation import prepare_check
            try:
                details['_implementation_check'] = prepare_check(account, targets, details, sessions,
                                                                   definition['constraints'])
            except ValueError as exc:
                raise ValueError(f'{role}/{cohort}: {exc}') from exc
    return result


def prepare_provider(request):
    """The central campaign's Base binding uses the same frozen service factory."""
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.contracts import verify_ref
    from quant_research.markets.trend_opening_policy import opening_policy
    config = request['config']
    require(request['lane'] == 'trend_following' and request['execution']['initial_cash'] == 100000.,
            'central trend request differs')
    runtime = json.loads(verify_ref(config['runtime_ref'], request['workspace']).read_bytes())
    definition = json.loads(verify_ref(config['definition_ref'], request['workspace']).read_bytes())
    dates = pd.DatetimeIndex(runtime['dates'])
    names = {'continuous': dates, **{f'cash_start_{year}': dates[dates.year == year]
                                    for year in range(2020, 2027)}}
    matched = [name for name, days in names.items() if request['window'] == {
        'start': str(days[0].date()), 'end': str(days[-1].date())}]
    require(len(matched) == 1, 'central trend window does not match one independently funded cohort')
    store = CentralStore()
    def resolve(ref):
        path = store.resolve(ref['sha256'])
        require(path.stat().st_size == ref['bytes'], 'central source size changed')
        return path
    formed = prepare(runtime, definition, matched[0], resolve, opening_policy=opening_policy)
    role = config['role']
    require(role in formed, 'central trend role is not frozen')
    account, targets, details = formed[role]
    return dict(adapter=account, targets=targets, details=details, sessions=account.sessions)
