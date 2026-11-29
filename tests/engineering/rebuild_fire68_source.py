"""Rebuild only the admitted FIRE68-04 signals and deployed I9A3 from frozen source."""

import argparse
import ast
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
import shutil
import socket
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.contracts import environment_identity, require
from quant_research.lanes import stocks
from quant_research.lanes.adapters import Context
from quant_research.runner import frame_identity
from quant_research_backtest_service.historical_replay import _Accounts, _frozen_frame, logical_account
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.historical_trend_legacy import _deny_network
from quant_research_backtest_service.protocol import PlanRegistry
from quant_research_signal_runtime import fire_deployed
from quant_research_signals import fire, fire_deployed as base_signal


ITEM = 'FIRE68-04'
DEFINITION = '18ae3e46450d0a419dfc1f4231002dbcf0e12ee295b9c7c6c088e210eb188037'
STUDY_PLAN = 'ac4e5be0f4233e4958b7c478992e138ed3df17eca455c76a28109a97af1e0d23'
ARCHIVE = 'b346b71d26d8028e6f978919379772fb1d6a37a84cfbaa2ca7e3cd419980f7fd'
PROTOCOL = '428a5184ddb7652524efbf44270cd3e85af6703b2f02d6fa5fb25ecae3ac89a9'
CATALOG = 'f8144e5b3aed3e7d12b5dcbbf91b7aff715918802afa89b97ec13c3974578648'
CALENDAR = 'fb95a7f421d0c523d36da944c19efbec10e4e6c70fbcc3974286c5862a05ee00'
ORIGINAL_FEATURES = 'f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'
EXTENDED_FEATURES = 'e33036dcd0db1986558e2c1c12de81a0abc47c5a355ebcdab9ed6b20cc758492'
ORIGINAL_CASHFLOW_PAGES = '95b0b76879cd36ac0bc7439ace1b218301472175daac9197718c9d0e8cad1d6c'
BASE_SOURCE = '1d6145dafc1810eb225bf837cad609644697f0764f4858ccc5b44402d07b4691'
BASE_TARGETS = '6d2e8815b51db91f9a132a81beb99feac21def8a3c6d56df1052a4f39c09711f'
BASE_CODE = ('535efe351d99ba22f10c53627b9bd5119b12affd46c418336326169bbb97e552',
             '68108ef9db7e6290774fab0c7a43fa4f10f703555046d0a81f883b2913176025')
BASE_ID = 'bank_fire_i9a3_exdiv_reentry_margin_veto'
END = '2026-09-30'
PLANS = {
    'continuous': '78b9610ea72983e6dc092d10d5070e7be3dc13f3b5b8ae948c49593702d78a29',
    'cash_start_2020': '40199b8cf1975b84523eb6361bb3f192f608647a97811e9fd2369ca7eab8fbbd',
    'cash_start_2021': '9902590f00148f873c9da73e3157f8f44b0255d34faed442ec3a162e85852371',
    'cash_start_2022': 'e8df2e48f78ab2064779b0016d8e2aca479ef7771cb0169b5dd85e71491b04f4',
    'cash_start_2023': '9a52ae096678ada68d4e499dd519839e5ad45a2de95b91a071e869324289d6ab',
    'cash_start_2024': '88f95ccbf42a2ddbdf7698289017c1000cc260ad6c0e411ebd44d4e9b552d41a',
    'cash_start_2025': '1cfe6a96d0408866fca34b999fe3c7c1f9a42e7820ea19b2fd1accfdf2c91955',
    'cash_start_2026': '837a872e052674979a47ff656883de3968d1c08080ec540684e098762dc40cf1',
}
WORKSPACE = Path(__file__).resolve().parents[2]
HELPERS = WORKSPACE / 'tools/research/all-lane-period-coverage-20261006'
HELPER_FILES = ('probe_fire_modular_targets_v5.py', 'probe_fire_original_targets.py', 'extend_fire43_targets.py',
                'fire_extended_calendar_loader.py', 'audit_financial_asof_order.py',
                'prepare_fire_financial_targets_v2.py')
