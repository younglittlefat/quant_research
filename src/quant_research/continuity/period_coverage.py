"""Frozen calendar coverage and descriptive slices of actual native accounts.

Annual slices retain the original account. They never count as annual cash starts,
new candidates, independent confirmation, or a substitute for missing source data.
"""
import math
from copy import deepcopy
from functools import lru_cache
import numpy as np
import pandas as pd

from .contracts import require, verify_ref
from ..adapters.storage import read_json
from ..core.evaluation import metrics
from ..core.experiment import canonical_hash, EvidenceError


POLICY = {'version': 1, 'start': '2020-01-01', 'end': 'latest_completed_session',
          'accounts': ['continuous', 'annual_cash_start'],
          'analysis': ['calendar_year', 'rolling_12m', 'rolling_36m', 'regimes'],
          'missing_coverage': 'incomplete', 'old_exposure': 'preserved'}


def validate_policy(policy):
    require(policy == POLICY, 'unknown or weakened period coverage policy')


def load_plan(ref, workspace, *, lane, started_at):
    """Use an official all-days calendar through the freeze date, not account dates."""
    plan = read_json(verify_ref(ref, workspace))
    require(plan.get('schema') == 'period_coverage_plan_v1' and plan.get('lane') == lane,
            'period plan schema or lane differs')
    asof = pd.Timestamp(plan['as_of'])
    require(asof.tzinfo is not None, 'period plan as_of needs timezone')
    asof = asof.tz_convert('Asia/Shanghai')
    started = pd.Timestamp(started_at).tz_convert('Asia/Shanghai')
    inherited_refs = []
    if plan.get('inherited_period_plan_ref') is not None:
        # A separately started lane supplement can belong to an already frozen
        # multi-lane goal. Keep its exact horizon; never backdate the task clock
        # or silently move the user's cutoff to the later activation date.
        prior_ref = plan['inherited_period_plan_ref']
        authorization = plan.get('inheritance_authorization_ref')
        require(authorization and plan.get('inheritance_reason'),
                'inherited period scope needs explicit authorization and reason')
        prior = read_json(verify_ref(prior_ref, workspace))
        require(not prior.get('inherited_period_plan_ref'), 'nested period inheritance is unsupported')
        require(all(plan.get(k) == prior.get(k) for k in
                    ('as_of', 'cutoff', 'calendar_ref', 'regimes', 'exposure_note')),
                'inherited period scope differs from the original frozen plan')
        _, inherited_refs = load_plan(prior_ref, workspace, lane=prior['lane'], started_at=prior['as_of'])
        verify_ref(authorization, workspace)
        inherited_refs.append(authorization)
    require((asof.date() >= started.date() or inherited_refs) and asof <= pd.Timestamp.now(tz='Asia/Shanghai'),
            'period plan cutoff is stale or in the future')
    calendar = read_json(verify_ref(plan['calendar_ref'], workspace))
    require(calendar.get('schema') == 'trading_calendar_v1', 'official trading calendar required')
    source = calendar['source_ref']; raw = read_json(verify_ref(source, workspace))
    require(raw.get('code') == 0 and calendar.get('api_name') == 'trade_cal',
            'official calendar provider reply is unavailable')
    records = [dict(zip(raw['data']['fields'], r)) for r in raw['data']['items']]
    require(records and all(r.get('exchange') == 'SSE' and r.get('is_open') in (0,1) for r in records),
            'calendar exchange or flags differ')
    normalized = sorted([{'date':str(pd.Timestamp(r['cal_date']).date()), 'is_open':bool(r['is_open'])}
                         for r in records], key=lambda r:r['date'])
    require(calendar['rows'] == normalized, 'normalized calendar differs from original provider bytes')
    rows = calendar['rows']
    days = pd.DatetimeIndex([r['date'] for r in rows])
    require(days.equals(pd.date_range(POLICY['start'], asof.date(), freq='D')),
            'calendar must contain every day from 2020 through as_of')
    require(all(type(r['is_open']) is bool for r in rows), 'invalid calendar open flags')
    # A same-day close is not available before 16:00 local time.
    sessions = [r['date'] for r in rows if r['is_open'] and
                (pd.Timestamp(r['date']).date() < asof.date() or asof.hour >= 16)]
    require(sessions and plan['cutoff'] == sessions[-1], 'cutoff must equal latest completed official session')
    require(plan.get('data_admission_refs') and plan.get('exposure_note'),
            'period plan needs source admission and prior exposure evidence')
    refs = [ref, plan['calendar_ref'], source, *plan['data_admission_refs'], *inherited_refs]
    for r in plan['data_admission_refs']: verify_ref(r, workspace)
    regimes = plan.get('regimes', [])
    require(regimes and len({r['id'] for r in regimes}) == len(regimes), 'freeze distinct market regimes before returns')
    for r in regimes:
        require(r.get('reason') and POLICY['start'] <= r['start'] <= r['end'] <= plan['cutoff'],
                'invalid frozen regime interval')
    require(all(sum(r['start'] <= day <= r['end'] for r in regimes) == 1 for day in sessions),
            'regime analysis must cover every session exactly once')
    require(isinstance(plan.get('strategy_ids', []), list) and
            len(set(plan.get('strategy_ids', []))) == len(plan.get('strategy_ids', [])),
            'period strategy inventory must contain distinct identities')
    if plan.get('historical_inventory_ref'):
        inventory = read_json(verify_ref(plan['historical_inventory_ref'], workspace))
        require(inventory.get('schema') == 'historical_strategy_inventory_v1' and inventory.get('lane') == lane,
                'historical inventory scope differs')
        ids = [r['candidate_id'] for r in inventory['strategies']]
        require(ids and len(set(ids)) == len(ids) and set(ids) == set(plan.get('strategy_ids', [])),
                'period denominator differs from complete historical inventory')
        refs.append(plan['historical_inventory_ref'])
    return {**plan, 'sessions': sessions, 'plan_sha256': ref['sha256']}, refs


def validate_fixed_research_horizon(plan, task, mandate, workspace):
    """An explicitly revised mandate may pin a new study to a prior same-lane cutoff."""
    pin = mandate.get('fixed_research_horizon')
    require(task['scope'] == 'research' and isinstance(pin, dict)
            and pin.get('task_id') == task['run_id'] and pin.get('lane') == task['lane']
            and pin.get('prior_period_plan_ref') == plan['inherited_period_plan_ref']
            and pin.get('authorization_ref') == plan['inheritance_authorization_ref']
            and pin.get('cutoff') == plan['cutoff'], 'research period differs from authorized fixed horizon')
    prior = read_json(verify_ref(pin['prior_period_plan_ref'], workspace))
    authorization = read_json(verify_ref(pin['authorization_ref'], workspace))
    require(prior['lane'] == task['lane'] and authorization.get('task_id') == task['run_id']
            and authorization.get('fixed_period_plan_ref') == pin['prior_period_plan_ref']
            and authorization.get('cutoff') == pin['cutoff'], 'fixed horizon source or owner scope differs')


def cohorts(plan):
    sessions = plan['sessions']
    result = {'continuous': sessions}
    for year in sorted({s[:4] for s in sessions}):
        result['cash_start_'+year] = [s for s in sessions if s.startswith(year)]
    return result


