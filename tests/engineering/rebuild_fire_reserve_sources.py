"""Recompute the historical FIRE reserve signals and their distinguishing controls."""

import argparse
import ast
import csv
from functools import partial
from inspect import signature
import os
from pathlib import Path
import shutil
import socket
from tempfile import TemporaryDirectory
from time import perf_counter
import traceback
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.lanes import stocks
from quant_research_signals import fire
from rebuild_fire68_source import (ARCHIVE, BASE_MANIFEST, CALENDAR, CATALOG, END, PROTOCOL,
                                   WORKSPACE, Archive, FeatureContext, _deny_network, base_stream,
                                   reference, source_helpers)


LANE = 'bank_fire_cashflow'
BASE = 'bank_fire_i9a3_exdiv_reentry_margin_veto'
ANNUAL_58 = '02fce19dd059d44b6e50af3d113feffe52b91ac83bc079e49818399929a84e7d'
ANNUAL_59 = 'f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'
LATE_STOCK_SNAPSHOT = '544e4a101104f74ab8f1fdb90a5ca6ae59f73578315b1ab0b99e82d13ae87a8d'
CAS_ROOT = Path('//FNOS/backtesting_archive/quant_research/objects/sha256')


def staged_ref(archive, ref, name):
    path = archive.stage(ref['sha256'], Path('bound-inputs') / ref['sha256'] / Path(name).name)
    return {'path': str(path), 'sha256': ref['sha256']}


def durable_readbacks(archive, value):
    if isinstance(value, list):
        return [durable_readbacks(archive, item) for item in value]
    if isinstance(value, dict):
        if 'path' in value and 'sha256' in value and Path(value['path']).is_relative_to(archive.scratch):
            return reference(archive.resolve(value['sha256']))
        return {key: durable_readbacks(archive, item) for key, item in value.items()}
    return value


def bound_record(archive, original_record, inventory, plan_id, logical):
    prefix = 'mirrors/' + plan_id + '/'
    archive_nodes = {name.removeprefix(prefix): ref for name, ref in inventory.items()
                     if name.startswith(prefix + 'tools/') and name.endswith('.py')}
    bindings = []
    for row in original_record['policy_bindings']:
        key = logical(row['original_ref']['path'])
        ref = staged_ref(archive, row['local_ref'], key)
        bindings.append({**row, 'local_ref': ref})
        if key.startswith('tools/') and key.endswith('.py'):
            require(key not in archive_nodes or archive_nodes[key]['sha256'] == ref['sha256'],
                    'A frozen FIRE code binding has more than one version', path=key)
            archive_nodes[key] = ref
    nodes = {key: {'logical_path': key, 'sha256': ref['sha256'], 'source_ref': staged_ref(archive, ref, key)}
             for key, ref in archive_nodes.items()}
    lane = [{'name': row['name'], 'local_ref': staged_ref(archive, row['local_ref'], row['name'])}
            for row in original_record['lane_sources'] if row['name'] in ('lanes/stocks.py', 'lanes/fire_complements.py')]
    return {**original_record, 'lane_sources': lane, 'policy_bindings': bindings}, {'nodes': nodes}


def extended_bindings(archive, protocol, inventory):
    constants = {ANNUAL_59: {'sha256': 'e33036dcd0db1986558e2c1c12de81a0abc47c5a355ebcdab9ed6b20cc758492',
                             'path': 'fire59-source-frame.parquet'}}
    resolve = {}
    for ref in protocol['cached_source_extension_refs']:
        doc = read_json(archive.resolve(ref['sha256']))
        for row in doc.get('results', []):
            resolve[row['original_ref']['sha256']] = row['ref']
        if 'tables' in doc:
            for key, sha in {'frame': '5e4374373841207d59819a16b24a7d4f3e685864cdcf3b8ec2785223344b3a00',
                             'actions': '4a421cee325310a07bb9146924ff960d5882ef4ccab1c4f64409dafcb5b75c7e'}.items():
                resolve[sha] = doc['tables'][key]['ref']
    for key, ref in inventory.items():
        if key.endswith('/fire58-source-frame.parquet'):
            constants[ANNUAL_58] = {**ref, 'path': key}
    return resolve, constants


