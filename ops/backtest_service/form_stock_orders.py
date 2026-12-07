"""Project original research markets and formations for Rust order formation."""
import math
from hashlib import sha256

import pandas as pd

from quant_research.continuity.contracts import require
from quant_research_backtest_service import dividend_first_round, dividend_search, historical_replay
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_signal_runtime.dividend_research import role_market

from ops.backtest_service.form_trend_orders import freeze


QUOTE = ('open', 'close', 'pre_close', 'volume', 'adv20', 'up_limit', 'down_limit')
ACTION_DATES = ('record_date', 'ex_date', 'pay_date', 'pay_session', 'share_available_date')
ACTION_FIELDS = ('event_id', 'ts_code', 'cash_per_share', 'share_ratio', 'taxable_bonus_per_share',
                 'source_ref', 'distribution_type', 'action_type', 'conversion_ratio',
                 'conversion_rounding', 'source_sha256', 'conversion_confirmation_sha256')
ISSUE_DATES = ('record_date', 'ex_date', 'pay_date')
ISSUE_FIELDS = ('event_id', 'ts_code', 'error', 'source_ref', 'exposure_basis')


def day(value):
    return None if pd.isna(value) else pd.Timestamp(value).strftime('%Y-%m-%d')


def event(row, dates, fields):
    return ({key: day(row.get(key)) for key in dates}
            | {key: None if pd.isna(row.get(key)) else row[key] for key in fields})


def project(market, targets, *, start, end, capital, cost, delay, policy, dividend=False,
            withdrawal=False, exchange=None, slippage_bps=None, statutory_fixed=False):
    end_pos = market.calendar.searchsorted(end, side='right')
    allowed = set(market.calendar[:end_pos])
    quotes = [{name: value if math.isfinite(value) else None for name, value in zip(QUOTE, row)}
              for row in zip(*(market.arrays[name][:end_pos].ravel() for name in QUOTE))]
    width = len(market.codes)
    formation = [dict(formation_date=day(row.formation_date), ts_code=row.ts_code,
                      target_weight=row.target_weight, priority=getattr(row, 'priority', None) if dividend else None)
                 for row in targets.itertuples(index=False) if pd.Timestamp(row.formation_date) in allowed]
    clock = {} if market.opening_clock == "legacy_v1" else dict(
        opening_clock=market.opening_clock,
        valuation_halts=sorted((day(date), code) for date, code in market.valuation_halts if date in allowed))
    return dict(**clock, sessions=[day(value) for value in market.calendar[:end_pos]], codes=list(market.codes),
                stocks=sorted(market.stocks), quotes=[quotes[i:i+width] for i in range(0, len(quotes), width)],
                actions=[event(row, ACTION_DATES, ACTION_FIELDS) for row in market.actions],
                action_issues=[event(row, ISSUE_DATES, ISSUE_FIELDS) for row in market.action_issues],
                suspensions=sorted((day(date), code) for date, code in market.suspensions if date in allowed),
                delisted={code: day(date) for code, date in market.delisted.items()},
                pauses={code: day(date) for code, date in market.pauses.items()}, targets=formation,
                start=day(start), end=day(end), policy=policy, initial_cash=capital, cost_multiple=cost, delay=delay,
                execution_units='a_share_board_v1', dividend_income=dividend, withdrawal=withdrawal,
                share_exchange=exchange, slippage_bps=slippage_bps, statutory_fixed=statutory_fixed,
                slot_limit=14 if not dividend and policy == 'formation' else None, trailing_yields=None)