def definition_bindings(body, plan, workspace):
    """Resolve immutable legacy provenance links without changing the inventory."""
    from .delivery import candidate_identity
    records = body.get('historical_definition_bindings', [])
    if not records:
        return {}, []
    require(body.get('scope') == 'historical_supplement' and plan.get('historical_inventory_ref'),
            'definition bindings belong only to a frozen historical supplement')
    inventory = read_json(verify_ref(plan['historical_inventory_ref'], workspace))
    entries = {r['candidate_id']:r for r in inventory['strategies']}
    aliases = {}; originals = set(); refs = []; verified = set()
    for record in records:
        reference = record['binding_ref']; document = read_json(verify_ref(reference, workspace))
        require(document.get('schema') == 'historical_definition_bindings_v1' and
                document.get('lane') == body['lane'] and
                document.get('period_plan_ref') == body['period_plan_ref'],
                'definition binding belongs to another lane or frozen plan')
        require(document.get('bindings') and isinstance(document['bindings'], list),
                'definition binding must name recovered definitions')
        refs.append(reference)
        for binding in document['bindings']:
            original_id = binding['inventory_candidate_id']; original = entries.get(original_id)
            reconstructed_native = bool(original and original.get('kind') in
                ('frozen_central_identity', 'source_rejected_native_definition') and
                binding.get('relationship') == 'authorized_executable_reconstruction')
            require(original is not None and (original.get('kind') == 'legacy_provenance_instance'
                                              or reconstructed_native),
                    'definition binding must retain a legacy inventory identity')
            require(canonical_hash(original) == binding.get('inventory_entry_sha256') and
                    original.get('run_id') == binding.get('original_run_id') and
                    original.get('original_id') == binding.get('original_item_id'),
                    'definition binding differs from the original provenance entry')
            if reconstructed_native:
                parent = binding.get('parent_experiment')
                definitions = [original.get('experiment'),
                               *(r.get('experiment') for r in original.get('records', []))]
                require(parent and parent in definitions and candidate_identity(parent) == original_id,
                        'native reconstruction must retain the exact parent experiment')
                authorization_ref = binding.get('authorization_ref')
                require(authorization_ref and binding.get('semantic_changes') and
                        binding.get('original_nav_equivalence') is False,
                        'native reconstruction needs explicit authorization and semantic changes')
                authorization = read_json(verify_ref(authorization_ref, workspace))
                require(authorization.get('schema') == 'user_reconstruction_authorization_v1'
                        and authorization.get('user_message'), 'native reconstruction authorization is missing')
                refs.append(authorization_ref)
            else:
                require(not original.get('experiment') and
                        not any(r.get('experiment') for r in original.get('records', [])),
                        'an archived native experiment cannot be rebound')
            experiment = binding['experiment']; cid = candidate_identity(experiment)
            require(experiment.get('lane') == body['lane'] and
                    experiment.get('item_id') == original['original_id'],
                    'recovered experiment differs from the original lane or item')
            require(cid not in entries and cid not in aliases and original_id not in originals,
                    'definition binding collides or rebinds a frozen identity')
            original_refs = [r['source_ref'] for r in original.get('definition_refs', []) if r.get('source_ref')]
            evidence = binding.get('recovery_evidence_refs', [])
            require(original_refs and evidence and binding.get('reason'),
                    'definition binding lacks original and recovery evidence')
            for item in [*original_refs, *evidence]:
                # Large collections bind the same immutable source catalog to
                # many original definitions. Read each exact path/hash once in
                # this check, retaining checks of different paths and rechecking
                # every source on the next admission/completion call.
                key = (item.get('path'), item.get('sha256'))
                if key not in verified:
                    verify_ref(item, workspace); refs.append(item); verified.add(key)
            aliases[cid] = {**binding, 'binding_ref':reference}
            originals.add(original_id)
    return aliases, refs


def load_scope(body, plan, workspace):
    """A separately authorized subset never changes the original frozen plan."""
    ref = body.get('period_scope_ref')
    if not ref:
        return None, []
    scope = read_json(verify_ref(ref, workspace))
    require(set(scope) == {'schema', 'lane', 'run_id', 'started_at', 'period_plan_ref',
                          'authorization_ref', 'native_manifest_ref', 'reason'} and
            scope['schema'] == 'native_period_scope_v1' and scope['reason'],
            'native period scope has unknown overrides or missing evidence')
    require(all(scope[k] == body[k] for k in ('lane', 'run_id', 'started_at', 'period_plan_ref')),
            'native period scope belongs to another task or frozen plan')
    authorization = read_json(verify_ref(scope['authorization_ref'], workspace))
    require(authorization.get('schema') == 'native_period_scope_authorization_v1' and
            authorization.get('native_manifest_ref') == scope['native_manifest_ref'] and
            authorization.get('reason') and authorization.get('evidence_refs'),
            'native period scope requires exact manifest authorization')
    manifest = read_json(verify_ref(scope['native_manifest_ref'], workspace))
    require(manifest.get('schema') == 'read_only_native_scope_mapping_v1' and
            manifest.get('checks_mismatched') == 0 and manifest.get('entry_snapshot_scope'),
            'native period scope requires the complete original identity manifest')
    members = manifest.get('members', [])
    identities = {(m['lane'], m['candidate_id']) for m in members}
    counts = {lane:sum(m['lane'] == lane for m in members) for lane in
              ('adaptive_etf_rotation', 'bank_fire_cashflow', 'trend_following',
               'equity_market_neutral', 'financial_sector_tactical_allocation')}
    require(len(identities) == len(members) == manifest.get('definition_count') ==
            authorization.get('definition_count') and sum(counts.values()) == len(members) and
            counts == authorization.get('lane_counts') and all(counts.values()) and
            manifest.get('period_cells') == len(members)*8 and
            all(m.get('kind') in ('frozen_central_identity', 'source_rejected_native_definition')
                for m in members), 'native period scope manifest is incomplete or contains foreign definitions')
    ids = [m['candidate_id'] for m in members if m['lane'] == body['lane']]
    require(ids and set(ids) <= set(plan['strategy_ids']) and len(cohorts(plan)) == 8,
            'native period scope differs from original identities or eight cohorts')
    refs = [ref, scope['authorization_ref'], scope['native_manifest_ref'], *authorization['evidence_refs']]
    for item in authorization['evidence_refs']:
        verify_ref(item, workspace)
    return ids, refs


def scope_admission(candidate_ids, body, workspace, *, loaded_plan=None):
    if not body.get('period_scope_ref'):
        return
    plan = loaded_plan if loaded_plan is not None else load_plan(
        body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])[0]
    ids, _ = load_scope(body, plan, workspace)
    require(set(candidate_ids) <= set(ids), 'economic attempt outside the current native period scope')