def select_source(archive, item, record, inventory, protocol, calendar, dates, stock, market, shared, counts):
    plan_id = record['original_ref']['sha256']
    with source_helpers() as (original, stable_build, period, target_function):
        record, closure = bound_record(archive, record, inventory, plan_id, original.logical)
        stock_code = Path(next(row['local_ref']['path'] for row in record['lane_sources']
                               if row['name'] == 'lanes/stocks.py'))
        inputs = shared.setdefault((stock.identity, market.identity, file_hash(stock_code), tuple(dates)), {})
        context = FeatureContext(archive.scratch, stock, market)
        build, _ = stable_build(stock_code)

        def financial_frame(snapshot, calendar):
            if snapshot is not stock:
                counts['stock_frame_computations'] += 1
                return build(snapshot, calendar)
            key = ('stock_features', tuple(calendar))
            if key not in inputs:
                inputs[key] = build(snapshot, calendar)
                counts['stock_frame_computations'] += 1
            else:
                counts['stock_frame_reuses'] += 1
            return inputs[key].copy()

        def payment_profiles(frame, actions):
            # The frozen routines deduplicate event IDs before parsing either clock.
            events = pd.DataFrame(actions).drop_duplicates('event_id')[
                ['ts_code', 'record_date', 'pay_date', 'share_available_date', 'cash_per_share', 'share_ratio']].copy()
            for field in ('record_date', 'pay_date', 'share_available_date'):
                events[field] = pd.to_datetime(events[field], errors='coerce')
            cached = inputs.get('available_share_payments')
            if cached is None or not cached[0].equals(events):
                cached = events, fire.PaidCashHistory(events)
                inputs['available_share_payments'] = cached
                counts['payment_history_computations'] += 1
            else:
                counts['payment_history_reuses'] += 1
            return cached[1].profiles(frame, dates=dates)
        if item['item'].startswith('FIRE-R'):
            from prepare_fire_financial_targets_v3 import models

            rules = models(next(row['local_ref']['path'] for row in record['lane_sources']
                                if row['name'] == 'lanes/fire_complements.py'))
            study = [row for row in record['policy_bindings'] if row['pointer'] == '$/study_ref']
            for row in study:
                rules.update(models(row['local_ref']['path']))
            frame = financial_frame(stock, calendar)
            fields = list(rules[item['key']][1])
            ranks = frame.groupby('formation_date')[fields].rank(pct=True)
            frame[item['key']] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
            form = target_function(stock_code, dates)
            streams = {}
            for role, direction in item['target_directions'].items():
                targets, receipt = form(frame, LANE, item['key'], direction=direction, end=END)
                streams[role] = targets, {'receipt': receipt, 'mode': 'formation60'}
            return streams, {'source_nodes': closure['nodes'], 'transforms': [], 'readbacks': []}

        helper = SimpleNamespace(**vars(stocks))
        helper.build = financial_frame
        helper.targets = target_function(stock_code, dates)
        replacements, constants = extended_bindings(archive, protocol, inventory)

        class SourceObjects:
            def resolve(self, sha256):
                return archive.resolve(sha256)

        class SourceFunctions(period.CalendarExtendedFunctions):
            def extend_calendar(self, tree, path):
                tree = super().extend_calendar(tree, path)
                if item['item'] != 'FIRE44-01' or file_hash(path) != '45895063239850b45f9133cc39f1208ec0fc1ab2ae097316542a1379f40f4c98':
                    return tree
                expressions = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                               and ast.unparse(node) == 'a.market.prior_session(pd.Timestamp(a.start))']
                require(len(expressions) == 1, 'FIRE44 original daily window no longer matches the frozen rule')
                node, = expressions
                node.func = ast.parse('a.market.calendar.__getitem__', mode='eval').body
                node.args = [ast.parse('a.market.calendar.get_loc(pd.Timestamp(a.start)) - 2', mode='eval').body]
                evidence = self.root / 'period-calendar-corrections' / 'FIRE44-01-two-session-entry.json'
                write_json(evidence, {'original_source_ref': reference(path),
                                      'change': 'Include the actual second preceding session required by the original delay-2 role. All per-date bank calculations stay fixed.',
                                      'first_extra_formation': '2019-12-30'})
                return ast.fix_missing_locations(tree)

            def bundle_node(self, key):
                path = Path(key)
                require(path.parts[:2] == ('tools', 'research') and len(path.parts) == 4,
                        'FIRE original dependency escapes its archived recipe', path=key)
                bundle = WORKSPACE / path.parent / 'artifact_bundle.json'
                metadata = read_json(bundle)['files'][path.name]
                ref = staged_ref(archive, metadata, path.name)
                require(Path(ref['path']).stat().st_size == metadata['byte_size'],
                        'Archived FIRE recipe dependency has different bytes', path=key)
                node = {'logical_path': key, 'sha256': ref['sha256'], 'source_ref': ref,
                        'bundle_ref': reference(bundle)}
                self.nodes[key] = node
                return node

            def resolve(self, path):
                source = super().resolve(path)
                sha = file_hash(source)
                ref = replacements.get(sha)
                if ref is None:
                    return source
                restored = staged_ref(archive, ref, ref['path'])
                self.reads.append({'original_sha256': sha, 'source_ref': restored})
                return Path(restored['path'])

            def materialize(self, key, ref):
                dest = self.root / key
                require(dest.resolve().is_relative_to(self.root.resolve()), 'FIRE source mirror escaped')
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.is_file():
                    shutil.copyfile(ref['path'], dest)
                require(file_hash(dest) == ref['sha256'], 'FIRE source mirror differs')
                return {'path': str(dest), 'sha256': ref['sha256']}

            def load(self, path):
                key = original.logical(path)
                node = self.nodes.get(key) or self.bundle_node(key)
                module = super().load(path)
                if node['sha256'] in {'2c9dfb292d0fb4c281725098ac9eaa8132de59dad0e068c241aa15e28b9eda69',
                                     'b7859d2cab8a2fc521369fc23930e9426f8a66a26dd2c05d8d31748a3e9768d3'}:
                    module._payment_features = payment_profiles
                if node['sha256'] in {'a41c293fa4743ac4ba1e017f824769e77e34c494433fef09a85cd365e2447853',
                                     '3ae26e20f3a2142b0b9e6a63dd4f8cc6b873c430164137f961210f4beeb1e269'}:
                    module._correct_paid = partial(fire.ex_date_paid_features, dates=dates)
                for loaded in self.modules.values():
                    for name, value in tuple(vars(loaded).items()):
                        if not isinstance(value, Path):
                            continue
                        for suffix in ('_SHA', '_SHA256', '_HASH'):
                            sha = getattr(loaded, name + suffix, None)
                            if sha not in constants:
                                continue
                            ref = constants[sha]
                            bound = staged_ref(archive, ref, ref['path'])
                            rebound = Path(bound['path'])
                            self.bound[original.logical(rebound)] = bound
                            setattr(loaded, name, rebound)
                            setattr(loaded, name + suffix, bound['sha256'])
                            self.reads.append({'original_sha256': sha, 'source_ref': bound})
                return module

        # The loader only exposes formation functions. Original source bytes are
        # restored by digest and it cannot launch a replay or network request.
        with (patch.object(original, 'stocks', helper), patch.object(original, 'ROOT', archive.scratch),
              patch.object(original, 'CentralStore', SourceObjects), patch.object(period, 'OUT', archive.scratch)):
            runtime_code = archive.scratch / 'src/quant_research/lanes/stocks.py'
            runtime_code.parent.mkdir(parents=True, exist_ok=True)
            if not runtime_code.exists():
                os.link(stock_code, runtime_code)
            require(file_hash(runtime_code) == file_hash(stock_code), 'FIRE source helper stock profile differs')
            loader = SourceFunctions(plan_id, record, closure, context, archive.scratch / 'recipe', {})
            study = next(row['original_ref']['path'] for row in record['policy_bindings'] if row['pointer'] == '$/study_ref')
            factory = loader.load(study).adapter
            adapter = factory(item['item']) if 'item' in signature(factory).parameters else factory()
            require(adapter.replay is original.forbidden and adapter.target_directions == item['target_directions'],
                    'FIRE reserve policy roles differ')
            streams = {role: adapter.targets(item['key'], direction)
                       for role, direction in item['target_directions'].items()}
            transforms = [read_json(path) for path in loader.root.glob('period-calendar-corrections/*.json')]
    return streams, {'source_nodes': loader.nodes, 'transforms': transforms, 'readbacks': loader.reads}


