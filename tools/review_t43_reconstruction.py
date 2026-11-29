"""Compare signed original and opening-rule trend reconstructions and archive their books."""

import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation
from quant_research_backtest_service.t43_reconstruction import CLASSIC, COHORTS, POLICY


def ref(path):
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def order_groups(fills):
    keys = ['trade_date', 'formation_date', 'ts_code', 'side']
    return fills.groupby(keys, sort=True, dropna=False).agg(
        requested=('requested_quantity', 'sum'), filled=('fill_quantity', 'sum'),
        orders=('order_id', 'size'), reason=('reason', lambda s: '|'.join(sorted(set(s)))))


def compare_fills(before, after):
    left, right = order_groups(before), order_groups(after)
    joined = left.join(right, how='outer', lsuffix='_original', rsuffix='_corrected')
    for name in ('requested', 'filled', 'orders'):
        cols = [name + '_original', name + '_corrected']
        joined[cols] = joined[cols].fillna(0).astype('int64')
    changed = joined[joined.filled_original.ne(joined.filled_corrected)]
    reasons = joined.reason_original.fillna('').ne(joined.reason_corrected.fillna(''))
    rows = changed.reset_index().copy()
    for key in ('trade_date', 'formation_date'):
        rows[key] = rows[key].astype(str)
    return {'matched_order_groups': len(joined), 'groups_with_different_fill_quantity': len(changed),
            'groups_with_different_requested_quantity': int(joined.requested_original.ne(joined.requested_corrected).sum()),
            'groups_with_different_reason_or_presence': int(reasons.sum()),
            'first_quantity_changes': rows.head(5).astype(object).where(rows.head(5).notna(), None).to_dict('records')}


def book(account, resolved):
    entries = {Path(r['path']).name: resolved[r['sha256']] for r in account['evidence']}
    tables = read_json(entries['manifest.json'])['tables']
    return {key: pd.read_parquet(entries[entry['file']]) for key, entry in tables.items()}


def account_result(tables, sessions):
    daily, equity = tables['daily_account'], tables['daily_equity']
    positions, fills = tables['positions'], tables['fills']
    days = pd.to_datetime(daily.trade_date).dt.strftime('%Y-%m-%d').tolist()
    require(days == sessions == pd.to_datetime(equity.trade_date).dt.strftime('%Y-%m-%d').tolist()
            and daily.cash_before.iloc[0] == daily.reported_nav.iloc[0] == 100000.
            and (positions.empty or positions.loc[pd.to_datetime(positions.trade_date).eq(pd.Timestamp(days[0])),
                                                  'position_before'].eq(0).all()), 'T43 period or opening balance differs')
    crossed = []
    for i in range(1, len(days)):
        if days[i][:4] == days[i-1][:4]:
            continue
        prev, current = daily.iloc[i-1], daily.iloc[i]
        before = positions[positions.trade_date.astype(str).str[:10].eq(days[i-1])].set_index('ts_code').position_after
        after = positions[positions.trade_date.astype(str).str[:10].eq(days[i])].set_index('ts_code').position_before
        actions = tables['corporate_actions']
        movement = actions.loc[actions.trade_date.astype(str).str[:10].eq(days[i]), 'receivable_delta'].sum()
        require(prev.cash_after == current.cash_before and before.sub(after, fill_value=0).eq(0).all()
                and abs(prev.receivables + movement - current.receivables) < 1e-7
                and abs(current.reported_nav / prev.reported_nav - 1 - equity.daily_return.iloc[i]) < 1e-12,
                'T43 cross-year cash, position, receivable or NAV continuity failed', session=days[i])
        crossed.append(days[i])
    values = metrics(equity.daily_return)
    fills_nonzero = fills.fill_quantity.ne(0)
    return {**values, 'cross_year_openings_checked': crossed, 'terminal_nav_cny': float(daily.reported_nav.iloc[-1]),
            'average_cash_fraction': float((daily.cash_after / daily.reported_nav).mean()),
            'commissions_cny': float(fills.cost.sum()), 'embedded_slippage_cny': float(fills.slippage_cost.sum()),
            'cash_dividends_paid_cny': float(tables['corporate_actions'].loc[
                tables['corporate_actions'].kind.eq('dividend_pay'), 'cash_paid'].sum()),
            'orders': len(fills), 'filled_or_partially_filled': int(fills_nonzero.sum()),
            'partial': int((fills_nonzero & fills.fill_quantity.ne(fills.requested_quantity)).sum()),
            'zero_fills_by_reason': fills.loc[~fills_nonzero, 'reason'].value_counts().to_dict()}


