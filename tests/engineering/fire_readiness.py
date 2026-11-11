"""FIRE78-04 frozen-input oracle for the public FIRE household provider.

All inputs resolve from the NAS catalog. Engineering account outputs have their
own NAS root. The active FIRE79 task and its accounts are never opened.
"""
import argparse
import json
from pathlib import Path
import shutil
import time
import traceback
from datetime import datetime, timezone

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, Snapshot, file_hash, write_json
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.execution import prepare, provider_call
from quant_research.continuity.provider_campaign import ProviderCampaign
from quant_research.continuity.representative import compare_account_tables
from quant_research.core.experiment import canonical_hash
from quant_research.core.fire_evaluation import fire_household_v1
from quant_research_signal_runtime import adapter, fire_provider
from quant_research_signal_runtime.observation import Guard, observe_process
from quant_research_signal_runtime.release import freeze_release, runtime_paths
from quant_research_signals import fire
from quant_research import runner


RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
ITEM = 'FIRE78-04'
BASE = Path(r'\\FNOS\backtesting_archive\quant_research\tests\three-lane-readiness-20261111\fire')
ROOT = Path(__file__).resolve().parents[2]
LIMITATIONS = ('Historical exposed development window; current-vintage revisions are not certified first-release PIT.',)


def _read(store, ref):
    return json.loads(store.resolve(ref['sha256']).read_bytes())


def _resolved(store, ref):
    return fire_provider.reference(store.resolve(ref['sha256']))


def discover():
    store = CentralStore()
    with store.batch_connections():
        review, revision = store.get('operational_review', 'bank_fire_cashflow/'+RUN)
        result = _read(store, review['result_ref'])
        refs = result['evidence_refs']

        def find(suffix):
            matches = [ref for ref in refs if ref['path'].replace('\\', '/').endswith(suffix)]
            assert len(matches) == 1, suffix
            return matches[0]

        saved = _read(store, find('campaign/'+ITEM+'/bank_fire_cashflow/items/'+ITEM+'/result.json'))
        plan = _read(store, find('campaign/'+ITEM+'/bank_fire_cashflow/plan.json'))
        selected = {name: _resolved(store, find(suffix)) for name, suffix in {
            'features': 'source-frame-v5.parquet', 'actions': 'source-actions-v1.parquet',
            'result': 'campaign/'+ITEM+'/bank_fire_cashflow/items/'+ITEM+'/result.json',
            'plan': 'campaign/'+ITEM+'/bank_fire_cashflow/plan.json',
            'metrics': 'analysis/'+ITEM+'/metrics.json'}.items()}
        source = saved['accounts']['candidate']['identity']['sources']
        manifests = {}
        # These exact historical manifest paths are locators. Only catalog-
        # verified bytes matching the saved account source identities are used.
        for domain in ('stocks', 'fire'):
            locator = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')/domain/'manifest.json'
            digest = file_hash(locator)
            actual = store.resolve(digest)
            assert canonical_hash(json.loads(actual.read_bytes())) == source[domain]
            manifests[domain] = fire_provider.reference(actual)
        payload = {'run_id': RUN, 'item_id': ITEM, 'review_revision': revision, 'inputs': selected,
                   'snapshot_manifests': manifests, 'source_identities': source,
                   'roles': plan['target_directions'], 'reference_inheritance': result.get('reference_inheritance')}
        BASE.mkdir(parents=True, exist_ok=True)
        RunStore(BASE).freeze('discovery.json', payload)
    return {'inputs': selected, 'snapshot_manifests': manifests}