def fire(plan, capture, directory):
    execution = plan['execution']
    with historical_catalog_scope(historical_replay._catalog_execution(execution)):
        workload = historical_replay._Accounts(historical_replay._original_execution(execution, 'fire'))
        require(workload.fire is not None, 'FIRE order projection requires admitted independent formations')
        roles = {historical_replay.logical_account(name, workload.plan): name for name in workload.gold}
        formations = {}
        members = {}
        for index, row in enumerate(plan['accounts']):
            adapter, targets, details, terms, _ = workload.by_name(roles[row['role'], row['scenario']])
            exchange = adapter.share_exchange
            if exchange is not None:
                exchange.validate()
                require(exchange.event_id == '601989_20250904', 'unsupported FIRE exchange event')
                exchange = 'fire_601989_' + exchange.endpoint
            codes = set(targets.ts_code)
            if exchange:
                codes.update(('601989.SH', '600150.SH'))
            scoped = role_market(adapter.market, codes)
            scoped.pauses = {code: date for code, date in adapter.market.pauses.items() if code in codes}
            policy = {'formation60': 'formation', 'deployed_daily_carry': 'daily_carry'}[details['mode']]
            options = historical_replay.fire_cost_options(workload, terms['cost'], execution['cost_policy'])
            account = project(scoped, targets, start=adapter.start, end=adapter.end, capital=adapter.initial_cash,
                              cost=terms['cost'], delay=terms['delay'], withdrawal=terms['withdrawal'],
                              exchange=exchange, policy=policy, **options)
            capture(row, account)
            for table, frame in (('frozen_targets', targets), ('formation_receipt', details['receipt'])):
                path = directory / f'fire-{index:03}-{table}.parquet'
                dividend_first_round.persist(path, frame)
                raw = path.read_bytes()
                members[path.name] = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
            formations[row['role']] = {'native_policy': details['mode'], 'decisions': [day(d) for d in details['decisions']]}
    return {'roles': formations, 'source_ref': execution['independent_signal_source_ref'], 'members': members}


def active_dividend(plan, archive, candidate, cohort, capture, formation_path):
    roles = dividend_search.approved_roles(archive, plan)
    selected = list(roles) if candidate is None else [candidate, 'base', 'control_' + candidate]
    require(set(selected) <= set(roles), 'unknown dividend comparison roles')
    require(cohort is None or any(row['cohort'] == cohort for row in plan['accounts']),
            'unknown dividend comparison cohort')
    formations = {}
    with dividend_search.prepared_adapter(archive, plan['execution'], roles) as adapter:
        # The original verifier consumes the complete formed target table, even
        # when this engineering sample only executes one comparison.
        dividend_first_round.persist(formation_path, adapter.packet['targets'])
        for role in selected:
            targets = adapter.role_targets(role)
            decisions = sorted(targets.formation_date.unique())
            adapter.preflight(targets, {'role': role, 'decisions': decisions})
            formations[role] = [day(value) for value in decisions]
            scoped = role_market(adapter.market, set(targets.ts_code))
            for row in plan['accounts']:
                if row['role'] != role or (cohort is not None and row['cohort'] != cohort):
                    continue
                cost, delay, capital = dividend_first_round.SCENARIOS[row['scenario']]
                start, end = dividend_first_round.bounds(row['cohort'])
                account = project(scoped, targets, start=start, end=end, capital=capital, cost=cost, delay=delay,
                                  policy='core_cash' if role == 'base' else 'formation', dividend=True)
                capture(row, account)
    return {'roles': formations, 'source_contract': plan['execution']}


def freeze_projection(plan, archive, output, *, candidate=None, cohort=None):
    accounts = []
    def capture(row, account):
        path = output.with_name(f'projected-{len(accounts):03}.json')
        accounts.append({'row': row, 'input_ref': freeze(path, account)})

    if plan['runner'] == 'fire_historical_cost' and candidate is None:
        details = fire(plan, capture, output.parent)
        source = plan
    else:
        require(plan['runner'] == 'dividend_search', 'unsupported stock order projection')
        path = output.with_name('formation.parquet')
        details = active_dividend(plan, archive, candidate, cohort, capture, path)
        raw = path.read_bytes()
        details['members'] = {path.name: {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}}
        source = {**plan, 'accounts': [entry['row'] for entry in accounts]}
    reference = freeze(output, {'schema': 'qr-stock-order-formation-input-v1', 'source': source,
                                'details': details, 'accounts': accounts})
    return reference['sha256']