BASE_MANIFEST = Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-native-base-20261113/fire/native-sources/manifest.json')


def reference(path):
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


class Archive:
    def __init__(self, objects, scratch):
        self.objects = objects
        self.scratch = scratch
        self.verified = {}

    def resolve(self, digest):
        if digest not in self.verified:
            path = self.objects / digest[:2] / digest[2:4] / digest
            require(path.is_file() and file_hash(path) == digest, 'FIRE archived source blob differs', sha256=digest)
            self.verified[digest] = path
        return self.verified[digest]

    def stage(self, digest, relative):
        path = self.scratch / relative
        require(path.resolve().is_relative_to(self.scratch), 'FIRE scratch target leaves the source stage')
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.resolve(digest), path)
        require(file_hash(path) == digest, 'FIRE staged source bytes differ')
        return path

    def snapshot(self, digest, name, *, market_only=False):
        manifest = self.stage(digest, Path(name) / 'manifest.json')
        for entry in read_json(manifest)['entries'].values():
            if market_only and entry['file'] == 'base_targets.parquet':
                continue
            self.stage(entry['sha256'], Path(name) / entry['file'])
        return Snapshot(manifest.parent, verify=not market_only)


@contextmanager
def source_helpers():
    sys.path.insert(0, str(HELPERS))
    try:
        import probe_fire_modular_targets_v5 as original
        from audit_financial_asof_order import stable_build
        import fire_extended_calendar_loader as period
        from prepare_fire_financial_targets_v2 import target_function

        yield original, stable_build, period, target_function
    finally:
        sys.path.remove(str(HELPERS))


class FeatureContext(Context):
    def __init__(self, scratch, stock_snapshot, market_snapshot):
        super().__init__(scratch, initial_cash=1e6)
        self.source = {'stocks': stock_snapshot, 'fire': market_snapshot}

    def snapshot(self, name):
        return self.source[name]


def frozen_code(archive, protocol, *, study_plan=STUDY_PLAN, expected_modules=8):
    files = read_json(archive.resolve(ARCHIVE))['files']
    prefix = 'mirrors/' + study_plan + '/'
    nodes = {}
    for name, ref in files.items():
        if name.startswith(prefix + 'tools/') and name.endswith('.py'):
            key = name.removeprefix(prefix)
            path = archive.stage(ref['sha256'], Path('code') / key)
            nodes[key] = {'logical_path': key, 'sha256': ref['sha256'],
                          'source_ref': {'path': str(path), 'sha256': ref['sha256']}}
    require(len(nodes) == expected_modules, 'FIRE frozen source closure differs')
    record = read_json(archive.resolve(protocol['original_catalog_ref']['sha256']))[study_plan]
    require(record['original_ref']['sha256'] == study_plan, 'FIRE original study plan differs')
    refs = {path['name']: path for path in record['lane_sources']}
    lane_sources = []
    for name in ('lanes/stocks.py', 'lanes/fire_complements.py'):
        ref = refs[name]['local_ref']
        path = archive.stage(ref['sha256'], Path('src/quant_research') / name)
        lane_sources.append({'name': name, 'local_ref': {'path': str(path), 'sha256': ref['sha256']}})
    bindings = []
    for row in record['policy_bindings']:
        ref = row['local_ref']
        key = row['original_ref']['path'].replace('\\', '/')
        logical = key.split('/reports/', 1)[1] if '/reports/' in key else None
        path = (archive.stage(ref['sha256'], Path('reports') / logical)
                if logical else Path(next(r['source_ref']['path'] for k, r in nodes.items() if key.endswith(k))))
        bindings.append({**row, 'local_ref': {'path': str(path), 'sha256': ref['sha256']}})
    return {**record, 'lane_sources': lane_sources, 'policy_bindings': bindings}, {'nodes': nodes}