def materialize():
    frozen = json.loads((BASE/'discovery.json').read_bytes())
    store = CentralStore()
    receipts = []
    with store.batch_connections():
        for domain, ref in frozen['snapshot_manifests'].items():
            manifest_path = store.resolve(ref['sha256'])
            manifest = json.loads(manifest_path.read_bytes())
            root = BASE/'inputs'/domain
            root.mkdir(parents=True, exist_ok=True)
            objects = store.resolve_many(entry['sha256'] for entry in manifest['entries'].values())
            for entry in manifest['entries'].values():
                target = (root/entry['file']).resolve()
                assert target.is_relative_to(root.resolve())
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copyfile(objects[entry['sha256']], target)
                assert file_hash(target) == entry['sha256']
            if not (root/'manifest.json').exists():
                shutil.copyfile(manifest_path, root/'manifest.json')
            assert file_hash(root/'manifest.json') == ref['sha256']
            snapshot = Snapshot(root)
            assert snapshot.identity == frozen['source_identities'][domain]
            receipts.append({'domain': domain, 'files': len(objects), 'manifest': fire_provider.reference(root/'manifest.json')})
    RunStore(BASE).freeze('materialization.json', receipts)
    return receipts


def freeze(label):
    discovery = json.loads((BASE/'discovery.json').read_bytes())
    saved = json.loads(Path(discovery['inputs']['result']['path']).read_bytes())
    plan = json.loads(Path(discovery['inputs']['plan']['path']).read_bytes())
    references = {name: discovery['inputs'][name] for name in ('features', 'actions')}
    definition = saved['design']
    spec = {'definition': definition, 'mechanism': 'quant_research_signals.fire.goodwill_balance',
        'parameters': {'start': '2022-01-04', 'end': '2025-12-31'},
        'clock': {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
        'roles': ['candidate', 'control', 'parent', 'extra', 'reverse'], 'limitations': list(LIMITATIONS)}
    roles = {'candidate': 'candidate', 'control:control': 'control', 'control:parent': 'parent',
             'control:extra': 'extra', 'reverse': 'reverse'}
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': fire_provider.LANE, 'capability': 'weights',
        'account_model': 'fire_raw_cash', 'initial_cash': 1_000_000, 'concurrency': 1,
        'budget_basis': 'One FIRE78-04 full five-scenario role comparison.',
        'stop_rule': 'Any exact mismatch, account/audit failure or resource budget breach.',
        'limitations': list(LIMITATIONS), 'prepare_seconds': 180, 'task_seconds': 1800,
        'process_tree_rss_bytes': 4*1024**3,
        'max_rows': 20_000_000, 'max_sessions': 2000, 'max_definitions': 10}
    paths = runtime_paths(ROOT) | {Path(__file__).resolve()}
    for package in ('quant_research_signals', 'quant_research_signal_runtime'):
        paths |= set((ROOT/'src'/package).glob('*.py'))
    release = freeze_release(ROOT, paths)
    declaration = {'scope': scope, 'source_refs': [discovery['inputs']['plan']], 'source_release': release,
        'cohorts': {'original': {
            'view': {'references': references, 'formats': {name: {'format': 'parquet'} for name in references},
                     'limitations': list(LIMITATIONS)},
            'specifications': {role: spec for role in roles}, 'signal_roles': roles,
            'snapshot_root': str(BASE/'inputs'), 'window': {'start': '2022-01-04', 'end': '2025-12-31'}}}}
    RunStore(BASE/label).freeze('provider-input.json', declaration)
    frozen = fire_provider.freeze_declaration(json.loads((BASE/label/'provider-input.json').read_bytes()),
        workspace=ROOT, destination=BASE/label/'frozen')
    providers = frozen['providers']
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    ledger = MySQLResearchLedger(fire_provider.LANE, workspace=ROOT)
    state = ledger.status()['state']
    mandate = next(version['mandate'] for version in state['versions']
                   if version['sha256'] == plan['delivery_contract']['mandate_sha256'])
    request = {'lane': fire_provider.LANE, 'execution': mandate['execution'], 'constraints': mandate['constraints'],
        'window': {'start': '2022-01-04', 'end': '2025-12-31'},
        'require_dependency_modules': True, 'mandate': {**mandate, 'purpose': 'engineering_fixture'},
        'experiment': definition, 'implementation_checks': True,
        'comparison_protocol': plan['comparison_protocol']}
    write_json(BASE/label/'providers.json', providers['original'])
    write_json(BASE/label/'request.json', request)
    return {'provider_roles': list(providers['original']), 'definition': definition['item_id']}