def supplement_admission(designs, body, workspace, *, execution=True):
    """Admit an exact archived definition for supplementation, never reopen its merits."""
    from .delivery import candidate_identity
    require(body.get('scope') == 'historical_supplement' and body.get('period_plan_ref'),
            'archived definition replay needs a frozen historical supplement task')
    plan, _ = load_plan(body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
    if execution:
        scope_admission([candidate_identity(design) for design in designs], body, workspace, loaded_plan=plan)
    inventory = read_json(verify_ref(plan['historical_inventory_ref'], workspace))
    entries = {r['candidate_id']:r for r in inventory['strategies']}
    aliases, _ = definition_bindings(body, plan, workspace)
    admitted = {}; linked = {}
    for design in designs:
        cid = candidate_identity(design)
        require(cid in entries or cid in aliases, 'supplement design absent from complete frozen inventory', item=design['item_id'])
        if cid in aliases:
            binding = aliases[cid]; originals = [binding['experiment']]
            linked[design['item_id']] = {'inventory_candidate_id':binding['inventory_candidate_id'],
                                       'binding_ref':binding['binding_ref']}
        else:
            row = entries[cid]
            originals = [r['experiment'] for r in row.get('records', []) if r.get('experiment')]
            if row.get('experiment'): originals.append(row['experiment'])
        require(any(canonical_hash(design) == canonical_hash(original) for original in originals),
                'supplement must retain the entire original frozen experiment', item=design['item_id'])
        admitted[design['item_id']] = cid
    return {'schema':'archived_definition_supplement_v1','period_plan_ref':body['period_plan_ref'],
            'historical_inventory_ref':plan['historical_inventory_ref'],'definitions':admitted,
            **({'definition_bindings':linked} if linked else {}),
            'status':'descriptive_supplement_only','deployment_allowed':False,
            'scope':'Original decisions, failures and exposure remain; this is no new hypothesis or reopening.'}


def validate_historical_scopes(mandate, workspace):
    """Only archived asset/cadence differences may be separately bound."""
    from .delivery import candidate_identity
    scopes = mandate.get('historical_execution_scopes', {})
    require(isinstance(scopes, dict), 'historical execution scopes must be keyed by candidate identity')
    for cid, row in scopes.items():
        require(row.get('scope') == 'historical_supplement' and row.get('reason') and
                row.get('evidence_refs'), 'historical execution scope lacks original evidence')
        original = row.get('experiment', {})
        require(original.get('lane') == mandate['lane'] and candidate_identity(original) == cid,
                'historical execution scope differs from archived definition')
        changes = row.get('constraints', {})
        require(changes and set(changes) <= {'assets', 'holding_sessions'},
                'historical scope may change only original assets and cadence')
        if 'assets' in changes:
            assets = changes['assets']
            require(isinstance(assets, list) and assets and len(set(assets)) == len(assets) and
                    all(isinstance(a, str) and a for a in assets), 'invalid historical assets')
        if 'holding_sessions' in changes:
            bounds = changes['holding_sessions']
            require(isinstance(bounds, list) and len(bounds) == 2 and
                    all(type(v) is int for v in bounds) and 1 <= bounds[0] <= bounds[1] and
                    bounds[0] <= original.get('holding_sessions', 0) <= bounds[1],
                    'historical cadence differs from the original experiment')
        for ref in row['evidence_refs']: verify_ref(ref, workspace)


def implementation_constraints(mandate, body, candidate_id, workspace, *, experiment=None):
    """Ordinary research always uses the unchanged ordinary mandate."""
    row = mandate.get('historical_execution_scopes', {}).get(candidate_id)
    if row is None or body.get('scope') != 'historical_supplement':
        return mandate['constraints']
    validate_historical_scopes({**mandate, 'historical_execution_scopes':{candidate_id:row}}, workspace)
    original = row['experiment']
    if experiment is not None:
        require(canonical_hash(experiment) == canonical_hash(original),
                'historical scope cannot authorize a modified experiment')
    supplement_admission([original], body, workspace, execution=False)
    return {**mandate['constraints'], **row['constraints']}


def _trade_dates(frame):
    days = frame['trade_date']
    return days if pd.api.types.is_datetime64_any_dtype(days.dtype) else pd.to_datetime(days)


def opening_cash_start(tables, identity):
    """Check the original first book row, never a selected year's first row."""
    d = tables['daily_equity']
    days = _trade_dates(d)
    first = days.min()
    row = d.loc[days.eq(first)].iloc[0]
    initial = float(identity['initial_cash'])
    close = lambda a, b: math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-5)
    book = tables.get('daily_account', tables.get('accounting'))
    if book is not None and 'cash_before' in book:
        first_book = book.loc[_trade_dates(book).eq(first)]
        positions = tables.get('positions')
        if positions is None or not {'trade_date','position_before'} <= set(positions): return False
        before = positions.loc[_trade_dates(positions).eq(first), 'position_before']
        return bool(len(first_book) == 1 and close(first_book.iloc[0].cash_before, initial) and before.eq(0).all())
    if 'open_nav_cny' in row and 'cash_available_at_open_cny' in row:
        return close(row.open_nav_cny, initial) and close(row.cash_available_at_open_cny, initial)
    if {'holdings','trade_ledger'} <= set(tables) and {'nav','cash_weight'} <= set(row.index):
        orders = tables['trade_ledger']
        o = orders.loc[_trade_dates(orders).eq(first)]
        holdings = tables['holdings']
        h = holdings.loc[_trade_dates(holdings).eq(first)]
        bought = o.groupby('ts_code').fill_quantity.sum()
        held = h.groupby('ts_code').shares.sum()
        codes = bought.index.union(held.index)
        fresh = (held.reindex(codes,fill_value=0)-bought.reindex(codes,fill_value=0)).abs().le(1e-8).all()
        cash = float(row.nav)*initial*float(row.cash_weight)
        return bool(fresh and close(cash+float((o.fill_notional+o.cost).sum()), initial))
    return False


def _fire_tax_projection(tables):
    """Distinguish native no-tax records from missing or contradictory evidence."""
    taxes = tables.get('tax_ledger')
    if taxes is None:
        return None, 'missing tax_ledger'
    schema = {'trade_date', 'tax_cny'} <= set(taxes)
    if not schema and taxes.shape != (0, 0):
        return None, 'invalid tax_ledger schema'
    if taxes.empty:
        # The native cash engine builds DataFrame(tax_rows), with no columns
        # when no taxable sale occurred. Confirm every actual order's tax is
        # zero; a sum of zero could hide offsetting or non-finite amounts.
        orders = tables.get('orders')
        if orders is None:
            return None, 'empty tax_ledger without orders'
        if not orders.empty:
            if 'dividend_tax_cny' not in orders:
                return None, 'empty tax_ledger without order tax amounts'
            order_tax = pd.to_numeric(orders.dividend_tax_cny, errors='coerce')
            if order_tax.isna().any() or not np.isfinite(order_tax).all():
                return None, 'empty tax_ledger with invalid order tax amounts'
            if order_tax.ne(0.).any():
                return None, 'empty tax_ledger conflicts with nonzero order taxes'
        return pd.Series(dtype='float64', index=pd.DatetimeIndex([])), None
    dates = pd.to_datetime(taxes.trade_date, errors='coerce')
    amounts = pd.to_numeric(taxes.tax_cny, errors='coerce')
    if dates.isna().any() or amounts.isna().any() or not np.isfinite(amounts).all():
        return None, 'invalid tax_ledger dates or amounts'
    # Keep original row order and summation, including multiple lots on a day.
    return pd.Series(amounts.to_numpy(), index=dates), None


def _weight_claim_pnl(tables, dates):
    """Attribute saved segregated CNY rights by original symbol, not spendable cash."""
    daily = tables['daily_equity'].copy()
    claims = tables.get('segregated_cash_rights')
    if 'segregated_claim_cny' not in daily and claims is None:
        return pd.DataFrame(index=dates)
    require(claims is not None and 'segregated_claim_cny' in daily,
            'weight-account segregated claim bridge missing')
    require({'trade_date', 'event_id', 'old_symbol', 'amount_cny'} <= set(claims),
            'weight-account segregated claim schema invalid')
    claims = claims.copy()
    claims['trade_date'] = pd.to_datetime(claims.trade_date, errors='coerce')
    require(claims.trade_date.notna().all() and claims.trade_date.isin(dates).all()
            and claims.old_symbol.notna().all() and claims.event_id.notna().all()
            and not claims.duplicated(['trade_date', 'event_id']).any(),
            'weight-account segregated claim keys invalid')
    amounts = pd.to_numeric(claims.amount_cny, errors='coerce')
    observed = pd.to_numeric(daily.segregated_claim_cny, errors='coerce')
    require(np.isfinite(amounts).all() and np.isfinite(observed).all(),
            'weight-account segregated claim amounts invalid')
    claims['amount_cny'] = amounts
    values = claims.pivot_table(index='trade_date', columns='old_symbol',
                                values='amount_cny', aggfunc='sum').reindex(dates).fillna(0.)
    require(np.allclose(values.sum(axis=1), observed.to_numpy(), rtol=0, atol=1e-5),
            'weight-account segregated claim ledger differs from original daily NAV bridge')
    values = values.loc[:, values.ne(0.).any(axis=0)]
    return values.diff().fillna(values.iloc[0])