def candidate_streams(archive):
    protocol = read_json(archive.resolve(PROTOCOL))
    calendar_file = archive.stage(CALENDAR, Path('source-calendar/calendar.json'))
    dates = pd.DatetimeIndex(protocol['expected_dates'])
    calendar = pd.DatetimeIndex([row['date'] for row in read_json(calendar_file)['rows']
                                 if row['is_open'] and row['date'] <= END])
    start = calendar.get_loc('2022-01-04')
    expected = calendar[(calendar >= '2020-01-01') & (calendar < END)
                        & ((pd.RangeIndex(len(calendar)) - start) % 60 == 0)]
    require(len(dates) == 28 and expected.equals(dates), 'FIRE68 frozen formation phase differs')
    record, closure = frozen_code(archive, protocol)
    stock = archive.snapshot(protocol['stock_snapshot_ref']['sha256'], 'stocks')
    market = archive.snapshot(protocol['market_snapshot_ref']['sha256'], 'fire', market_only=True)
    context = FeatureContext(archive.scratch, stock, market)
    feature_path = archive.stage(EXTENDED_FEATURES, Path('source-features/fire59-source-frame.parquet'))
    original_features_ref = archive.resolve(ORIGINAL_FEATURES)
    extended_key = 'admitted-inputs/' + EXTENDED_FEATURES + '/fire59-source-frame.parquet'
    with source_helpers() as (original, stable_build, period, target_function):
        path = Path(record['lane_sources'][0]['local_ref']['path'])
        frozen, current = [
            {node.name: ast.dump(node) for node in ast.parse(source.read_text('utf-8-sig')).body
             if isinstance(node, ast.FunctionDef)}
            for source in (path, Path(stocks.__file__))
        ]
        for name in ('annual_source', 'residual_score'):
            require(frozen[name] == current[name], 'FIRE historical stock helper changed', function=name)
        build, _ = stable_build(path)
        frozen_stocks = SimpleNamespace(**vars(stocks))
        frozen_stocks.build = build
        frozen_stocks.targets = target_function(path, dates)

        class FIRE68Functions(period.CalendarExtendedFunctions):
            def materialize(self, key, ref):
                # All source files are digest-verified in the clean scratch.
                destination = self.root / key
                require(destination.resolve().is_relative_to(self.root.resolve()), 'FIRE mirror path escaped')
                destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.exists():
                    shutil.copyfile(ref['path'], destination)
                require(file_hash(destination) == ref['sha256'], 'FIRE source mirror differs')
                return {'path': str(destination), 'sha256': ref['sha256']}

            def load(self, path):
                module = super().load(path)
                # Only substitute the two verified copies of the ex-date recipe.
                # Other historical policies keep their original event and formation clocks.
                if self.nodes[original.logical(path)]['sha256'] in {
                    'a41c293fa4743ac4ba1e017f824769e77e34c494433fef09a85cd365e2447853',
                    '3ae26e20f3a2142b0b9e6a63dd4f8cc6b873c430164137f961210f4beeb1e269',
                }:
                    module._correct_paid = partial(fire.ex_date_paid_features, dates=dates)
                for loaded in self.modules.values():
                    if getattr(loaded, 'FRAME_SHA', None) == ORIGINAL_FEATURES:
                        loaded.FRAME = self.root / extended_key
                        loaded.FRAME_SHA = EXTENDED_FEATURES
                        self.bound[extended_key] = {'path': str(feature_path), 'sha256': EXTENDED_FEATURES}
                        self.materialize(extended_key, self.bound[extended_key])
                return module

        class SourceObjects:
            def resolve(self, sha256):
                require(sha256 == ORIGINAL_FEATURES, 'unexpected FIRE source-code constant', sha256=sha256)
                return original_features_ref

        with (patch.object(original, 'stocks', frozen_stocks),
              patch.object(original, 'ROOT', archive.scratch),
              patch.object(original, 'CentralStore', SourceObjects),
              patch.object(period, 'OUT', archive.scratch)):
            loader = FIRE68Functions(STUDY_PLAN, record, closure, context, archive.scratch / 'recipe', {})
            study = next(row['original_ref']['path'] for row in record['policy_bindings']
                         if row['pointer'] == '$/study_ref')
            adapter = loader.load(study).adapter()
            key = 'two_year_fcf_floor'
            require('replay' in vars(adapter) and adapter.replay is original.forbidden,
                    'FIRE source code exposes a funded execution path')
            streams = {role: adapter.targets(key, direction) for role, direction in adapter.target_directions.items()}
            for targets, details in streams.values():
                require(details['mode'] == 'formation60'
                        and pd.DatetimeIndex(targets.formation_date.unique()).equals(dates)
                        and pd.DatetimeIndex(details['receipt'].formation_date).equals(dates),
                        'FIRE68 source does not contain each admitted formation')
            example = finance_case(archive, adapter, streams['candidate'][0])
            return streams, adapter.market.calendar, example