def validate_signal(label):
    discovery = json.loads((BASE/'discovery.json').read_bytes())
    saved = json.loads(Path(discovery['inputs']['result']['path']).read_bytes())
    providers = json.loads((BASE/label/'providers.json').read_bytes())
    packet = json.loads(Path(providers['candidate']['config']['packet_ref']['path']).read_bytes())
    frozen = packet['cohorts']['original']
    view = adapter.read_inputs(frozen['references'], frozen['formats'], frozen['limitations'])
    adapter.source_identity()
    spec = fire_provider.specification(frozen['roles']['candidate'])
    bundle = adapter.build_signal(spec, view)
    store = CentralStore()
    rows = []
    with store.batch_connections():
        for role in frozen['roles']:
            original = frozen['signal_roles'][role]
            target, details = adapter.legacy_output(bundle, original)
            expected = saved['accounts'][original]
            manifest = _read(store, {'sha256': expected['manifest_sha256']})
            tables = manifest['tables']
            for name, actual in (('frozen_targets', target), ('formation_receipt', details['receipt'])):
                pd.testing.assert_frame_equal(actual, pd.read_parquet(store.resolve(tables[name]['sha256'])), check_exact=True)
            assert list(details['decisions']) == list(pd.DatetimeIndex(expected['identity']['decision_dates']))
            check = expected['identity'].get('implementation_check')
            if check is not None:
                assert details.get('implementation') == check['declaration']
            rows.append({'role': role, 'tables': 'exact', 'decisions': 'exact',
                         'implementation': details.get('implementation')})
    write_json(BASE/label/'signal-validation.json', {'rows': rows, 'status': 'passed', 'tools_executions': 0})
    return rows


