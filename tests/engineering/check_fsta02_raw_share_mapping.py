"""Read-only reconciliation of the FSTA02-01 2020 adjusted-unit book and its raw sources."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import monotonic

import numpy as np
import pandas as pd

from quant_research.adapters.market_inputs import stock_actions
from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.continuity.contracts import require
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_backtest_service.historical_replay import _frozen_frame, _load, _manifest
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope


KEYS = ['trade_date', 'ts_code']
OLD_QUOTES = ('raw_daily', 'prices', 'limits', 'suspensions', 'lifecycle', 'quote_repairs')


def ref(path):
    path = path.resolve(strict=True)
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def source_ref(snapshot, name):
    entry = snapshot.manifest['entries'][name]
    actual = ref(snapshot.root / entry['file'])
    require(actual['sha256'] == entry['sha256'], 'readback source differs from snapshot', table=name)
    return actual


def dated(frame):
    frame = frame.copy()
    frame['trade_date'] = pd.to_datetime(frame['trade_date'])
    return frame


def books(recipe):
    with historical_catalog_scope(recipe['execution']):
        workspace, plan, _, _, _, gold, _, root, _ = _load(recipe['execution'])
        tables = {}
        for original in gold.values():
            identity = original['account_id']
            if identity not in tables:
                folder, manifest = _manifest(root, original, workspace)
                tables[identity] = {name: _frozen_frame(folder, manifest, name, workspace)
                                    for name in ('frozen_targets', 'holdings', 'trade_ledger')}
    return plan, gold, tables


def audited_scope(snapshot, records, calendar):
    instruments = sorted({code for book in records.values()
                          for code in book['frozen_targets'].loc[book['frozen_targets'].target_weight.gt(0), 'ts_code']})
    selected = {}
    for name in ('prices', 'raw_daily', 'limits'):
        table = dated(snapshot.table(name))
        table = table.loc[table.ts_code.isin(instruments)].copy()
        require(not table.duplicated(KEYS).any(), 'duplicate market observation', table=name)
        selected[name] = table
    raw = selected['raw_daily'].sort_values(['ts_code', 'trade_date'])
    raw['prior_quoted_date'] = raw.groupby('ts_code').trade_date.shift()
    raw['prior_factor'] = raw.groupby('ts_code').adj_factor.shift()
    raw['prior_raw_close'] = raw.groupby('ts_code').close_price.shift()
    raw = raw.rename(columns={name: 'raw_' + name for name in ('open_price', 'close_price', 'high_price', 'low_price',
                                                             'volume', 'amount')})
    original = selected['prices'].loc[lambda table: table.trade_date.isin(calendar)].rename(columns={
        name: 'original_' + name for name in ('open', 'close', 'up_limit', 'down_limit', 'adv20')})
    limits = selected['limits'].rename(columns={'up_limit': 'raw_up_limit', 'down_limit': 'raw_down_limit'})
    panel = original.merge(raw, on=KEYS, how='left', validate='one_to_one')
    panel = panel.merge(limits[KEYS + ['raw_up_limit', 'raw_down_limit']], on=KEYS, how='left', validate='one_to_one')
    panel['has_vendor_quote_and_factor'] = panel.adj_factor.gt(0) & panel.raw_open_price.gt(0) & panel.raw_close_price.gt(0)
    panel['raw_basis_evidence'] = np.where(panel.has_vendor_quote_and_factor, 'observed_raw_and_factor',
                                         'original_panel_suspension_or_lifecycle_flag')
    quote_repairs = dated(snapshot.table('quote_repairs'))
    repairs = quote_repairs.loc[quote_repairs.trade_date.isin(calendar), KEYS + ['reason']]
    require(not repairs.duplicated(KEYS).any(), 'ambiguous original repair reason')
    panel = panel.merge(repairs.rename(columns={'reason': 'original_quote_repair'}), on=KEYS, how='left', validate='one_to_one')
    lifecycle = snapshot.table('lifecycle')[['ts_code', 'list_date', 'delist_date']].copy()
    lifecycle = lifecycle[lifecycle.ts_code.isin(instruments)].set_index('ts_code')
    for column in ('list_date', 'delist_date'):
        lifecycle[column] = pd.to_datetime(lifecycle[column], format='mixed', errors='coerce')
    require(lifecycle.index.is_unique and lifecycle.list_date.notna().all(), 'missing original lifecycle keys')
    expected = pd.MultiIndex.from_product([calendar, instruments], names=KEYS).to_frame(index=False)
    absent = expected.merge(original[KEYS], on=KEYS, how='left', indicator=True, validate='one_to_one')
    absent = absent.loc[absent._merge.eq('left_only'), KEYS].join(lifecycle, on='ts_code')
    return instruments, panel, absent


def account_mapping(panel, gold, accounts):
    observed = panel[KEYS + ['adj_factor', 'raw_open_price', 'raw_close_price', 'is_suspended', 'is_delisted']]
    results = {}
    for identifier, book in accounts.items():
        holds = dated(book['holdings']).loc[lambda table: table.shares.gt(0)].merge(observed, on=KEYS, how='left',
                                                                                   validate='many_to_one')
        trades = dated(book['trade_ledger']).loc[lambda table: table.fill_quantity.gt(0)].merge(observed, on=KEYS,
                                                                                              how='left', validate='many_to_one')
        equivalent_holdings = holds.shares * holds.adj_factor
        equivalent_fills = trades.fill_quantity * trades.adj_factor
        price_residual = trades.price - trades.raw_open_price * trades.adj_factor
        value_residual = holds.market_value - equivalent_holdings * holds.raw_close_price
        summary = {'roles': [name for name, body in gold.items() if body['account_id'] == identifier],
                   'original_manifest_sha256': next(body['manifest_sha256'] for body in gold.values()
                                                    if body['account_id'] == identifier),
                   'holdings': len(holds), 'holdings_with_same_day_raw_factor': int(equivalent_holdings.notna().sum()),
                   'noninteger_equivalent_holdings': int((equivalent_holdings - equivalent_holdings.round()).abs().gt(1e-8).sum()),
                   'holdings_missing_factor_and_no_suspension': int((holds.adj_factor.isna() & holds.is_suspended.ne(True)).sum()),
                   'max_held_value_residual_cny': float(value_residual.abs().max()),
                   'fills': len(trades), 'fills_with_same_day_raw_factor': int(equivalent_fills.notna().sum()),
                   'noninteger_equivalent_fills': int((equivalent_fills - equivalent_fills.round()).abs().gt(1e-8).sum()),
                   'equivalent_fills_on_hundred_share_lots': int(((equivalent_fills / 100) - (equivalent_fills / 100).round()).abs().le(1e-8).sum()),
                   'max_fill_price_residual_cny_per_adjusted_unit': float(price_residual.abs().max())}
        results[identifier] = summary
    return results


def ordinary_actions(stock, calendar, instruments, panel, books, gold):
    events, issues = stock_actions(stock.table('dividend'), calendar, set(instruments))
    normalized = pd.DataFrame(events)
    jumps = panel[panel.adj_factor.sub(panel.prior_factor).abs().gt(1e-8)].copy()
    matches = jumps.merge(normalized[['ts_code', 'ex_date', 'event_id']], left_on=['ts_code', 'trade_date'],
                         right_on=['ts_code', 'ex_date'], how='left', validate='one_to_many')
    missing = matches.loc[matches.event_id.isna()].copy()
    unresolved = []
    for row in missing.loc[missing.trade_date.gt(calendar[0])].itertuples(index=False):
        before = calendar[calendar.searchsorted(row.trade_date) - 1]
        exposures = {}
        for ident, book in books.items():
            held = dated(book['holdings']).loc[lambda tbl: tbl.trade_date.eq(before) & tbl.ts_code.eq(row.ts_code), 'shares']
            if not held.empty and held.sum() > 0:
                exposures[ident] = {'roles': [name for name, body in gold.items() if body['account_id'] == ident],
                                    'adjusted_units_previous_session': float(held.sum())}
        unresolved.append({'code': row.ts_code, 'first_new_factor_session': row.trade_date,
                           'prior_quoted_date': row.prior_quoted_date, 'first_new_factor': row.adj_factor,
                           'prior_factor': row.prior_factor, 'prior_raw_close_cny': row.prior_raw_close,
                           'new_raw_open_cny': row.raw_open_price, 'previous_account_session': before,
                           'previous_session_exposure': exposures,
                           'missing_original_authority': 'Dated event class, terms, eligibility and applicable holder treatment.'})
    return normalized, issues, {'factor_changes': len(jumps), 'unmatched_on_first_empty_start_session': int(
        missing.trade_date.eq(calendar[0]).sum()), 'unresolved_in_cohort': unresolved}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('inventory', type=Path)
    cli.add_argument('dividend_snapshot', type=Path)
    cli.add_argument('evidence', type=Path)
    args = cli.parse_args()
    root = args.inventory.resolve(strict=True)
    evidence = args.evidence.resolve()
    require(evidence.is_relative_to(root) and resolved_nas_unc(evidence) is not None and 'tests' in root.parts,
            'source mapping evidence must use the isolated engineering NAS')
    started = datetime.now(timezone.utc).isoformat()
    tick = monotonic()
    catalog = root / 'admitted' / 'research-period-fsta-20261006' / 'chunk-000.json'
    recipe, = [row for row in json.loads(catalog.read_bytes())['rows']
               if (row['item_id'], row['cohort']) == ('FSTA02-01', 'cash_start_2020')]
    plan, gold, readback = books(recipe)
    calendar = pd.DatetimeIndex(plan['delivery_contract']['sessions'])
    config = recipe['original_base_provider']['config']
    snapshot = Snapshot(Path(config['snapshot_root']) / 'fsta')
    require(snapshot.identity == config['source_identity'], 'FSTA source snapshot identity changed')
    codes, panel, absent = audited_scope(snapshot, readback, calendar)
    observed = panel[panel.has_vendor_quote_and_factor]
    close_equal = observed.original_close.eq(observed.raw_close_price * observed.adj_factor)
    open_equal = observed.original_open.eq(observed.raw_open_price * observed.adj_factor)
    require(bool(close_equal.all() and open_equal.all()), 'observed adjusted price no longer matches the original factor')
    dividend = Snapshot(args.dividend_snapshot.resolve(strict=True))
    events, issues, changes = ordinary_actions(dividend, calendar, codes, panel, readback, gold)
    mapping = account_mapping(panel, gold, readback)
    evidence.mkdir(parents=True, exist_ok=False)
    panel.sort_values(KEYS).to_parquet(evidence / 'raw-and-adjusted-market.parquet', index=False)
    events.sort_values(['ex_date', 'ts_code']).to_parquet(evidence / 'stock-dividend-events.parquet', index=False)
    absent.to_parquet(evidence / 'observations-outside-original-panel.parquet', index=False)
    write_json(evidence / 'unresolved-factor-changes.json', changes)
    summary = {'schema': 'fsta02_adjusted_unit_source_mapping_v1', 'scope_ref': ref(catalog),
               'comparison_id': recipe['comparison_id'], 'cohort': recipe['cohort'], 'start': recipe['start'],
               'end': recipe['end'], 'initial_cash': recipe['initial_cash'], 'official_sessions': len(calendar),
               'funded_replays': 0, 'source_snapshot': ref(snapshot.root / 'manifest.json'), 'source_identity': snapshot.identity,
               'source_tables': {name: source_ref(snapshot, name) for name in OLD_QUOTES},
               'original_calculation_sources': recipe['native_code_files'],
               'dividend_snapshot': ref(dividend.root / 'manifest.json'), 'dividend_source_identity': dividend.identity,
               'dividend_source_table': source_ref(dividend, 'dividend'), 'positive_target_instruments': codes,
               'target_refs': {ident: next(body['manifest_sha256'] for body in gold.values() if body['account_id'] == ident)
                               for ident in readback},
               'account_mapping': mapping, 'logical_roles': len(gold), 'unique_original_accounts': len(readback),
               'market': {'observed_raw_and_factor': len(observed), 'original_panel_rows': len(panel),
                          'missing_raw_on_original_nonblocked_quote': int((~panel.has_vendor_quote_and_factor
                              & ~panel.is_suspended & ~panel.is_delisted).sum()),
                          'missing_same_day_raw_on_original_panel': int((~panel.has_vendor_quote_and_factor).sum()),
                          'outside_panel_rows': len(absent), 'outside_panel_pre_listing_rows': int(absent.trade_date.lt(absent.list_date).sum()),
                          'open_close_exact_product_rows': int((close_equal & open_equal).sum()),
                          'observed_open_minus_limit_coverage_gaps': int((observed.raw_up_limit.isna() | observed.raw_down_limit.isna()).sum())},
               'standard_distributions': len(events), 'standard_share_distributions': int(events.share_ratio.gt(0).sum()),
               'ordinary_source_errors': issues, 'unresolved_factor_changes': len(changes['unresolved_in_cohort']),
               'conversion': 'raw_equivalent_quantity = original_adjusted_units * same_day_observed_adj_factor',
               'original_book_kind': 'fractional_adjusted_total_return_units',
               'corrected_replay_readiness': 'blocked_unresolved_event_treatment' if changes['unresolved_in_cohort'] or issues else 'event_coverage_probe_passed',
               'evidence_files': {file.name: ref(file) for file in evidence.iterdir()},
               'utc_io_started': started, 'utc_io_ended': datetime.now(timezone.utc).isoformat(),
               'wall_seconds': round(monotonic() - tick, 6)}
    write_json(evidence / 'summary.json', summary)
    print(json.dumps({'summary': ref(evidence / 'summary.json'), 'market': summary['market'],
                      'unresolved_factor_changes': summary['unresolved_factor_changes'],
                      'standard_distributions': summary['standard_distributions'], 'funded_replays': 0}, ensure_ascii=False))


if __name__ == '__main__':
    main()