@lru_cache(maxsize=32)
def _period_windows(account_dates, sessions, regimes, as_of, policy_start):
    """Compile immutable slices for accounts with exactly the same calendar."""
    dates = pd.DatetimeIndex(account_dates)
    spans = {'continuous': dates}
    for year in sorted(set(dates.year)):
        spans['year_'+str(year)] = dates[dates.year == year]
    # Calendar months, evaluated at each actual month end and at the final cutoff.
    calendar = pd.DatetimeIndex(pd.to_datetime(sessions))
    ends = pd.Series(calendar, index=calendar).groupby(calendar.to_period('M')).last()
    for months in (12, 36):
        for end in ends:
            if end not in dates:
                continue
            left = end-pd.DateOffset(months=months)
            # Require a complete calendar duration, allowing the first holiday gap.
            if left < pd.Timestamp(policy_start)-pd.Timedelta(days=1):
                continue
            ix = dates[(dates > left) & (dates <= end)]
            expected = calendar[(calendar > left) & (calendar <= end)]
            anchors = calendar[calendar <= left]
            # Daily returns need the preceding actual valuation session. A late
            # start is valid once it covers that anchor and every required day;
            # holidays do not stand in for missing observations. Keep the original
            # global cash-start boundary where no prior plan session exists.
            anchored = (len(anchors) and anchors[-1] in dates) or (
                not len(anchors) and dates[0] == calendar[0])
            if len(ix) >= 2 and anchored and ix.equals(expected):
                spans[f'rolling_{months}m_'+str(end.date())] = ix
    for name, start, end in regimes:
        ix = dates[(dates >= start) & (dates <= end)]
        if len(ix): spans['regime_'+name] = ix
    iso_dates = [str(day.date()) for day in dates]
    windows = []
    for name, ix in spans.items():
        lo = dates.get_loc(ix[0])
        hi = dates.get_loc(ix[-1]) + 1
        partial = name.startswith('year_') and (
            pd.Timestamp(as_of).date() < pd.Timestamp(f'{ix[-1].year}-12-31').date()
            or not ix.equals(calendar[calendar.year == ix[-1].year]))
        windows.append((name, lo, hi, canonical_hash(iso_dates[lo:hi]), partial))
    return tuple(windows)


def _period_flow_sum(series, dates):
    if series is None:
        return None
    positions = dates.get_indexer(series.index)
    dense = isinstance(series.dtype, np.dtype) and series.dtype.kind in 'biuf' and not series.hasnans
    values = series.to_numpy() if dense else None

    def total(lo, hi):
        # Select in ledger order. Multiple lots and off-calendar dates keep
        # the same semantics as testing membership of every original cash row.
        selected = (positions >= lo) & (positions < hi)
        return float(values[selected].sum() if dense else series.iloc[selected].sum())

    return total


