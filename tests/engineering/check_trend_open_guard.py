"""Read sealed Trend orders and compare the original day-bar guard with opening evidence."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_backtest_service.historical_replay import _load, _manifest, _frozen_frame, logical_account
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.protocol import canonical_bytes, digest, plan_filename, verify_attestation


MODERN = 'TREND62-CONFLICT-PRICE'
LEGACY = 'T45-BOND-INCLUSIVE'
GUARD = 'conservative_daily_bar_guard'
LIMIT = 'opening_price_at_limit'
SPLIT = 'cancel_pre_split_quantity'
KEYS = ['trade_date', 'ts_code']


def reference(path):
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def read_original(ref, workspace):
    return json.loads(verify_ref(ref, workspace).read_bytes())


def market_sources(row, workspace, providers):
    if providers:
        packet_ref = providers['candidate']['config']['packet_ref']
        packet = read_original(packet_ref, workspace)
        cohort = packet['cohorts'][row['cohort']]
        return cohort['references']['quotes'], packet['engine']['sha256'], packet_ref
    catalog_ref = row['original_base_provider']['config']['catalog_ref']
    catalog = read_original(catalog_ref, workspace)
    protocol = read_original(catalog['base_protocol_ref'], workspace)
    runtime = read_original(protocol['runtime_ref'], workspace)
    code_ref = catalog['account_code_ref']
    verify_ref(code_ref, workspace)
    return runtime['sources']['quotes'], code_ref['sha256'], catalog_ref


def decisions(fills, quotes):
    fills = fills.copy()
    fills['trade_date'] = pd.to_datetime(fills.trade_date)
    result = fills.merge(quotes, on=KEYS, how='left', validate='many_to_one', indicator=True)
    require(result['_merge'].eq('both').all() and result.open.eq(result.engine_open).all(),
            'original order opening price does not reconcile with the exact quote')
    result.drop(columns='_merge', inplace=True)
    require(result[['pre_close', 'high', 'low', 'volume_shares']].notna().all().all() and result.pre_close.gt(0).all(),
            'original bar predicates cannot be independently enumerated')
    result['flat_daily_bar'] = result.high.eq(result.low)
    result['nonpositive_daily_volume'] = result.volume_shares.le(0)
    result['daily_trigger'] = result.flat_daily_bar | result.nonpositive_daily_volume
    result['opening_halt_evidence'] = result.opening_halt | result.full_session_halt
    result['observed_open_and_preclose'] = (result.observed_open.gt(0) & result.observed_pre_close.gt(0)
                                           & result.observed_open.eq(result.engine_open)
                                           & result.observed_pre_close.eq(result.pre_close))
    result['has_reported_price_band'] = result.up_limit.gt(0) & result.down_limit.gt(0)
    require(result.has_reported_price_band.all(), 'missing reported price-band field on an original order')
    result['at_directional_band'] = ((result.side.eq('buy') & result.engine_open.ge(result.up_limit - 1e-9))
                                      | (result.side.eq('sell') & result.engine_open.le(result.down_limit + 1e-9)))
    result['opening_band_evidence'] = result.observed_open_and_preclose & result.at_directional_band
    result['old_open_deviation_ge_9p5pct'] = result.engine_open.div(result.pre_close).sub(1).abs().ge(.095)
    expected_guard = (result.daily_trigger | result.valuation_only | result.old_open_deviation_ge_9p5pct)
    expected_guard &= result.reason.ne(SPLIT)
    expected_limit = result.at_directional_band & ~expected_guard & result.reason.ne(SPLIT)
    require(expected_guard.eq(result.reason.eq(GUARD)).all() and expected_limit.eq(result.reason.eq(LIMIT)).all(),
            'original guard reason does not reconcile with the independently enumerated predicates')
    require(result.loc[expected_guard | expected_limit, 'fill_quantity'].eq(0).all(),
            'blocked original order has a nonzero fill')
    result['removed_daily_fields_would_clear_old_price_and_valuation_guard'] = (
        expected_guard & result.daily_trigger & ~result.valuation_only & ~result.old_open_deviation_ge_9p5pct)
    result['strict_open_evidence_cannot_account_for_daily_field_rejection'] = (
        expected_guard & result.daily_trigger & result.observed_open_and_preclose & result.has_reported_price_band
        & ~result.opening_halt_evidence & ~result.opening_band_evidence
    )
    return result


def summarize(frame):
    flags = ('flat_daily_bar', 'nonpositive_daily_volume', 'daily_trigger', 'valuation_only',
             'opening_halt_evidence', 'observed_open_and_preclose', 'at_directional_band', 'opening_band_evidence',
             'old_open_deviation_ge_9p5pct', 'removed_daily_fields_would_clear_old_price_and_valuation_guard',
             'strict_open_evidence_cannot_account_for_daily_field_rejection')
    counts = {key: int(frame[key].sum()) for key in flags}
    reasons = dict(Counter(frame.reason))
    partial = frame.loc[frame.reason.eq(GUARD) & frame.daily_trigger]
    return {'attempted_orders': len(frame), 'nonzero_book_fills': int(frame.fill_quantity.ne(0).sum()),
            'reasons': reasons, 'old_daily_field_guard_rejections': len(partial),
            'old_daily_field_rejected_order_units': int(partial.requested_quantity.abs().sum()),
            'flag_counts': counts}


def archive_service_fills(record_path, release_path, archive_root):
    record = json.loads(record_path.read_bytes())
    require(record['event'] == 'verified' and record['state'] == 'succeeded', 'unverified prior service receipt')
    with ZipFile(release_path) as release:
        release_manifest = json.loads(release.read('release-manifest.json'))
        plan_key = 'plans/' + plan_filename(record['trial_id'], record['definition_sha256'])
        raw = release.read(plan_key)
        item = release_manifest['files'][plan_key]
        pinned = item['sha256'] if isinstance(item, dict) else item
        require(sha256(raw).hexdigest() == pinned, 'release plan bytes differ from its manifest')
        plan = json.loads(raw)
    require(sha256(canonical_bytes(plan)).hexdigest() == record['plan_sha256'],
            'saved receipt plan differs from the operator release')
    object_root = archive_root / 'quant_research' / 'objects' / 'sha256'
    resolved = {}

    def resolve_many(hashes):
        for h in hashes:
            if h in resolved:
                continue
            require(digest(h), 'invalid signed object digest')
            path = object_root / h[:2] / h[2:4] / h
            require(file_hash(path) == h, 'service CAS bytes differ from signed digest', sha256=h)
            resolved[h] = path
        return {h: resolved[h] for h in hashes}

    manifest = verify_attestation(
        record['envelope'], {release_manifest['key_id']: release_manifest['public_key_hex']},
        environment=release_manifest['environment'], trial_id=plan['trial_id'], task_id=plan['task_id'],
        lane=plan['lane'], definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], resolve_many=resolve_many, build_sha256=release_manifest['build_sha256'],
        run_id=record['run_id'], plan_sha256=record['plan_sha256'])
    fills = {}
    for account in manifest['accounts']:
        fill, = [entry for entry in account['evidence'] if entry['path'].endswith('/fills.parquet')]
        fills[account['role'], account['cohort'], account['scenario']] = fill
    case = plan['execution']['comparison_id'], plan['execution']['cohort']
    return case, (fills, resolved, {'client_readback_record': reference(record_path), 'release': reference(release_path),
                                    'run_id': manifest['run_id'], 'plan_sha256': manifest['plan_sha256'],
                                    'signed_bundle_ref': manifest['artifact_ref'], 'rechecked_members': len(resolved)})


def audit(row, execution, cached_quotes, signed=None):
    with historical_catalog_scope(execution):
        workspace, plan, _, providers, _, gold, _, root, _ = _load(execution)
        quote_ref, engine_sha, route_ref = market_sources(row, workspace, providers)
        qsha = quote_ref['sha256']
        if qsha not in cached_quotes:
            path = verify_ref(quote_ref, workspace)
            columns = KEYS + ['open', 'pre_close', 'high', 'low', 'volume_shares', 'valuation_only', 'up_limit',
                              'down_limit', 'observed_open', 'observed_pre_close', 'opening_halt',
                              'full_session_halt', 'afternoon_halt']
            q = pd.read_parquet(path, columns=columns).rename(columns={'open': 'engine_open'})
            q['trade_date'] = pd.to_datetime(q.trade_date)
            require(not q.duplicated(KEYS).any(), 'duplicate exact-market source row')
            cached_quotes[qsha] = q
        records = []
        reviewed = {}
        for name, original in gold.items():
            original_id = original['account_id']
            expected = original['identity']['execution_session']['quotes']
            require(expected == qsha, 'original role observes a different quote source', role=name)
            if original_id in reviewed:
                reviewed[original_id]['roles'].append(name)
                continue
            folder, manifest = _manifest(root, original, workspace)
            original_fills = _frozen_frame(folder, manifest, 'fills', workspace)
            account = {'roles': [name], 'original_manifest_sha256': original['manifest_sha256'],
                       'original_tables': {key: manifest['tables'][key]['sha256'] for key in ('fills', 'decisions')}}
            if signed:
                role, scenario = logical_account(name, plan)
                service = signed[0][role, row['cohort'], scenario]
                pd.testing.assert_frame_equal(original_fills, pd.read_parquet(signed[1][service['sha256']]),
                                              check_exact=True)
                account['exact_service_fills'] = service
            checked = decisions(original_fills, cached_quotes[qsha])
            account.update(summarize(checked))
            reviewed[original_id] = account
            records.append(checked.assign(original_account_id=original_id, item=row['item_id'], cohort=row['cohort']))
        populated = [frame for frame in records if not frame.empty]
        details = pd.concat(populated, ignore_index=True) if populated else records[0]
    group = {'item': row['item_id'], 'cohort': row['cohort'], 'comparison_id': row['comparison_id'],
             'engine_sha256': engine_sha, 'source_route_ref': route_ref, 'quotes_ref': quote_ref,
             'plan_ref': execution['plan_ref'], 'result_ref': execution['result_ref'],
             'unique_accounts': len(reviewed), 'logical_accounts': len(gold), 'accounts': reviewed,
             'signed_readback': signed[2] if signed else None, **summarize(details)}
    return group, details


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('index', type=Path)
    cli.add_argument('evidence', type=Path)
    cli.add_argument('--service-receipt', type=Path, action='append', default=[])
    cli.add_argument('--service-release', type=Path)
    cli.add_argument('--service-archive-root', type=Path)
    args = cli.parse_args()
    service = (args.service_receipt, args.service_release, args.service_archive_root)
    require(not any(service) or all(service), 'service receipt, release and archive root must be supplied together')
    start = datetime.now(timezone.utc).isoformat()
    tick = monotonic()
    index = args.index.resolve(strict=True)
    root = index.parent
    evidence = args.evidence.resolve()
    require(evidence.is_relative_to(root) and resolved_nas_unc(evidence) and 'tests' in root.parts,
            'trend evidence must use the isolated engineering NAS')
    frozen = json.loads(index.read_bytes())
    sources, quotes, groups, rows = {}, {}, [], []
    signed, used = {}, set()
    for receipt in args.service_receipt:
        case, verified = archive_service_fills(receipt, args.service_release, args.service_archive_root)
        require(case not in signed, 'duplicate service receipt for audited case')
        signed[case] = verified
    for row in frozen['rows']:
        if row['item_id'] != LEGACY and (row['item_id'], row['cohort']) != (MODERN, 'cash_start_2020'):
            continue
        descriptor = row['descriptor']
        relative = descriptor['file']
        if relative not in sources:
            path = root / relative
            actual = reference(path)
            expected = frozen['descriptor_files'][relative]
            require(actual['sha256'] == expected['sha256'] and actual['bytes'] == expected['bytes'],
                    'case descriptor differs from frozen index')
            sources[relative] = json.loads(path.read_bytes())
        holder = sources[relative]
        position = descriptor['row_index']
        cell = holder if position is None else holder['rows'][position]
        require(cell['comparison_id'] == row['comparison_id'] and cell['cohort'] == row['cohort'],
                'source descriptor differs from indexed original case')
        case = cell['comparison_id'], cell['cohort']
        proof, inspected = audit(cell, cell['execution'], quotes, signed.get(case))
        if case in signed:
            used.add(case)
        groups.append(proof)
        rows.append(inspected)
    require(len(groups) == 9 and used == signed.keys(), 'audited case or supplied receipt missing from scope')
    details = pd.concat(rows, ignore_index=True)
    evidence.mkdir(parents=True, exist_ok=False)
    details.to_parquet(evidence / 'original-orders-and-marketable-evidence.parquet', index=False)
    summary = {'schema': 'trend_original_open_guard_evidence_v2', 'index_ref': reference(index), 'funded_replays': 0,
               'groups': groups, 'rows': reference(evidence / 'original-orders-and-marketable-evidence.parquet'),
               'utc_start': start,
               'utc_end': datetime.now(timezone.utc).isoformat(), 'wall_seconds': monotonic() - tick,
               'limits': ('Reported daily-source prices and halt flags retain their original timestamp limitations.',
                          'Removing an old predicate cannot establish a fill or its price, quantity, queue or NAV effect.')}
    write_json(evidence / 'summary.json', summary)
    print(json.dumps({'summary': reference(evidence / 'summary.json'), 'wall_seconds': summary['wall_seconds'],
                      'scopes': [{key: item[key] for key in ('item', 'cohort', 'unique_accounts', 'attempted_orders',
                                                            'old_daily_field_guard_rejections', 'reasons', 'flag_counts')}
                                 for item in groups]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