def finance_case(archive, adapter, targets):
    day = pd.Timestamp('2023-07-03')
    code = '000822.SZ'
    require(len(targets.loc[targets.formation_date.eq(day) & targets.ts_code.eq(code)]) == 1,
            'FIRE68 raw filing example was not selected')
    frame = adapter.source_frame
    row, = frame.loc[frame.ts_code.eq(code) & frame.formation_date.eq(day)].itertuples(index=False)
    fiscal = [row.end_date, row.prior_fin_fiscal_end]
    manifest = read_json(archive.resolve(ORIGINAL_CASHFLOW_PAGES))
    stock = adapter.context.snapshot('stocks')
    balances = stock.table('balance_detail')
    balances = balances.loc[balances.ts_code.eq(code) & balances.report_type.astype(str).eq('1')].copy()
    balances['visible'] = balances[['ann_date', 'f_ann_date']].apply(pd.to_datetime).max(axis=1)
    balances = balances.sort_values(['visible', 'update_flag'])
    filings = []
    for prefix, end, assets, balance_visible in zip(
            ('', 'prior_'), fiscal, (row.total_assets, row.prior64_balance_total_assets),
            (row.balance_detail_visible, row.prior64_balance_visible), strict=True):
        period = end.strftime('%Y%m%d')
        matches = []
        for page in (page for page in manifest['pages'] if page['period'] == period):
            body = read_json(archive.resolve(page['sha256']))['data']
            require(body['fields'] == page['fields'] and len(body['items']) == page['rows'],
                    'original vendor page schema differs')
            matches.extend((dict(zip(body['fields'], values, strict=True)), page['sha256'])
                           for values in body['items'] if values[0] == code)
        annual = pd.DataFrame([{**doc, 'page_sha256': digest} for doc, digest in matches
                               if str(doc['report_type']) == '1'])
        annual['visible'] = annual[['ann_date', 'f_ann_date']].apply(pd.to_datetime).max(axis=1)
        doc = annual.dropna(subset='visible').sort_values(['visible', 'update_flag']).iloc[-1]
        visible = doc['visible']
        cal = adapter.market.calendar
        opens = cal[cal.searchsorted(visible, side='right')]
        cfo, capex = (float(doc[name]) for name in ('n_cashflow_act', 'c_pay_acq_const_fiolta'))
        balance = balances.loc[pd.to_datetime(balances.end_date).eq(end)].iloc[-1]
        require((cfo, capex, visible, opens) == tuple(getattr(row, prefix + 'fin_' + key) for key in
                ('n_cashflow_act', 'c_pay_acq_const_fiolta', 'visible', 'available'))
                and assets == balance.total_assets and balance_visible == balance.visible
                and assets > 0 and capex >= 0 and opens <= day and balance_visible <= day,
                'frozen FIRE fiscal source evidence differs')
        filings.append({'fiscal_end': str(end.date()), 'ann_date': doc['ann_date'], 'f_ann_date': doc['f_ann_date'],
                        'announced': str(visible.date()), 'available_session': str(opens.date()),
                        'cfo_cny': cfo, 'long_term_asset_cash_capex_cny': capex, 'assets_cny': float(assets),
                        'balance_announcement': str(balance_visible.date()), 'vendor_page_sha256': doc['page_sha256'],
                        'balance_source_sha256': stock.manifest['entries']['balance_detail']['sha256'],
                        'ratio': (cfo - capex) / assets})
    require(fiscal[0] - pd.DateOffset(years=1) == fiscal[1] == row.prior64_balance_fiscal_end
            and pd.Timestamp(filings[1]['available_session']) < day, 'FIRE filing pair lies outside frozen timing')
    return {'ts_code': code, 'formation_date': str(day.date()), 'filings': filings,
            'raw_two_year_floor': min(row['ratio'] for row in filings)}