def analyze(tables, identity, plan, *, native_pnl=None):
    """Derive all periods from daily returns/flows without executing a new account."""
    d = tables['daily_equity'].copy()
    d['trade_date'] = _trade_dates(d)
    d = d.set_index('trade_date')
    dates = d.index
    require(dates.is_unique and dates.is_monotonic_increasing, 'invalid period account calendar')
    returns = d.daily_return
    full_nav = (1+returns).cumprod()
    full_peak = full_nav.cummax().clip(lower=1.)
    underwater = full_nav < full_peak-1e-12
    underwater_age = underwater.astype(int).groupby((~underwater).cumsum()).cumsum()
    pnl = None
    if 'positions' in tables and 'pnl_contribution_cny' in tables['positions']:
        frame = tables['positions'].copy(); frame['trade_date'] = _trade_dates(frame)
        pnl = frame.pivot_table(index='trade_date',columns='ts_code',values='pnl_contribution_cny',aggfunc='sum').reindex(dates).fillna(0.)
    elif {'holding_ledger','order_ledger','corporate_action_ledger'} <= set(tables):
        from .account_summary import account_pnl
        frame = account_pnl(tables, identity['initial_cash']); frame['trade_date'] = _trade_dates(frame)
        pnl = frame.pivot_table(index='trade_date',columns='ts_code',values='pnl_contribution_cny',aggfunc='sum').reindex(dates).fillna(0.)
    elif {'daily_account','positions','fills','corporate_actions','execution_contract'} <= set(tables):
        from .account_summary import trend_pnl
        pnl = trend_pnl(tables) if native_pnl is None else native_pnl.copy(deep=False)
        pnl.index = pd.to_datetime(pnl.index)
    elif {'holdings','trade_ledger'} <= set(tables) and 'nav' in d:
        holdings=tables['holdings'].copy(); orders=tables['trade_ledger'].copy()
        codes=sorted(set(holdings.ts_code)|set(orders.ts_code))
        def wide(frame, field):
            frame=frame.copy();frame['trade_date']=pd.to_datetime(frame.trade_date)
            return frame.pivot_table(index='trade_date',columns='ts_code',values=field,aggfunc='sum').reindex(
                index=dates,columns=codes).fillna(0.)
        values=wide(holdings,'market_value')
        pnl=values.diff().fillna(values.iloc[0])-wide(orders,'fill_notional')-wide(orders,'cost')
        if 'noncash_transfer_cny' in holdings:
            pnl -= wide(holdings, 'noncash_transfer_cny')
        claim_pnl = _weight_claim_pnl(tables, dates)
        if len(claim_pnl.columns):
            pnl = pnl.add(claim_pnl, fill_value=0.)
        nav=d.nav*identity['initial_cash'];changes=nav.diff();changes.iloc[0]=nav.iloc[0]-identity['initial_cash']
        require(np.allclose(pnl.sum(axis=1),changes,rtol=0,atol=1e-5),
                'weight-account period attribution fails original NAV reconciliation')
    if 'cash_weight' in d: cash_weight = d.cash_weight
    elif {'cash_cny','nav_cny'} <= set(d): cash_weight = d.cash_cny/d.nav_cny
    elif 'daily_account' in tables and {'cash_after','reported_nav'} <= set(tables['daily_account']):
        book = tables['daily_account'].copy(); book['trade_date'] = _trade_dates(book)
        book = book.set_index('trade_date').reindex(dates)
        cash_weight = book.cash_after/book.reported_nav
    else: cash_weight = None
    windows = _period_windows(tuple(dates), tuple(plan['sessions']),
        tuple((r['id'], r['start'], r['end']) for r in plan['regimes']), plan['as_of'], POLICY['start'])
    drawdown = full_nav/full_peak-1
    orders = tables.get('trade_ledger')
    native_orders = None
    if orders is not None and 'cost' in orders:
        native_orders = orders.cost.set_axis(pd.DatetimeIndex(_trade_dates(orders)))
    actions = tables.get('corporate_actions')
    paid_cash = None
    if actions is not None and {'trade_date','phase','cash'} <= set(actions):
        paid = actions.phase.isin(['weekend_pay_open','pay_close'])
        paid_cash = actions.cash[paid].set_axis(pd.DatetimeIndex(_trade_dates(actions)[paid]))
    fire_tax, fire_tax_missing = _fire_tax_projection(tables) if identity.get('fire') else (None, None)
    order_sum = _period_flow_sum(native_orders, dates)
    distribution_sum = _period_flow_sum(paid_cash, dates)
    tax_sum = _period_flow_sum(fire_tax, dates)
    # For a column-contiguous float64 book numpy reduces each asset in exactly
    # pandas' original order. Other layouts retain the labelled pandas path.
    pnl_values = None
    if pnl is not None and pnl.index.equals(dates):
        values = pnl.to_numpy()
        if values.dtype == np.float64 and values.flags.f_contiguous and not np.isnan(values).any():
            pnl_values = values
    drawdown_values = drawdown.to_numpy() if not drawdown.hasnans else None
    cash_values = (cash_weight.to_numpy() if cash_weight is not None and cash_weight.dtype == np.float64
                   and not cash_weight.hasnans else None)
    flow_names = ('withdrawal_cny', 'unmet_withdrawal_cny', 'distribution_cny', 'paid_distribution_cny',
                  'forced_sale_count', 'reserve_breach', 'commission_cny', 'fee_cny', 'cost_cny', 'traded_cny', 'turnover')
    balance_names = ('nav_cny', 'nav', 'cash_cny', 'receivable_cny', 'reserve_cny', 'total_wealth_cny')
    flows = {name: d[name] for name in flow_names if name in d}
    # Keep pandas' nullable and skip-NA semantics on columns that need them.
    # Plain numeric columns reduce the same original ordered values directly.
    dense_flows = {name: col.to_numpy() for name, col in flows.items()
                   if isinstance(col.dtype, np.dtype) and col.dtype.kind in 'biuf' and not col.hasnans}
    balances = {name: d[name].array for name in balance_names if name in d}
    underwater_flags = underwater.to_numpy()
    ages = underwater_age.to_numpy()
    return_values = returns.to_numpy()
    result = {}
    for key, lo, hi, calendar_hash, partial in windows:
        span = slice(lo, hi)
        ix = dates[span]
        row = {'start':str(ix[0].date()), 'end':str(ix[-1].date()), 'sessions':hi-lo,
               'calendar_sha256':calendar_hash,
               'metrics':metrics(return_values[span]) if hi-lo >= 2 else None,
               'drawdown_from_original_account_peak':float(drawdown_values[span].min() if drawdown_values is not None else drawdown.iloc[span].min()),
               'underwater_sessions':int(underwater_flags[span].sum()),
               'max_underwater_sessions_from_original_peak':int(ages[span].max()),
               'unrecovered_at_period_end':bool(underwater_flags[hi-1]),
               'partial_calendar_year':partial,
               'flow_totals':{}, 'ending_balances':{}}
        row['mean_cash_weight'] = None
        if cash_weight is not None:
            row['mean_cash_weight'] = float(cash_values[span].mean() if cash_values is not None else cash_weight.iloc[span].mean())
        row['asset_pnl_cny'] = None
        if pnl is not None:
            totals = (zip(pnl.columns, pnl_values[span].sum(axis=0)) if pnl_values is not None
                      else pnl.reindex(ix).sum().items())
            row['asset_pnl_cny'] = {str(k):float(v) for k,v in totals}
        row['missing_period_fields'] = (['native instrument attribution'] if pnl is None else [])+(
            ['cash weight'] if cash_weight is None else [])
        for name, col in flows.items():
            values = dense_flows.get(name)
            row['flow_totals'][name] = float(values[span].sum() if values is not None else col.iloc[span].sum())
        row['ending_balances'] = {name: float(values[hi-1]) for name, values in balances.items()}
        # FSTA daily cost is a return fraction. Its signed-fill ledger carries
        # the actual CNY cost; retain that unit instead of summing the fraction.
        if order_sum is not None:
            row['flow_totals']['native_order_cost_cny'] = order_sum(lo, hi)
        if distribution_sum is not None:
            row['flow_totals']['paid_distribution_cny'] = distribution_sum(lo, hi)
        if identity.get('fire'):
            requested = row['flow_totals'].get('withdrawal_cny', 0.)+row['flow_totals'].get('unmet_withdrawal_cny', 0.)
            if tax_sum is not None:
                tax = tax_sum(lo, hi)
                row['flow_totals']['dividend_tax_cny'] = tax
                if 'paid_distribution_cny' in row['flow_totals']:
                    row['flow_totals']['net_paid_distribution_cny'] = row['flow_totals']['paid_distribution_cny']-tax
            net_paid = row['flow_totals'].get('net_paid_distribution_cny')
            row['net_paid_distribution_to_requested_withdrawal'] = net_paid/requested if requested and net_paid is not None else None
            row['missing_fire_fields'] = [c for c in ('reserve_cny','total_wealth_cny') if c not in d]
            if fire_tax_missing:
                row['missing_fire_fields'].append(fire_tax_missing)
        result[key] = row
    return {'version':1, 'plan_sha256':plan['plan_sha256'], 'periods':result,
            'opening_cash_start':opening_cash_start(tables, identity),
            'scope':'Inherited account slices; historical descriptive evidence, not fresh funding or independent OOS.'}


_TREND_DATA_EXCEPTION_PREFIX = 'native-period-data-exception:'
_TREND20_HISTORY_CIDS = {
    '038ebc8254a484c8b59235f085a47bb2aefdc9d94bee604a37d92b042e8c2c5f': 'correlation window unavailable',
    '3a22d1f1381a55e6ce7865906e136319642335f5f7edd0b8f4a203cb644a24cd': 'correlation window unavailable',
    '60e92437aa3cd8c776c681ee8f45fbe800fc4f05ba74c6edc907dde9cf0cbfaa': 'correlation window unavailable',
    '62a7bfcce15325b260f39b3f59434169194fa313f01e3ab36d8b6a21b9c9f45a': 'correlation window unavailable',
    'e49f867e5bbaaeefbe7b044ef4848707bd8d418dff514de617318a1bb2e6f3c0': 'correlation window unavailable',
    '17e108c4b8e723878a05ed3e2d8c90e6940e12b70a6c5b09d49443ed13ca5fb3': 'full return history unavailable',
    '2f12cb3a7b58f8e7ba9c09ff33e5d2fb68483b431e94591612108f79ca19ecb4': 'full return history unavailable',
    '960413824316903ee2c9d5c127937c3f9a1f16a71e4b4a2ba6b02a0077d2ba43': 'full return history unavailable',
    'a94b78643980771955116810a59ce19b24c4eff9f8cf02a03f1f3150891d1c72': 'full return history unavailable',
    'b4841bde2bdf39ab7116c934f138f14180b167d33e10b7352df1b6a8992281db': 'full return history unavailable',
}