def save_streams(archive, output, item, streams, base, dates):
    roles = {}
    for role, (targets, details) in {**streams, 'base': base}.items():
        receipt = details['receipt']
        decisions = pd.DatetimeIndex(receipt.formation_date)
        require(len(decisions) and decisions.is_unique and decisions.is_monotonic_increasing
                and pd.DatetimeIndex(targets.formation_date.unique()).equals(decisions),
                'FIRE reserve formation clock differs', role=role)
        if role != 'base':
            original = item['directions'][str(item['target_directions'][role])]
            require(not original['source_gaps'] and (details['mode'] != 'formation60' or decisions.equals(dates)),
                    'FIRE reserve source gap or cadence differs', role=role)
            for field, values in (('targets_ref', targets), ('receipt_ref', receipt)):
                before = pd.read_parquet(archive.resolve(original[field]['sha256']))
                if item['item'] == 'FIRE44-01' and role != 'parent':
                    extra = values.loc[~values.formation_date.isin(before.formation_date.unique())]
                    require(set(extra.formation_date) == {pd.Timestamp('2019-12-30')},
                            'FIRE44 two-session entry does not regenerate the admitted extra date', role=role)
                    values = values.loc[values.formation_date.ne(pd.Timestamp('2019-12-30'))].reset_index(drop=True)
                pd.testing.assert_frame_equal(values, before, check_exact=True)
        if item['item'] == 'FIRE44-01' and role not in ('parent', 'base'):
            # The admitted C207 receipt uses the one-date Series sum for the
            # two-session prefix, while the main stream uses a groupby sum.
            day = pd.Timestamp('2019-12-30')
            receipt.loc[receipt.formation_date.eq(day), 'formation_gross'] = float(
                targets.loc[targets.formation_date.eq(day), 'target_weight'].sum())
        refs = {}
        for name, frame in (('targets', targets), ('receipt', receipt)):
            path = output / (role + '-' + name + '.parquet')
            frame.to_parquet(path, index=False)
            pd.testing.assert_frame_equal(frame, pd.read_parquet(path), check_exact=True)
            refs[name + '_ref'] = reference(path)
        roles[role] = {**refs, 'rows': len(targets), 'mode': details['mode'],
                       'implementation': details.get('implementation')}
    return roles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--item', required=True, nargs='+')
    parser.add_argument('--equivalent-original', type=Path,
                        help='Select the original definition when its four signed-scope predecessor books match exactly')
    args = parser.parse_args()
    require(Path(stocks.__file__).resolve().is_relative_to(WORKSPACE / 'src'), 'FIRE source imports another checkout')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source_start = perf_counter()
    with (TemporaryDirectory(prefix='fire-reserve-source-') as scratch,
          patch.object(socket.socket, 'connect', _deny_network), patch.object(socket.socket, 'connect_ex', _deny_network),
          patch.object(socket, 'create_connection', _deny_network)):
        archive = Archive(CAS_ROOT.resolve(strict=True), Path(scratch).resolve())
        protocol = read_json(archive.resolve(PROTOCOL))
        inventory = read_json(archive.resolve(ARCHIVE))['files']
        catalog = read_json(archive.resolve(CATALOG))['items']
        original = read_json(archive.resolve(protocol['original_catalog_ref']['sha256']))
        calendar = pd.DatetimeIndex([row['date'] for row in read_json(archive.resolve(CALENDAR))['rows']
                                     if row['is_open'] and row['date'] <= END])
        archive.stage(CALENDAR, Path('source-calendar/calendar.json'))
        dates = pd.DatetimeIndex(protocol['expected_dates'])
        require(len(dates) == 28 and dates.equals(calendar[(calendar >= '2020-01-01') & (calendar < END)
                & ((pd.RangeIndex(len(calendar)) - calendar.get_loc('2022-01-04')) % 60 == 0)]),
                'FIRE reserve 60-session phase differs')
        stock = archive.snapshot(protocol['stock_snapshot_ref']['sha256'], 'stocks')
        late_stock = None
        market = archive.snapshot(protocol['market_snapshot_ref']['sha256'], 'fire')
        manifest = reference(BASE_MANIFEST)
        base = base_stream(archive, manifest)
        account_calendar = pd.DatetimeIndex(read_json(market.root / 'market.json')['calendar'])
        require(account_calendar[account_calendar.year >= 2020].equals(calendar),
                'FIRE account calendar differs from the frozen formation sessions')
        write_json(output / 'calendar.json', account_calendar.strftime('%Y-%m-%d').tolist())
        with (WORKSPACE / 'docs/research-framework/historical-strategy-inventory.csv').open(encoding='utf-8-sig', newline='') as file:
            accepted = {row[1]: row[3] for row in csv.reader(file) if row[0] == 'FIRE' and row[7] == '候补待证'}
        alternate = {}
        if args.equivalent_original:
            require(args.item == ['FIRE69-03'], 'FIRE equivalent original scope differs')
            matching = [row for row in read_json(args.equivalent_original)['comparisons'] if row['item'] == 'FIRE69-03']
            require(len(matching) == 4 and {row['cohort'] for row in matching} == {
                'cash_start_2024', 'cash_start_2025', 'cash_start_2026', 'continuous'}
                and all(row['source_equivalent'] is True and row['role_count'] == 26 and not row['differing_tables']
                        and row['original_definition'] == accepted['FIRE69-03'] for row in matching),
                'FIRE equivalent original account proof differs')
            variant, = {row['variant_definition'] for row in matching}
            match, = [record for record in catalog.values() if record['candidate_id'] == variant]
            alternate['FIRE69-03'] = match
            accepted['FIRE69-03'] = variant
        shared = {}
        shared_input_seconds = perf_counter() - source_start
        for name in args.item:
            start = perf_counter()
            captured = {**alternate.get(name, catalog[name]), 'item': name}
            require(captured['candidate_id'] == accepted[name], 'Definition differs from the frozen reserve inventory')
            use_late_stock = captured['experiment']['round_number'] in range(69, 79)
            if use_late_stock and late_stock is None:
                late_stock = archive.snapshot(LATE_STOCK_SNAPSHOT, 'late-stocks')
            directory = output / name
            directory.mkdir()
            freeze = {'item': name, 'definition_sha256': accepted[name], 'initial_cash': 1e6,
                      'experiment': captured['experiment'], 'account_jobs': captured['account_jobs'],
                      'roles_directions': captured['target_directions'], 'original_plan_sha256': captured['original_plan_ref']['sha256'],
                      'calendar_ref': reference(output / 'calendar.json'), 'catalog_sha256': CATALOG,
                      'stock_snapshot_sha256': LATE_STOCK_SNAPSHOT if use_late_stock else protocol['stock_snapshot_ref']['sha256'],
                      'source_protocol_sha256': PROTOCOL, 'base_source_ref': manifest, 'base': BASE,
                      'source_driver_ref': reference(Path(__file__)), 'paid_event_kernel_ref': reference(Path(fire.__file__)),
                      'last_session': END,
                      'stopping_rule': 'Retain earlier cells unless inputs and complete tables reconcile. Judge ordinary, double fee, delay, and actual withdrawal accounts against the original controls and I9A3. Do not change rules using outcomes.'}
            if args.equivalent_original:
                freeze['equivalent_original_ref'] = reference(args.equivalent_original)
            write_json(directory / 'freeze.json', freeze)
            counts = dict(stock_frame_computations=0, stock_frame_reuses=0,
                          payment_history_computations=0, payment_history_reuses=0)
            try:
                streams, restored = select_source(archive, captured, original[freeze['original_plan_sha256']], inventory,
                                                  protocol, calendar, dates, late_stock if use_late_stock else stock, market,
                                                  shared, counts)
                roles = save_streams(archive, directory, captured, streams, base, dates)
                restored = durable_readbacks(archive, restored)
            except Exception as exc:
                failure = {'item': name, 'error': repr(exc), 'traceback': traceback.format_exc()}
                write_json(directory / 'source-failed.json', failure)
                print({k: v for k, v in failure.items() if k != 'traceback'}, flush=True)
                continue
            proof = {**freeze, 'schema': 'fire_reserve_source_reconstruction_v1', 'coherent_target_full_exact': True,
                     'source_evidence': restored, 'roles': roles, 'funded_accounts': 0,
                     'freeze_ref': reference(directory / 'freeze.json'), 'shared_input_wall_seconds': shared_input_seconds,
                     'input_counts': counts,
                     'item_wall_seconds': perf_counter() - start,
                     'limitations': ['historically_exposed_window', 'vendor_first_publication_unverified']}
            write_json(directory / 'source-proof.json', proof)
            print(reference(directory / 'source-proof.json'), flush=True)


if __name__ == '__main__':
    main()
