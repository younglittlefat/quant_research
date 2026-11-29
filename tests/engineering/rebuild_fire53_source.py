"""Rebuild the FIRE53-04 formation streams from admitted source tables without funding accounts."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import socket
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import environment_identity, require
from quant_research.lanes import stocks
from quant_research_signals import fire
from rebuild_fire68_source import (ARCHIVE, BASE_MANIFEST, CALENDAR, CATALOG, END, PROTOCOL,
                                   WORKSPACE, Archive, FeatureContext, _deny_network, base_stream,
                                   frozen_code, reference, source_helpers)


ITEM = 'FIRE53-04'
DEFINITION = '714e27b03995570ccc5ea86de496f695621cb776595239e766ab6aaf4577b9aa'
STUDY_PLAN = '5dab2a46c0a567ad1cfe06be239730967da1a1155d1804371b52d6b7106a2802'
ROLES = {'candidate': 1, 'control': 0, 'parent': 2, 'reverse': -1}
KEY = 'payment_month_complement'


def regenerate(archive, source):
    protocol = read_json(archive.resolve(source['protocol_sha256']))
    calendar_path = archive.stage(CALENDAR, Path('source-calendar/calendar.json'))
    calendar = pd.DatetimeIndex([row['date'] for row in read_json(calendar_path)['rows']
                                 if row['is_open'] and row['date'] <= END])
    dates = pd.DatetimeIndex(protocol['expected_dates'])
    require(len(dates) == 28 and dates.equals(calendar[(calendar >= '2020-01-01') & (calendar < END)
                & ((pd.RangeIndex(len(calendar)) - calendar.get_loc('2022-01-04')) % 60 == 0)]),
            'FIRE53 original 60-session phase differs')
    record, closure = frozen_code(archive, protocol, study_plan=STUDY_PLAN, expected_modules=1)
    stock = archive.snapshot(protocol['stock_snapshot_ref']['sha256'], 'stocks')
    market = archive.snapshot(protocol['market_snapshot_ref']['sha256'], 'fire', market_only=True)
    context = FeatureContext(archive.scratch, stock, market)
    with source_helpers() as (original, stable_build, period, target_function):
        stock_code = Path(record['lane_sources'][0]['local_ref']['path'])
        helper = SimpleNamespace(**vars(stocks))
        helper.build, _ = stable_build(stock_code)
        helper.targets = target_function(stock_code, dates)

        class SourceOnlyFunctions(period.CalendarExtendedFunctions):
            def materialize(self, key, ref):
                path = self.root / key
                require(path.resolve().is_relative_to(self.root.resolve()), 'FIRE53 mirror path escaped')
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    shutil.copyfile(ref['path'], path)
                require(file_hash(path) == ref['sha256'], 'FIRE53 frozen mirror differs')
                return {'path': str(path), 'sha256': ref['sha256']}

        with (patch.object(original, 'stocks', helper), patch.object(original, 'ROOT', archive.scratch),
              patch.object(period, 'OUT', archive.scratch)):
            loader = SourceOnlyFunctions(STUDY_PLAN, record, closure, context, archive.scratch / 'recipe', {})
            study = next(row['original_ref']['path'] for row in record['policy_bindings'] if row['pointer'] == '$/study_ref')
            module = loader.load(study)
            # This recipe uses the original share-availability clock. The indexed
            # calculation preserves its exact arithmetic and strict time bounds.
            def payment_features(frame, events):
                actions = pd.DataFrame(events).drop_duplicates('event_id').copy()
                for field in ('record_date', 'pay_date', 'share_available_date'):
                    actions[field] = pd.to_datetime(actions[field], errors='coerce')
                return fire.paid_yield_at_dates(frame, actions, dates=dates).to_frame('paid_yield_1y')

            module._payment_features = payment_features
            adapter = module.adapter()
            require(adapter.replay is original.forbidden and adapter.target_directions == ROLES,
                    'FIRE53 source exposes a funded execution path or different roles')
            streams = {role: adapter.targets(KEY, direction) for role, direction in ROLES.items()}
            example = payment_example(adapter, streams['candidate'][0], dates[0])
    return streams, adapter.market.calendar, example


def payment_example(adapter, targets, day):
    selected = targets.loc[targets.formation_date.eq(day) & targets.industry.ne('bond')]
    frame = adapter.source_frame
    rows = frame.loc[frame.formation_date.eq(day) & frame.ts_code.isin(selected.ts_code) & frame.last_paid_month.notna()]
    row = rows.sort_values('ts_code').iloc[0]
    events = pd.DataFrame(adapter.market.actions).drop_duplicates('event_id')
    paid = events.loc[events.ts_code.eq(row.ts_code) & events.cash_per_share.gt(0)].copy()
    paid.pay_date = pd.to_datetime(paid.pay_date)
    last = paid.loc[paid.pay_date.ge(day - pd.Timedelta(days=365)) & paid.pay_date.lt(day)].sort_values('pay_date').iloc[-1]
    require(last.pay_date.month == row.last_paid_month and row.available_at <= day and row.total_assets > 0,
            'FIRE53 payment or announcement was unavailable at formation')
    return {'formation_date': str(day.date()), 'ts_code': row.ts_code, 'last_paid_date': str(last.pay_date.date()),
            'payment_event_id': str(last.event_id), 'paid_cash_per_record_share': float(last.cash_per_share),
            'latest_month': int(row.last_paid_month), 'fiscal_end': str(row.end_date.date()),
            'financial_available': str(row.available_at.date()), 'cash_gap': float(row.cash_gap_month_pool),
            'operating_cash': float(row.n_cashflow_act), 'adjusted_profit': float(row.profit_dedt),
            'total_assets': float(row.total_assets), 'weight': float(selected.loc[selected.ts_code.eq(row.ts_code), 'target_weight'].iloc[0])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--objects', type=Path, default=Path('//FNOS/backtesting_archive/quant_research/objects/sha256'))
    args = parser.parse_args()
    output = args.output.resolve()
    require(output.parent.is_dir() and not output.exists(), 'FIRE53 source output must be a new evidence directory')
    require(Path(stocks.__file__).resolve().is_relative_to(WORKSPACE / 'src'), 'FIRE53 source imports another checkout')
    output.mkdir()
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = perf_counter(), process_time()
    with (TemporaryDirectory(prefix='fire53-source-') as scratch, patch.object(socket.socket, 'connect', _deny_network),
          patch.object(socket.socket, 'connect_ex', _deny_network), patch.object(socket, 'create_connection', _deny_network)):
        archive = Archive(args.objects.resolve(strict=True), Path(scratch).resolve())
        inputs = {'archive_sha256': ARCHIVE, 'protocol_sha256': PROTOCOL, 'catalog_sha256': CATALOG,
                  'calendar_sha256': CALENDAR, 'study_plan_sha256': STUDY_PLAN, 'base_source_ref': reference(BASE_MANIFEST),
                  'source_driver_ref': reference(Path(__file__)), 'paid_kernel_ref': reference(Path(fire.__file__))}
        phases = {'started_at': started, 'initial_cash': 1e6, 'fixed_phase_anchor': '2022-01-04',
                  'annual_cash_starts': list(range(2020, 2027)), 'continuous_start': '2020-01-02', 'end': END,
                  'source': inputs, 'roles': ROLES, 'base': 'bank_fire_i9a3_exdiv_reentry_margin_veto',
                  'fee_and_withdrawal': 'original FIRE engineering cohort contracts, monthly actual-funded withdrawals',
                  'question': 'Does the fixed 0.25 previously uncovered month bonus improve actual dividend cash and reduce withdrawal pressure relative to the same-pool cash-gap control?',
                  'stopping_rule': 'Require frozen coherent source and funded originals exact by role before replacement. Observe unpaid withdrawals, forced sales, actual net dividends and matched wealth without tuning the bonus or withdrawal series.'}
        write_json(output / 'freeze.json', phases)
        streams, calendar, example = regenerate(archive, inputs)
        formed = perf_counter() - wall
        item = read_json(archive.resolve(CATALOG))['items'][ITEM]
        require(item['candidate_id'] == DEFINITION and item['key'] == KEY and item['target_directions'] == ROLES,
                'FIRE53 coherent trajectory definition differs')
        for role, direction in ROLES.items():
            targets, details = streams[role]
            row = item['directions'][str(direction)]
            require(not row['source_gaps'] and details['mode'] == 'formation60', 'FIRE53 coherent source has a gap', role=role)
            for key, fresh in (('targets_ref', targets), ('receipt_ref', details['receipt'])):
                pd.testing.assert_frame_equal(fresh, pd.read_parquet(archive.resolve(row[key]['sha256'])), check_exact=True)
            print(f'{role}: {len(targets)} target rows exactly regenerated', flush=True)
        streams['base'] = base_stream(archive, inputs['base_source_ref'])
        proof = {'schema': 'fire53_source_reconstruction_v1', 'item': ITEM, 'definition_sha256': DEFINITION,
                 'freeze_ref': reference(output / 'freeze.json'), 'environment': environment_identity(),
                 'coherent_target_full_exact': True, 'funded_accounts': 0, 'source': inputs, 'payment_example': example,
                 'limitations': ['historically_exposed_window', 'vendor_first_publication_unverified'],
                 'formation_seconds': formed, 'roles': {}}
        calendar_path = output / 'calendar.json'
        write_json(calendar_path, [str(day.date()) for day in calendar])
        proof['calendar_ref'] = reference(calendar_path)
        for role, (targets, details) in streams.items():
            refs = {}
            for name, frame in (('targets', targets), ('receipt', details['receipt'])):
                path = output / f'{role}-{name}.parquet'
                frame.to_parquet(path, index=False)
                pd.testing.assert_frame_equal(frame, pd.read_parquet(path), check_exact=True)
                refs[name + '_ref'] = reference(path)
            proof['roles'][role] = {**refs, 'mode': details['mode'], 'rows': len(targets)}
        proof.update(wall_seconds=perf_counter() - wall, cpu_seconds=process_time() - cpu)
        path = output / 'source-proof.json'
        write_json(path, proof)
        require(read_json(path) == proof, 'FIRE53 source proof differs on readback')
        print(reference(path), flush=True)


if __name__ == '__main__':
    main()