def _trend20_data_exceptions(body, plan, selected_ids, current, specs, rows, workspace):
    """Read only the twenty Parent-approved original history gaps from task delivery."""
    deliveries = [r for r in body.get('deliveries', [])
                  if str(r.get('item_id', '')).startswith(_TREND_DATA_EXCEPTION_PREFIX)]
    if not deliveries:
        return [], []
    require(body['lane'] == 'trend_following' and all(
        r.get('classification') == 'inherited' and r.get('status') == 'blocked' and
        not any(r.get(k) for k in ('comparison_id', 'trial_id', 'economic_review_ref'))
        for r in deliveries), 'data exception requires original blocked inherited deliveries')
    refs, verified = [], {}
    def evidence(ref):
        require(isinstance(ref, dict) and isinstance(ref.get('path'), str) and ref['path'] and
                isinstance(ref.get('sha256'), str) and len(ref['sha256']) == 64 and
                all(c in '0123456789abcdef' for c in ref['sha256']),
                'data exception requires a complete immutable evidence reference')
        key = canonical_hash(ref)
        if key not in verified:
            verified[key] = verify_ref(ref, workspace); refs.append(ref)
        return verified[key]
    result_refs = {canonical_hash(r['result_ref']):r['result_ref'] for r in deliveries}
    require(len(result_refs) == 1, 'twenty data exceptions must bind one exact Parent decision')
    result_ref = next(iter(result_refs.values()))
    document = read_json(evidence(result_ref))
    require(document.get('schema') == 'native_period_data_exception_v1' and
            document.get('status') == 'passed_exact_unrecoverable_original_input_history' and
            document.get('parent') == '/root' and document.get('actual_parent_review') is True and
            document.get('reason'), 'data exception lacks explicit Parent approval')
    require(all(document.get(k) == body[k] for k in
                ('lane', 'run_id', 'started_at', 'period_plan_ref', 'period_scope_ref')),
            'data exception belongs to another task, clock, frozen plan or native scope')
    scope = read_json(evidence(body['period_scope_ref']))
    require(document.get('authorization_ref') == scope['authorization_ref'] and
            document.get('native_manifest_ref') == scope['native_manifest_ref'],
            'data exception differs from exact native scope authorization')
    manifest = read_json(evidence(scope['native_manifest_ref']))
    require(manifest.get('definition_count') == 480 and
            all(document.get(k) == 0 for k in
                ('Source_changes', 'financial_calls', 'completed_added', 'economic_reviews_added')) and
            document.get('scientific_promotion') is False and
            document.get('whole_native_stage_complete') is False,
            'data exception cannot change native membership or count as success')
    evidence_refs = document.get('evidence_refs', [])
    require(isinstance(evidence_refs, list) and evidence_refs and document.get('decision_ref') in evidence_refs,
            'data exception lacks the original readable Parent decision')
    for ref in evidence_refs:
        evidence(ref)
    # These are the actual archived attempts, not a new failed precheck being
    # promoted to an exception. Every row below must match its provider original.
    attempts = {}
    for cohort in ('continuous', 'cash_start_2020'):
        matches = [ref for ref in evidence_refs if ref['path'].replace('\\', '/').endswith(
            '/'+cohort+'-v2/manifest.json')]
        require(len(matches) == 1, 'data exception lacks original recovery attempt manifest')
        attempts[cohort] = read_json(evidence(matches[0]))['providers']
        require(isinstance(attempts[cohort], dict), 'data exception original provider manifest differs')
    for symbol in ('159980.SZ', '159981.SZ', '159985.SZ'):
        for suffix in ('/official/'+symbol+'.html', '/fund_daily-'+symbol+'-0.json',
                       '/fund_adj-'+symbol+'-0.json'):
            require(any(ref['path'].replace('\\', '/').endswith(suffix) for ref in evidence_refs),
                    'data exception lacks original official listing or API evidence')
    expected = {(cid, cohort) for cid in _TREND20_HISTORY_CIDS
                for cohort in ('continuous', 'cash_start_2020')}
    cells = document.get('cells', [])
    require(isinstance(cells, list) and all(isinstance(c, dict) for c in cells),
            'data exception must list exact original cells')
    keys = [(c['candidate_id'], c['cohort']) for c in cells]
    require(len(keys) == len(set(keys)) == 20 and set(keys) == expected and
            set(_TREND20_HISTORY_CIDS) <= set(selected_ids) and
            {r['item_id'] for r in deliveries} == {
                _TREND_DATA_EXCEPTION_PREFIX+cid+':'+cohort for cid, cohort in expected} and
            len(deliveries) == 20, 'data exception differs from the exact twenty approved original cells')
    missing = {(r['candidate_id'], r['cohort']) for r in current['missing_cohorts']}
    require(expected <= missing, 'data exception overlaps completed original coverage')
    by_id = {s['comparison_id']:s for s in specs}
    successful = [by_id[r['comparison_id']] for r in rows if r['comparable']]
    windows = cohorts(plan); accepted = []
    short = [{'symbol':'159980.SZ', 'listed_date':'2019-12-24', 'finite_returns':6},
             {'symbol':'159981.SZ', 'listed_date':'2020-01-17', 'finite_returns':0},
             {'symbol':'159985.SZ', 'listed_date':'2019-12-05', 'finite_returns':19}]
    for cell in cells:
        cid, cohort = cell['candidate_id'], cell['cohort']
        days = windows[cohort]; target = {'start':days[0], 'end':days[-1]}
        require(cell['window'] == target and cell.get('first_formation') == days[0] == '2020-01-02' and
                cell.get('required_finite_returns') == 63 and
                isinstance(cell.get('missing_fields'), str) and cell['missing_fields'] and cell.get('reason') and
                sorted(cell.get('observed_short_histories', []), key=lambda r:r['symbol']) == short,
                'data exception changes original window, formation or missing history')
        require(not any(s['candidate_id'] == cid and s['window'] == target for s in successful),
                'data exception overlaps an actual successful comparison')
        attempt = cell['actual_prepare_attempt']; original = attempts[cohort].get(cell['frozen_provider_key'])
        error = 'continuity: '+_TREND20_HISTORY_CIDS[cid]+'; {}'
        require(attempt.get('tag') == cohort+'-v2' and
                {k:v for k,v in attempt.items() if k != 'tag'} == original and
                attempt.get('status') == 'source_or_definition_gap' and attempt.get('error_type') == 'EvidenceError' and
                attempt.get('error') == error and _TREND20_HISTORY_CIDS[cid] in attempt.get('traceback', '') and
                any(u.get('candidate_id') == cid and u.get('role') == 'candidate' for u in attempt.get('uses', [])),
                'data exception differs from the actual original restore failure')
        evidence(attempt['warning_ref'])
        accepted.append({**{k:cell[k] for k in ('candidate_id', 'cohort', 'window', 'first_formation',
                        'required_finite_returns', 'missing_fields', 'observed_short_histories', 'reason')},
                         'result_ref':result_ref, 'decision_ref':document['decision_ref']})
    return accepted, refs


# This is an immutable, case-specific execution equivalence, not a Source or
# science exception. A separately adopted evidence delivery is required.
_EXECUTION_FIELDS = ('initial_cash', 'cost', 'delay', 'withdrawal',
                     'execution_units', 'slot_limit', 'engine')