def check_opening_fills(fills, quotes, scenario):
    live = fills.loc[fills.fill_quantity.ne(0)].copy()
    if live.empty:
        return {'nonzero_fills_checked': 0, 'fills_on_flat_full_day_or_zero_reported_volume': 0}
    live['trade_date'] = pd.to_datetime(live.trade_date)
    market = quotes.loc[pd.MultiIndex.from_frame(live[['trade_date', 'ts_code']])].reset_index(drop=True)
    live = live.reset_index(drop=True)
    buy = live.side.eq('buy')
    bps = 10 if scenario == 'cost' else 5
    px = market.observed_open * (1 + buy.map({True: 1, False: -1}) * bps / 10000)
    require(market[['observed_open', 'up_limit', 'down_limit', 'pre_close']].notna().all().all()
            and not market[['opening_halt', 'full_session_halt', 'valuation_only']].any().any()
            and (market.observed_open == live.open).all() and (px - live.execution_price).abs().max() < 1e-10
            and (market.observed_open / market.pre_close - 1).abs().lt(.095).all()
            and (market.observed_open.between(market.down_limit - 1e-9, market.up_limit + 1e-9)).all()
            and not ((buy & market.observed_open.ge(market.up_limit - 1e-9))
                     | (~buy & market.observed_open.le(market.down_limit + 1e-9))).any()
            and px.between(market.down_limit - 1e-9, market.up_limit + 1e-9).all(),
            'corrected nonzero fill disagrees with independent raw market join')
    volume = market.volume_shares if 'volume_shares' in market else market.volume
    return {'nonzero_fills_checked': len(live),
            'fills_on_flat_full_day_or_zero_reported_volume': int((market.high.eq(market.low) | volume.le(0)).sum())}


def original_end_of_day_rejections(fills, quotes):
    blocked = fills[fills.reason.eq('conservative_daily_bar_guard')].copy()
    if blocked.empty:
        return {'rejected_by_combined_guard': 0, 'explained_only_by_whole_day_volume_or_range_within_guard': 0}
    blocked['trade_date'] = pd.to_datetime(blocked.trade_date)
    market = quotes.loc[pd.MultiIndex.from_frame(blocked[['trade_date', 'ts_code']])]
    volume = market.volume_shares if 'volume_shares' in market else market.volume
    hindsight = (volume.le(0) | market.high.eq(market.low))
    other = market.valuation_only | (market.open / market.pre_close - 1).abs().ge(.095)
    return {'rejected_by_combined_guard': len(blocked),
            'explained_only_by_whole_day_volume_or_range_within_guard': int((hindsight & ~other).sum())}


def verified_cells(registry, settings, batch, store, *, include=None, allow_pending=False):
    for row in read_json(batch / 'batch-selection.json')['plans']:
        plan = registry.get(row['trial_id'], row['definition_sha256'], 'research')
        if include is not None and not include(plan):
            continue
        folder = batch / row['plan_sha256']
        event = next((p for p in reversed(sorted(folder.glob('*.json'))) if read_json(p)['event'] == 'verified'), None)
        if event is None and allow_pending:
            continue
        require(event is not None, 'service result has not completed', trial=row['trial_id'])
        observed = read_json(event)
        require(canonical_hash(plan) == row['plan_sha256'] and observed['event'] == 'verified', 'selected service plan changed')
        resolved = {}

        def verified_paths(digests):
            paths = store.resolve_many(digests)
            resolved.update(paths)
            return paths

        manifest = verify_attestation(observed['envelope'], {settings['key_id']: settings['public_key_hex']},
            environment=settings['environment'], trial_id=row['trial_id'], definition_sha256=row['definition_sha256'],
            task_id=plan['task_id'], lane=plan['lane'], plan_revision=plan['plan_revision'],
            build_sha256=settings['build_sha256'], run_id=observed['run_id'], plan_sha256=row['plan_sha256'],
            expected_accounts=plan['accounts'], resolve_many=verified_paths)
        accounts = {(a['role'], a['scenario']): a for a in manifest['accounts']}
        evidence = {}
        bundle = manifest['artifact_ref']['sha256']
        source = resolved[bundle]
        for entry in read_json(source)['files'].values():
            sha = entry['sha256']
            evidence[sha] = {'path': str(resolved[sha]), 'sha256': sha, 'bytes': entry['byte_size']}
        checkpoints = Path(settings['archive_root']) / 'runs' / settings['environment'] / observed['run_id']
        for p in (event, source, checkpoints / 'replay.json', checkpoints / 'verification.json'):
            f = ref(p)
            evidence[f['sha256']] = f
        yield plan, manifest, accounts, resolved, observed, evidence