def base_stream(archive, manifest):
    require(manifest['sha256'] == BASE_SOURCE
            and tuple(file_hash(Path(module.__file__)) for module in (fire_deployed, base_signal)) == BASE_CODE,
            'I9A3 raw manifest or previously validated generator changed')
    targets, _ = fire_deployed.generate(manifest, end=END, workspace=WORKSPACE)
    pd.testing.assert_frame_equal(targets, pd.read_parquet(archive.resolve(BASE_TARGETS)), check_exact=True)
    receipt = targets.groupby('formation_date', as_index=False).agg(
        source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
    receipt['economic_policy'] = 'deployed_daily_carry'
    return targets, {'receipt': receipt, 'mode': 'deployed_daily_carry'}


def compare_cohort(cohort, plan_path, market_release, streams, calendar, output, finance):
    template = read_json(plan_path)
    trial, execution = template['trial_id'], template['execution']
    expected_build = read_json(market_release / 'installation.json')['build_sha256']
    registry = PlanRegistry([], plan_dir=market_release / 'plans')
    require(registry.get(trial, DEFINITION, 'research') == template
            and template['build_sha256'] == expected_build and template['runner'] == 'historical'
            and execution['cohort'] == cohort and trial == execution['comparison_id'] and trial.endswith(':' + ITEM),
            'FIRE68 template is not the same registered historical market')
    with historical_catalog_scope(execution):
        contract = _Accounts(execution)
        require(len(contract.gold) == len(template['accounts']) in (26, 31)
                and contract.plan['delivery_contract']['base_provider']['strategy_id'] == BASE_ID
                and contract.plan['initial_cash'] == 1e6
                and {logical_account(name, contract.plan) for name in contract.gold}
                == {(row['role'], row['scenario']) for row in template['accounts'] if row['cohort'] == cohort},
                'FIRE68 original roles or funding differ')
        members = {role: {} for role in streams}
        for name, source_role in contract.role_inputs.items():
            role = 'base' if source_role in ('__base__', 'deployed') else source_role.removeprefix('control:')
            members[role][name] = contract.gold[name]['account_id']
        roles = {}
        for role, (global_targets, details) in streams.items():
            targets = fire.crop_coherent_frame(global_targets, calendar, **contract.request['window'])
            receipt = fire.crop_coherent_frame(details['receipt'], calendar, **contract.request['window'])
            dates = pd.DatetimeIndex(receipt.formation_date)
            representative = next(name for name in members[role]
                                  if logical_account(name, contract.plan)[1] == 'normal')
            folder, manifest, _ = contract.original_manifest(representative)
            for table, fresh in (('frozen_targets', targets), ('formation_receipt', receipt)):
                pd.testing.assert_frame_equal(fresh, _frozen_frame(folder, manifest, table, contract.workspace),
                                              check_exact=True)
            for name in members[role]:
                original = contract.gold[name]['identity']
                require(original['targets'] == frame_identity(targets)
                        and original['formation_receipt'] == frame_identity(receipt)
                        and original['decision_dates'] == [str(day) for day in dates],
                        'FIRE68 recomputed inputs differ from an original scenario', role=name)
            targets_path, receipt_path = (output / f'{cohort}-{role}-{table}.parquet' for table in ('targets', 'receipt'))
            for path, value in ((targets_path, targets), (receipt_path, receipt)):
                value.to_parquet(path, index=False)
                pd.testing.assert_frame_equal(pd.read_parquet(path), value, check_exact=True)
            roles[role] = {'mode': details['mode'], 'decision_dates': [str(day.date()) for day in dates],
                           'targets_ref': reference(targets_path), 'receipt_ref': reference(receipt_path),
                           'original_accounts': members[role]}
            if role != 'base' and cohort in ('cash_start_2020', 'cash_start_2021', 'continuous'):
                orders = _frozen_frame(folder, manifest, 'orders', contract.workspace)
                early = dates[dates.year < 2022]
                traded = orders.loc[orders.fill_quantity.ne(0)].groupby('formation').size()
                require(len(early) == (8 if cohort == 'continuous' else 4) and early.isin(traded.index).all(),
                        'FIRE68 early formation does not have saved nonzero fills', role=role, cohort=cohort)
                roles[role]['archived_early_fills'] = {str(day.date()): int(traded.loc[day]) for day in early}
                roles[role]['archived_orders_sha256'] = manifest['tables']['orders']['sha256']
            if role == 'base' and cohort in ('cash_start_2020', 'cash_start_2021', 'continuous'):
                withdrawal = next(name for name in members[role] if name.startswith('base:')
                                  and logical_account(name, contract.plan)[1] == 'withdrawal')
                folder, manifest, _ = contract.original_manifest(withdrawal)
                equity = _frozen_frame(folder, manifest, 'daily_equity', contract.workspace)
                accounting = _frozen_frame(folder, manifest, 'accounting', contract.workspace)
                index = pd.to_datetime(equity.trade_date)
                found = equity.loc[index.dt.year.le(2021) & index.dt.month.eq(7) & equity.withdrawal_cny.gt(0)]
                debits = accounting.set_index('trade_date').external_cashflow
                require(len(found) == (2 if cohort == 'continuous' else 1)
                        and found.unmet_withdrawal_cny.eq(0).all() and found.forced_sale_count.eq(0).all()
                        and (~found.reserve_breach).all()
                        and found.set_index('trade_date').withdrawal_cny.eq(-debits.reindex(found.trade_date)).all(),
                        'archived I9A3 July withdrawal differs between original books')
                roles[role]['archived_july_withdrawal'] = {
                    'account_id': contract.gold[withdrawal]['account_id'],
                    'daily_equity_sha256': manifest['tables']['daily_equity']['sha256'],
                    'accounting_sha256': manifest['tables']['accounting']['sha256'],
                    'amounts_cny': {str(pd.Timestamp(row.trade_date).date()): float(row.withdrawal_cny)
                                    for row in found.itertuples(index=False)}}
        if cohort == 'cash_start_2023':
            name = 'candidate:normal'
            folder, manifest, _ = contract.original_manifest(name)
            orders = _frozen_frame(folder, manifest, 'orders', contract.workspace)
            trade, = orders.loc[orders.ts_code.eq(finance['ts_code'])
                                  & pd.to_datetime(orders.formation).eq(finance['formation_date'])
                                  & orders.fill_quantity.gt(0)].itertuples(index=False)
            finance['archived_trade'] = {'cohort': cohort, 'execution_date': str(pd.Timestamp(trade.trade_date).date()),
                                         'fill_quantity': int(trade.fill_quantity), 'execution_price': float(trade.execution_price),
                                         'order_table_sha256': manifest['tables']['orders']['sha256'],
                                         'account_id': contract.gold[name]['account_id']}
        return {'comparison_id': trial, 'original_plan_ref': execution['plan_ref'],
                'market_plan_ref': reference(plan_path), 'roles': roles}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--market-release', required=True, type=Path)
    parser.add_argument('--scratch-root', type=Path)
    parser.add_argument('--objects', type=Path, default=Path('//FNOS/backtesting_archive/quant_research/objects/sha256'))
    args = parser.parse_args()
    output = args.output.resolve()
    market_release = args.market_release.resolve(strict=True)
    require(output.parent.is_dir() and not output.exists(), 'FIRE source output must be a new evidence directory')
    require(Path(stocks.__file__).resolve().is_relative_to(WORKSPACE / 'src'), 'FIRE source imports another checkout')
    output.mkdir()
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = perf_counter(), process_time()
    with (TemporaryDirectory(prefix='fire68-source-', dir=args.scratch_root) as scratch,
          patch.object(socket.socket, 'connect', _deny_network),
          patch.object(socket.socket, 'connect_ex', _deny_network),
          patch.object(socket, 'create_connection', _deny_network)):
        archive = Archive(args.objects.resolve(strict=True), Path(scratch).resolve())
        streams, calendar, finance = candidate_streams(archive)
        candidate_elapsed = perf_counter() - wall
        base_ref = reference(BASE_MANIFEST)
        streams['base'] = base_stream(archive, base_ref)
        source_elapsed = perf_counter() - wall
        catalog = read_json(archive.resolve(CATALOG))['items'][ITEM]
        for role, direction in catalog['target_directions'].items():
            targets, details = streams[role]
            row = catalog['directions'][str(direction)]
            require(not row['source_gaps'], 'FIRE68 original coherent trajectory had a source gap')
            for key, value in (('targets_ref', targets), ('receipt_ref', details['receipt'])):
                pd.testing.assert_frame_equal(value, pd.read_parquet(archive.resolve(row[key]['sha256'])), check_exact=True)
        finance['minimum_source_boundary'] = 'archived FIRE59 annual feature frame with raw cashflow sample reconciliation'
        result = {'schema': 'fire68_source_reconstruction_v1', 'item': ITEM, 'definition_sha256': DEFINITION,
                  'started_at': started, 'source_archive_sha256': ARCHIVE, 'source_protocol_sha256': PROTOCOL,
                  'environment': environment_identity(), 'python': sys.executable,
                  'inputs': {'base_raw_ref': base_ref,
                             'cashflow_case_pages_sha256': ORIGINAL_CASHFLOW_PAGES,
                             'admitted_feature_frame_sha256': EXTENDED_FEATURES,
                             'source_driver_ref': reference(Path(__file__)),
                             'paid_feature_kernel_ref': reference(Path(fire.__file__)),
                             'source_helper_refs': [reference(HELPERS / file) for file in HELPER_FILES]},
                  'finance_case': finance, 'base_strategy_id': BASE_ID,
                  'base_fresh_rows_exact': len(streams['base'][0]),
                  'limitations': ['current_vendor_revisions_first_publication_unverified',
                                  'then_available_earlier_revisions_may_be_missing',
                                  'historically_exposed_window', 'feature_vintage_frozen'],
                  'funded_accounts': 0, 'formation_seconds': candidate_elapsed,
                  'base_generation_and_full_exact_seconds': source_elapsed - candidate_elapsed,
                  'cohorts': {}}
        for cohort, filename in PLANS.items():
            result['cohorts'][cohort] = compare_cohort(cohort, market_release / 'plans' / (filename + '.json'),
                                                       market_release, streams, calendar, output, finance)
            print(f'{cohort} exact FIRE68 and I9A3 source inputs', flush=True)
        result.update(finished_at=datetime.now(timezone.utc).isoformat(), wall_seconds=perf_counter() - wall,
                      cpu_seconds=process_time() - cpu)
        report = output / 'source-proof.json'
        write_json(report, result)
        require(read_json(report) == result, 'FIRE source proof differs on readback')
        print(reference(report), flush=True)


if __name__ == '__main__':
    main()