_TREND_GAP_CID = '960413824316903ee2c9d5c127937c3f9a1f16a71e4b4a2ba6b02a0077d2ba43'
_TREND_GAP_COMPARISON = 'campaign:fa5fc8ceada95d368b5f6eab8e0c794db8440e58bc7458e475ff96c0e34306d0:TREND61-GAP-RISK'
_EXECUTION_CONTINUITY_PREFIX = 'period-execution-continuity:'
_TREND_GAP_CODE_SHAS = {
    'period_provider': '20e5cc2b3a27ca27fffd8481c594524c05fabc0d2a9c2d4d4ca5c59d326bfdab',
    'original_bridge': 'e25e276f99d39e3483b38af9a9834b93339430896088722e96ad7bfa820cb4ce',
    'original_account': '89659f2e93f29ff95d0178038ba9615981602357d112fec789c2860245862d86',
    'c315_carrier': '57803f6c1f041a834d1d894985683b5c07e0ca7c1704f882d61cd1fbd2ab46ad',
    'c336_router': '06a8652272ac1f327fe6a7b08ee635b10e26b517638eeadd077eece6f91f794c',
}
_TREND_GAP_EVIDENCE_SHAS = {
    'comparison': '2fa0ecec9ac7dcaac997da35692299f0480d8dacdc47a3295495c95a97f2e47c',
    'source_adoption': 'd481b1fec807635a35b544518bddb126ed7fbac6ac54130f44a64713e8fd1519',
    'campaign_archive': '2ea5b870d9b6b650a19e131a722415036bdd83a1ae7d70e4042d62eaa5921567',
    'campaign_summary': 'ba8451268f2687b2900bd5733d59399afbdd5846108746582fd23479003b1e67',
    'economic_review': '40a0046a1d6f35d10a5dc6c2c8194a71ebde0d228b927b2bf54162cece930bd7',
}


def _period_execution_signature(body, spec, days, workspace, *, payload_receiver=None):
    """Project one proven wrapper; never rewrite saved NI or execute old code."""
    payload = {'pairs': spec['pairs'], 'capital': spec['initial_cash'],
               'roles': {role: {field: account['identity'].get(field)
                                for field in _EXECUTION_FIELDS}
                         for role, account in spec['accounts'].items()}}
    if payload_receiver is not None:
        require(type(payload_receiver) is dict and not payload_receiver,
                'execution signature payload receiver must be an empty mapping')
        payload_receiver.update(deepcopy(payload))
    if body.get('lane') == 'adaptive_etf_rotation':
        from quant_research_signal_runtime.role_batch import period_execution_scope
        scoped = period_execution_scope(body, spec, workspace, payload)
        if scoped is not None:
            value, refs = scoped
            return canonical_hash(value), refs
        from .models.period_aer_batch import project_AER_execution_signature
        projected = project_AER_execution_signature(body, spec, days, workspace, payload)
        if projected is not None:
            value, refs = projected
            return canonical_hash(value), refs
    deliveries = [d for d in body.get('deliveries', [])
                  if d.get('item_id') == _EXECUTION_CONTINUITY_PREFIX+spec['comparison_id']
                  and d.get('status') == 'completed']
    if not deliveries:
        return canonical_hash(payload), []
    require(len(deliveries) == 1 and deliveries[0].get('classification') == 'inherited'
            and not any(deliveries[0].get(k) for k in
                        ('trial_id', 'comparison_id', 'economic_review_ref')),
            'execution continuity requires one auxiliary inherited evidence delivery')
    reference = deliveries[0]['result_ref']
    document = read_json(verify_ref(reference, workspace))
    require(document.get('schema') == 'period_execution_continuity_v1'
            and document.get('status') == 'passed_actual_root_execution_continuity_adoption'
            and document.get('author') == '/root'
            and all(document.get(k) is True for k in
                    ('actual_parent_source_and_method_review',
                     'actual_full_NI_and_original_books_review',
                     'same_execution_contract_only'))
            and document.get('scientific_promotion') is False,
            'execution continuity lacks actual Root adoption')
    window = {'start': '2024-01-02', 'end': '2024-12-31'}
    require(body.get('lane') == 'trend_following' and body.get('scope') == 'historical_supplement'
            and body.get('run_id') == 'research-period-trend-20261006'
            and body.get('started_at') == '2026-10-06T08:46:12.677661+00:00'
            and spec['candidate_id'] == document.get('candidate_id') == _TREND_GAP_CID
            and spec['comparison_id'] == document.get('comparison_id') == _TREND_GAP_COMPARISON
            and spec['window'] == document.get('window') == window
            and document.get('cohort') == 'cash_start_2024'
            and document.get('period_plan_ref') == body['period_plan_ref']
            and document.get('comparison_sha256') == canonical_hash(spec)
            and document.get('calendar_sha256') == canonical_hash(days)
            and document.get('from_engine') == 'Gap2024'
            and document.get('to_engine') == 'PeriodTrend',
            'execution continuity scope, identity or original calendar differs')
    refs = [reference]
    originals = {}
    for field, pins in (('source_code_refs', _TREND_GAP_CODE_SHAS),
                        ('original_evidence_refs', _TREND_GAP_EVIDENCE_SHAS)):
        items = document.get(field, {})
        require(set(items) == set(pins), 'execution continuity source evidence is incomplete')
        for name, digest in pins.items():
            ref = items[name]
            require(ref.get('sha256') == digest, 'execution continuity original code/evidence SHA differs')
            path = verify_ref(ref, workspace)
            if 'bytes' in ref:
                require(path.stat().st_size == ref['bytes'], 'execution continuity reference bytes differ')
            refs.append(ref)
            if field == 'original_evidence_refs':
                originals[name] = read_json(path)
    saved = originals['comparison']
    require(all(saved[k] == spec[k] for k in
                ('candidate_id', 'comparison_id', 'accounts', 'pairs', 'initial_cash', 'window', 'sessions'))
            and saved['sessions'] == days,
            'execution continuity differs from original full NI or calendar')
    base_names = ('candidate', 'control', 'reverse', 'original_parent7',
                  'original_parent_corr', 'original_reverse')
    expected = {}
    pairs = {}
    for name in (*base_names, 'base:candidate'):
        for suffix, cost, delay in (('', 1., 1), ('_cost', 2., 1), ('_delay', 1., 2)):
            role = name+suffix
            expected[role] = dict(initial_cash=100000., cost=cost, delay=delay,
                                  withdrawal=False, execution_units=None,
                                  slot_limit=None, engine='Gap2024')
            if name != 'candidate':
                pairs[role] = ['candidate'+suffix, role]
    require(payload == {'pairs': pairs, 'capital': 100000., 'roles': expected},
            'execution continuity original roles, pairs or seven execution fields differ')
    source = originals['source_adoption']
    require(source.get('status') == 'passed_source_only' and source.get('task') == 'C315'
            and source.get('manual_formula_vendor_review') is True
            and source.get('scope') == {'item': 'TREND61-GAP-RISK',
                                       'cohort': 'cash_start_2024', 'window': window},
            'execution continuity original Source admission differs')
    source_hashes = {**_TREND_GAP_CODE_SHAS,
                     'quotes': source['execution_quote_ref']['sha256'],
                     'prediction_quotes': source['prediction_quote_ref']['sha256']}
    for account in spec['accounts'].values():
        identity = account['identity']
        require(canonical_hash(identity) == account['account_id']
                and identity.get('account_window') == window
                and all(identity['sources'].get(k) == v for k, v in source_hashes.items()),
                'execution continuity account address, execution window or source differs')
    summary, archive, review = (originals[k] for k in
                                ('campaign_summary', 'campaign_archive', 'economic_review'))
    require(archive.get('status') == 'passed'
            and archive['summary_ref']['sha256'] == _TREND_GAP_EVIDENCE_SHAS['campaign_summary']
            and summary.get('comparison_id') == _TREND_GAP_COMPARISON
            and summary.get('native_replay_roles') == 9
            and summary.get('technical_association_roles') == 12
            and summary.get('pairs') == 18 and summary.get('table_slots') == 168
            and summary.get('complete') is True and summary.get('errors') == []
            and summary['spec_ref']['sha256'] == _TREND_GAP_EVIDENCE_SHAS['comparison']
            and review.get('comparison_id') == _TREND_GAP_COMPARISON
            and review.get('candidate_id') == _TREND_GAP_CID
            and review.get('comparison_sha256') == canonical_hash(spec)
            and review.get('complete') is True,
            'execution continuity original actual replay, associations or review differs')
    for identity in payload['roles'].values():
        identity['engine'] = 'PeriodTrend'
    return canonical_hash(payload), refs