def load_cells(registry, settings, batch, store, item='T43-CROSSASSET'):
    cells, evidence = {}, {}
    for plan, manifest, accounts, resolved, observed, objects in verified_cells(registry, settings, batch, store):
        require(plan['execution'].get('item') == item, 'selected plan belongs to a different strategy')
        required = {'T43-CROSSASSET': 12, 'TREND58-VOLUME-MAGNITUDE': 24}[item]
        require(len(accounts) == len(manifest['accounts']) == required, 'signed trend role count differs')
        cohort, = {a['cohort'] for a in accounts.values()}
        key = manifest['evaluation']['opening_policy'], cohort
        require(key not in cells and observed['new_accounts'] == required and observed['reused_verified_accounts'] == 0,
                'trend cell duplicated or fresh account work incomplete')
        evidence.update(objects)
        cells[key] = (manifest, accounts, resolved, observed)
    require(set(cells) == {(m, c) for c in COHORTS for m in (CLASSIC, POLICY)}, 'T43 16-cell matrix incomplete')
    return cells, evidence


def review(cells, calendars, quotes):
    rows = {}
    for cohort in COHORTS:
        pair = [cells[mode, cohort] for mode in (CLASSIC, POLICY)]
        sessions = calendars[cohort]
        current = {'start': sessions[0], 'end': sessions[-1], 'sessions': len(sessions), 'versions': {}, 'accounts': {}}
        for manifest, _, _, event in pair:
            kind = manifest['evaluation']['opening_policy']
            current['versions'][kind] = {k: event[k] for k in ('run_id', 'trial_id', 'definition_sha256',
                'plan_sha256', 'artifact', 'client_started_at', 'observed_at', 'client_seconds_including_readback',
                'independent_readback_seconds', 'new_accounts', 'reused_verified_accounts')}
            current['versions'][kind]['qualification'] = manifest['evaluation']['qualification']
        expected_roles = {role for role, _ in pair[0][1] if not role.startswith('base:')}
        require(set(pair[0][0]['evaluation']['formations']) >= expected_roles, 'missing exogenous formation streams')
        for role in sorted(expected_roles):
            l, r = [p[0]['evaluation']['formations'][role] for p in pair]
            require(l == r, 'opening rule changed an exogenous formation stream', role=role)
        require(pair[0][1].keys() == pair[1][1].keys(), 'T43 policies use different account sets')
        for name in sorted(pair[0][1]):
            left, right = [book(accounts[name], resolved) for _, accounts, resolved, _ in pair]
            key = '/'.join(name)
            require(left.keys() == right.keys() and len(left) == 8, 'T43 account table set differs')
            same_fills = left['fills'].drop(columns='reason').equals(right['fills'].drop(columns='reason'))
            current['accounts'][key] = {CLASSIC: account_result(left, sessions), POLICY: account_result(right, sessions),
                'order_comparison': compare_fills(left['fills'], right['fills']),
                'raw_opening_checks': check_opening_fills(right['fills'], quotes, name[1]),
                'original_guard_checks': original_end_of_day_rejections(left['fills'], quotes),
                'table_equality_between_rules': {k: frame.equals(right[k]) for k, frame in left.items()},
                'fills_identical_excluding_reason': same_fills,
                'changed_reason_labels': int(left['fills'].reason.ne(right['fills'].reason).sum()) if same_fills else None,
                'days_with_different_nav': int(left['daily_account'].reported_nav.ne(right['daily_account'].reported_nav).sum())}
            if name == ('candidate', 'normal'):
                for mode, tables in ((CLASSIC, left), (POLICY, right)):
                    orders = tables['fills']
                    dates = pd.to_datetime(orders.trade_date).dt.strftime('%Y-%m-%d')
                    cases = orders[orders.ts_code.eq('513520.SH') & dates.isin(('2024-01-17', '2024-01-31'))]
                    current['accounts'][key][mode]['announced_halt_orders'] = cases.to_dict('records')
        rows[cohort] = current
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('release', 'batch', 'calendar', 'opening_source', 'out'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--item', choices=['T43-CROSSASSET', 'TREND58-VOLUME-MAGNITUDE'], default='T43-CROSSASSET')
    args = parser.parse_args()
    cfg = read_json(args.release / 'installation.json')
    store = CentralStore(prefix=cfg['store_prefix'], archive_root=cfg['archive_root'])
    registry = PlanRegistry([], plan_dir=args.release / 'plans')
    cells, evidence = load_cells(registry, cfg, args.batch, store, args.item)
    research = CentralStore()
    quote_ref = read_json(args.opening_source)['frozen_quote_ref']
    quotes = pd.read_parquet(research.resolve(quote_ref['sha256']))
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    rows = review(cells, read_json(args.calendar), quotes.set_index(['trade_date', 'ts_code'], verify_integrity=True))
    # The research store outlives this engineering service instance.
    archived = research.archive_evidence(evidence.values(), Path.cwd())
    schema = 't43-historical-reconstruction-review-v1' if args.item == 'T43-CROSSASSET' else 'trend-historical-reconstruction-review-v1'
    write_json(args.out, {'schema': schema, 'item': args.item, 'cohorts': rows,
                          'archived_service_objects': archived, 'calendar_ref': ref(args.calendar)})


if __name__ == '__main__':
    main()