def saved_evaluation(label):
    """Re-evaluate the complete archived comparison without replaying any account."""
    discovery = json.loads((BASE/'discovery.json').read_bytes())
    saved = json.loads(Path(discovery['inputs']['result']['path']).read_bytes())
    original_metrics = json.loads(Path(discovery['inputs']['metrics']['path']).read_bytes())
    store = CentralStore()
    books, mapping, account_refs = {}, {}, {}
    roles = ['candidate', 'deployed', 'control:control', 'control:parent', 'control:extra', 'control:reverse']
    with store.batch_connections():
        for name, role, cost, delay, withdrawal in fire_provider.SignalFire.required_account_jobs(roles):
            variant = name.removeprefix(role+':')
            prefix = 'base:candidate' if role == 'deployed' else role.removeprefix('control:')
            original = prefix+('' if variant == 'normal' else '_'+variant)
            ref = saved['base_accounts'][original] if role == 'deployed' else saved['accounts'][original]
            manifest = _read(store, {'sha256': ref['manifest_sha256']})
            paths = store.resolve_many(table['sha256'] for table in manifest['tables'].values())
            books[name] = {key: pd.read_parquet(paths[table['sha256']]) for key, table in manifest['tables'].items()}
            account_refs[name] = ref
            mapping[name] = original
        evaluation_input = {'accounts': books, 'interventions': saved['interventions'],
            'comparison_protocol': saved['qualification']['comparison_protocol'],
            'implementation_check': saved['accounts']['candidate']['identity']['implementation_check'], 'stateful': False,
            'context': {'roles': roles, 'initial_cash': 1e6, 'mandate': {'target': 'deployed'},
                        'account_refs': account_refs}}
        evaluated = fire_household_v1(evaluation_input)
        loaded = []

        def load_tables(name):
            loaded.append(name)
            return books[name]

        reduced = {**evaluation_input,
            'accounts': {name: {'daily_equity': tables['daily_equity']} for name, tables in books.items()},
            'context': {**evaluation_input['context'], 'load_account': load_tables}}
        assert fire_household_v1(reduced) == evaluated
        assert set(loaded) == set(books) and len(loaded) == len(books)
        fields = ['comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison', 'inference',
                  'year_windows', 'qualification', 'base_comparisons', 'household']
        for field in fields:
            assert evaluated[field] == saved[field], field
        assert evaluated['native_qualification'] == original_metrics['qualification']
        metric_rows = {row['role']: row for row in original_metrics['roles']}
        cash_rows = {row['role']: row for row in original_metrics['cash_bridges']}
        for name, metrics in evaluated['account_metrics'].items():
            for field, actual in metrics.items():
                assert actual == metric_rows[mapping[name]][field], (name, field, actual)
        for name, cash in evaluated['household_cash'].items():
            for field, actual in cash.items():
                assert actual == cash_rows[mapping[name]][field], (name, field, actual)
        session, _ = store.get('research_session', fire_provider.LANE+'/'+RUN)
        inheritance = session['reference_inheritance']
        assert session['status'] == 'completed' and inheritance['status'] == 'inherited'
        inherited = _read(store, inheritance['frozen_result_ref'])
        reference_progress = inherited['delivery_progress']['reference_matrix']
        assert reference_progress['ready'] and reference_progress['planned'] == reference_progress['completed'] == 1872
        reference_delivery = next(row for row in inherited['deliveries']
                                  if row['item_id'].startswith('reference-matrix:'))
        reference = {'status': inheritance['status'], 'predecessor_run': inheritance['run_id'],
            'plan_sha256': inheritance['plan_sha256'], 'frozen_result_ref': _resolved(store, inheritance['frozen_result_ref']),
            'deliveries': len(inherited.get('deliveries', [])), 'frozen_progress': reference_progress,
            'matrix_result_ref': _resolved(store, reference_delivery['result_ref']), 'replayed_accounts': 0}
    receipt = {'status': 'passed', 'original_fields_exact': fields, 'accounts': len(books),
               'metrics_fields_exact': sum(len(row) for row in evaluated['account_metrics'].values()),
               'household_cash_fields_exact': sum(len(row) for row in evaluated['household_cash'].values()),
               'native_qualification_exact': True, 'reduced_accounts_loaded': len(loaded), 'reference_inheritance': reference,
               'tools_executions': 0, 'account_replays': 0}
    write_json(BASE/label/'saved-evaluation.json', receipt)
    return receipt


