"""Prepare the original 54C windows and the standard, independently funded 2025 extension."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_trend_recent import (
    BUNDLE, CONTRACT, DEFINITION, ITEM, ROLES, RUNTIME, SCENARIOS, SELECTED,
)
from quant_research_backtest_service.protocol import PLAN_SCHEMA, PlanRegistry, canonical_bytes, plan_filename


def put(path, value):
    data = canonical_bytes(value)
    if not path.exists():
        with path.open('xb') as fd:
            fd.write(data)
    require(path.read_bytes() == data, 'frozen historical admission already differs', path=str(path))
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': len(data)}


def prepare(index, output, installation):
    store = CentralStore()
    annual = index['base_evidence']['source88_cash_start_2025_original42_route']
    protocol_sha = annual['period_protocol']['expected_sha256']
    def document(key):
        return read_json(store.resolve(key))
    contract, recent, bundle = document(CONTRACT), document(RUNTIME), document(BUNDLE)['files']
    period = document(protocol_sha)
    full = document(period['runtime_ref']['sha256'])
    runtime_receipt = document(period['runtime_archive_ref']['sha256'])
    annual_bundle = document(runtime_receipt['archive']['sha256'])['files']
    hashes = {CONTRACT, RUNTIME, BUNDLE, protocol_sha, period['runtime_ref']['sha256'],
              period['scans_ref']['sha256'], period['scan_identity_ref']['sha256'], recent['scan_code_sha256'],
              bundle['runtime/new-scans-identity.json']['sha256'], bundle['runtime/new-scans.parquet']['sha256'],
              contract['recent_policies_ref']['sha256'], contract['reused_screening_ref']['sha256']}
    for runtime in (recent, full):
        hashes.update(runtime[k+'_sha256'] for k in ('pool', 'engine', 'configuration'))
        hashes.update(runtime['support_identity'].values())
        hashes.update(runtime['new_market_identity'].values())
        hashes.update(v['sha256'] for v in runtime['sources'].values())
    require(runtime_receipt['status'] == 'passed' and all(
        annual_bundle[prefix+name]['sha256'] == h for prefix, group in (
            ('support/', full['support_identity']), ('new-market/etf/', full['new_market_identity']))
        for name,h in group.items()), 'Source88 market version differs')
    hashes.update(v['sha256'] for v in contract['implementation_refs'])
    policies = [p for p in document(contract['recent_policies_ref']['sha256'])['records']
                if p['role'] == 'candidate' and p['definition_id'] in SELECTED]
    require(len(policies) == len(SELECTED), 'selected policy missing')
    hashes.update(p['targets_ref']['sha256'] for p in policies)
    books = annual['annual_saved_actual_base_books']
    originals = [t['verified'] for tables in books.values() for t in tables.values()]
    require(len(originals) == 24, 'expect three eight-table annual Base accounts')
    store.archive_evidence(originals, Path.cwd())
    hashes.update(v['sha256'] for v in originals)
    objects = store.resolve_many(hashes)
    require(set(objects) == hashes, 'frozen native sources incomplete')
    source = put(output/'source-v2.json', {
        'schema': 'recent54_approved_source_v2',
        'objects': {h: {'path': str(path), 'sha256': h, 'bytes': path.stat().st_size} for h,path in objects.items()},
        'annual_base': {'protocol': protocol_sha, 'tables': {
            scenario: {name: table['expected_sha256'] for name,table in tables.items()} for scenario,tables in books.items()}}})
    dates = period['cohorts']['cash_start_2025']
    require(dates == [day for day in recent['dates'] if day.startswith('2025')] and len(dates) == 243,
            'annual cash-start calendar differs')
    annual_window = dict(window_id='cash_start_2025', formation_start=dates[0], start_date=dates[1],
                         end_date=dates[-1], expected_return_sessions=len(dates)-1)
    for window in [annual_window, *contract['cohorts']]:
        cohort = window['window_id']
        execution = dict(item=ITEM, source_ref=source, window=window, cohort=cohort)
        put(output/(cohort+'-v2.json'), execution)
        if installation is not None:
            settings = read_json(installation/'installation.json')
            require(settings['environment'] == 'engineering' and settings['store_prefix'] == 'qr_bt_eng_reserves_',
                    'expected reserves engineering queue')
            trial = 'reserve:recent54:'+cohort
            plan = dict(schema=PLAN_SCHEMA, trial_id=trial, task_id='research-reserve-trend-20261129',
                        lane='trend_following', definition_sha256=DEFINITION, plan_revision=canonical_hash(execution),
                        build_sha256=settings['build_sha256'], principals=['research'], runner='trend_recent_reconstruction',
                        disclosure='owner', execution=execution, accounts=[
                            dict(role=role, scenario=scenario, cohort=cohort) for role in ROLES for scenario in SCENARIOS])
            PlanRegistry([plan])
            put(installation/'plans'/plan_filename(trial, DEFINITION), plan)
    print('Frozen native sources', len(objects), 'windows', 1+len(contract['cohorts']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_index', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--release', type=Path)
    args = parser.parse_args()
    prepare(read_json(args.source_index), args.output.resolve(strict=True), args.release)