def campaign_inventory_bindings(body, plan, specs, workspace):
    """Resolve research item labels through their registered immutable definitions."""
    from .delivery import candidate_identity

    if body.get('scope') != 'research' or not plan.get('strategy_ids'):
        return {}, []
    aliases, labels, refs = {}, {}, []
    for spec in specs:
        label = spec.get('item_id')
        if spec.get('kind') != 'campaign' or label not in plan['strategy_ids']:
            continue
        frozen = read_json(verify_ref(spec['plan_ref'], workspace))
        definitions = [entry for entry in frozen['experiments'] if entry['item_id'] == label]
        require(len(definitions) == 1 and canonical_hash(frozen) == spec['campaign_id'] and
                spec['comparison_id'] == 'campaign:'+spec['campaign_id']+':'+label,
                'period campaign differs from its frozen definition', item=label)
        identity = candidate_identity(definitions[0])
        require(definitions[0]['lane'] == body['lane'] and identity == spec['candidate_id'],
                'period candidate identity differs from frozen definition', item=label)
        require(labels.get(label, identity) == identity,
                'period item label names different definitions', item=label)
        require(aliases.get(identity, {}).get('inventory_candidate_id', label) == label and
                (identity not in plan['strategy_ids'] or identity == label),
                'period inventory repeats one economic definition', item=label)
        labels[label] = identity
        aliases[identity] = {'inventory_candidate_id': label}
        refs.append(spec['plan_ref'])
    return aliases, refs


def progress(body, specs, rows, workspace, *, loaded_plan=None):
    if not body.get('period_scope_ref'):
        return _progress(body, specs, rows, workspace, loaded_plan=loaded_plan)
    full, refs = _progress(body, specs, rows, workspace, loaded_plan=loaded_plan)
    current = None
    try:
        loaded = loaded_plan if loaded_plan is not None else load_plan(
            body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
        ids, scope_refs = load_scope(body, loaded[0], workspace)
        current, _ = _progress(body, specs, rows, workspace, loaded_plan=loaded, selected_ids=ids)
        accepted, exception_refs = _trend20_data_exceptions(body, loaded[0], ids, current, specs, rows, workspace)
        excepted = {(r['candidate_id'], r['cohort']) for r in accepted}
        unresolved = [r for r in current.get('missing_cohorts', []) if (r['candidate_id'], r['cohort']) not in excepted]
        current = {**current, 'accepted_data_exceptions':accepted, 'unresolved_missing_cohorts':unresolved,
                   'ready':bool(ids) and not unresolved and not current.get('errors')}
    except (EvidenceError, KeyError, ValueError, OSError) as exc:
        if current is not None:
            return {**current, 'ready':False, 'errors':[*current.get('errors', []), str(exc)],
                    'accepted_data_exceptions':[], 'unresolved_missing_cohorts':current.get('missing_cohorts', []),
                    'period_scope_ref':body['period_scope_ref'], 'full_plan_coverage':full}, [*refs, *scope_refs]
        return {'required':True, 'ready':False, 'errors':[str(exc)], 'full_plan_coverage':full}, refs
    return {**current, 'period_scope_ref':body['period_scope_ref'],
            'full_plan_coverage':full}, [*refs, *scope_refs, *exception_refs]


def _progress(body, specs, rows, workspace, *, loaded_plan=None, selected_ids=None):
    policy = body.get('period_coverage_policy')
    if policy is None:
        return {'required':False, 'ready':True, 'status':'frozen_legacy_task'}, []
    validate_policy(policy)
    if not body.get('period_plan_ref'):
        return {'required':True, 'ready':False, 'errors':['missing frozen period plan']}, []
    try:
        plan, refs = loaded_plan if loaded_plan is not None else load_plan(
            body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
        aliases, binding_refs = definition_bindings(body, plan, workspace)
        research_aliases, campaign_refs = campaign_inventory_bindings(body, plan, specs, workspace)
        aliases.update(research_aliases)
        refs = [*refs, *binding_refs, *campaign_refs]
        expected = cohorts(plan)
        if body.get('formed_service_delivery'):
            from .formed_service_delivery import declared_cohorts
            expected = declared_cohorts(body, expected, workspace)
    except (EvidenceError, KeyError, ValueError, OSError) as exc:
        return {'required':True, 'ready':False, 'errors':[str(exc)]}, []
    by_id = {s['comparison_id']:s for s in specs}
    strategy_ids = (selected_ids if selected_ids is not None else
                    plan.get('strategy_ids') or sorted({s['candidate_id'] for s in specs}))
    if body.get('scope') == 'historical_supplement' and not plan.get('historical_inventory_ref'):
        return {'required':True, 'ready':False, 'errors':['missing complete historical inventory']}, refs
    covered = {}; errors = []; signatures = {}
    for row in rows:
        spec = by_id[row['comparison_id']]
        # Both historical provenance and research labels resolve through verified
        # frozen definitions. The original inventory remains the denominator.
        cid = spec['candidate_id']
        original_id = aliases[cid]['inventory_candidate_id'] if cid in aliases else cid
        if original_id not in strategy_ids:
            if selected_ids is not None:
                continue
            errors.append({'candidate':original_id,'reason':'strategy absent from frozen period inventory'})
            continue
        if not row['comparable'] or not row['economic_review']: continue
        for cohort, days in expected.items():
            target = {'start':days[0], 'end':days[-1]}
            if spec['window'] != target: continue
            if not all(c['start'] == days[0] and c['end'] == days[-1] and c['sessions'] == len(days)
                       for c in row['cohorts'].values()): continue
            identities = [a['identity'] for a in spec['accounts'].values()]
            period_accounts = row.get('period_accounts', {})
            # Older identities may predate account_window. The original native
            # first row and every actual calendar day must still prove funding.
            if (not all(i.get('account_window', target) == target for i in identities) or
                    set(period_accounts) != set(spec['accounts']) or
                    not all(p['opening_cash_start'] and p['calendar_sha256'] == canonical_hash(days)
                            for p in period_accounts.values())):
                errors.append({'candidate':original_id,'cohort':cohort,'reason':'missing actual funded account window'})
                continue
            try:
                signature, continuity_refs = _period_execution_signature(body, spec, days, workspace)
                refs.extend(continuity_refs)
            except (EvidenceError, KeyError, ValueError, TypeError, OSError) as exc:
                errors.append({'candidate': original_id, 'cohort': cohort,
                               'reason': 'invalid execution continuity evidence: '+str(exc)})
                continue
            if original_id in signatures and signatures[original_id] != signature:
                errors.append({'candidate':original_id,'reason':'roles, funding or execution differ across cohorts'})
                continue
            signatures[original_id] = signature
            covered.setdefault(original_id, set()).add(cohort)
    gaps = [{'candidate_id':cid,'cohort':cohort} for cid in strategy_ids
            for cohort in expected if cohort not in covered.get(cid,set())]
    return {'required':True, 'ready':bool(strategy_ids) and not gaps and not errors, 'plan_sha256':plan['plan_sha256'],
            'cutoff':plan['cutoff'], 'planned':len(strategy_ids)*len(expected),
            'completed':sum(len(v) for v in covered.values()), 'missing_cohorts':gaps,
            'errors':errors}, refs