def accounts(label, *, account_cache=None):
    """Run the shared public campaign and compare every table with the saved oracle."""
    from quant_research.adapters import placement
    placement_record = placement.apply()
    providers = json.loads((BASE/label/'providers.json').read_bytes())
    request = json.loads((BASE/label/'request.json').read_bytes())
    providers = {'candidate': providers['candidate'], 'deployed': providers['base'],
        **{role: provider for role, provider in providers.items() if role.startswith('control:')},
        'control:reverse': providers['reverse']}
    request['mandate'] = {**request['mandate'], 'purpose': 'engineering_fixture', 'target': 'deployed',
                          'benchmarks': {'deployed': providers['deployed']}}
    guard = Guard(providers['candidate'])
    guard.install()
    root = BASE/label/'public-campaign'
    with observe_process(output=root/'observation.json') as observation:
        campaign = ProviderCampaign(providers, request, ROOT,
            evaluation_spec={'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'fire_household_v1',
                             'gate': {'rule': 'campaign_gate_v1'}},
            trial_kind='exploration')
        completed = runner.run_campaign(campaign, root, engineering_fixture=True, account_processes=1,
                                        account_cache=account_cache,
                                        comparison_protocol=request['comparison_protocol'])
        account_jobs = list(campaign.account_jobs)
        del campaign
        result = completed[0]
        discovery = json.loads((BASE/'discovery.json').read_bytes())
        saved = json.loads(Path(discovery['inputs']['result']['path']).read_bytes())
        store = CentralStore()
        rows = []
        cache = RunStore(root/'_accounts')
        # The runner's engineering cache is rooted next to the lane directory.
        with store.batch_connections():
            for name, role, cost, delay, withdrawal in account_jobs:
                variant = name.removeprefix(role+':')
                old_name = ('base:candidate' if role == 'deployed' else role.removeprefix('control:'))
                old_name += '' if variant == 'normal' else '_'+variant
                expected = saved['base_accounts'][old_name] if role == 'deployed' else saved['accounts'][old_name]
                manifest = _read(store, {'sha256': expected['manifest_sha256']})
                paths = store.resolve_many(table['sha256'] for table in manifest['tables'].values())
                original = {key: pd.read_parquet(paths[ref['sha256']]) for key, ref in manifest['tables'].items()}
                current = result['accounts'][name]
                tables, actual_manifest = cache.load_account(current['account_id'], current['identity'], required=True)
                compared = compare_account_tables(tables, original, account_id=current['account_id'],
                    identity=current['identity'], reference_id=expected['account_id'], reference_identity=expected['identity'])
                assert actual_manifest['audit']['status'] == 'passed'
                assert actual_manifest['audit'] == expected['audit'], (name, 'audit differs from saved oracle')
                rows.append({'role': name, 'oracle_role': old_name, 'comparison': compared, 'audit': 'exact'})
            for field in ('comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison',
                          'inference', 'year_windows', 'qualification', 'household'):
                assert result[field] == saved[field], field
            base_comparisons = {'base:candidate'+('' if variant == 'normal' else '_'+variant):
                                result['comparisons']['deployed'][variant] for variant in fire_provider.VARIANTS}
            assert base_comparisons == saved['base_comparisons']
            original_metrics = json.loads(Path(discovery['inputs']['metrics']['path']).read_bytes())
            assert result['native_qualification'] == original_metrics['qualification']
        assert not observation['observation_errors'] and observation['peak_process_tree_rss_bytes'] <= 4*1024**3
    receipt = {'status': 'passed', 'accounts': rows, 'account_count': len(rows),
        'tables_exact': sum(row['comparison']['tables'] for row in rows), 'placement': placement_record,
        'account_cache': str(account_cache) if account_cache is not None else None,
        'reused_accounts': sum(ref['reused'] for ref in result['accounts'].values()),
        'new_accounts': sum(not ref['reused'] for ref in result['accounts'].values()),
        'observation': observation, 'runtime': runtime_identity(), 'tools_executions': len(guard.rejected),
        'executed_sources': sorted(guard.files),
        'reference_account_replays': 0,
        'source_release': json.loads(Path(providers['candidate']['config']['packet_ref']['path']).read_bytes())['source_release']}
    write_json(BASE/label/'account-validation.json', receipt)
    return {key: receipt[key] for key in ('status', 'account_count', 'tables_exact', 'reused_accounts',
                                         'new_accounts', 'observation')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['discover', 'materialize', 'freeze', 'signal', 'saved-evaluation', 'accounts'])
    parser.add_argument('--label', default='provider-01')
    parser.add_argument('--account-cache', type=Path)
    args = parser.parse_args()
    fn = {'discover': discover, 'materialize': materialize,
          'freeze': lambda: freeze(args.label), 'signal': lambda: validate_signal(args.label),
          'saved-evaluation': lambda: saved_evaluation(args.label),
          'accounts': lambda: accounts(args.label, account_cache=args.account_cache)}[args.action]
    try:
        print(json.dumps(fn(), ensure_ascii=False, indent=2, default=str))
    except Exception:
        write_json(BASE/args.label/('failure-'+args.action+'-'+datetime.now(timezone.utc).strftime('%H%M%S')+'.json'),
            {'action': args.action, 'traceback': traceback.format_exc(), 'environment': environment_identity()})
        raise


if __name__ == '__main__':
    main()
