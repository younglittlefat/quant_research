"""AER254 saved evidence against public AER signals, providers and development evaluation.

Run explicitly with --out on the isolated NAS engineering root. No central state is
changed. The default performs no account replay and never executes historical tools.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, json_value, write_json
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.execution import prepare, variants
from quant_research.continuity.implementation import prepare_check
from quant_research.core import aer_evaluation
from quant_research_signal_runtime import adapter, aer_provider
from quant_research_signals import aer, model, preparation


ROOT = Path(__file__).resolve().parents[2]
RUN = 'research-8108679ba1d1423588d60e3fd07cc80d'
OUT = Path(r'\\FNOS\backtesting_archive\quant_research\tests\three-lane-readiness-20261111\aer')
MANDATE_SHA = 'b4e851421ad2409708213aaa22f97cf711bc00b13b06c1e160f3c44cd49ec267'
GROUP_SCOPE = ('Prespecified: continuous quadratic GOLD realbuy/hold and variable adopted budget; nominal GOLD '
    'onoff raw/actualpresence; commodity>=2 reallegs and dominant switch; CN/HK and bank/security both '
    'realbuy/hold/selection-switch. Source-ready signals mapped by native lag; no event/power equivalence.')


def release_paths():
    from quant_research_signal_runtime.release import runtime_paths
    return runtime_paths(ROOT) | {Path(__file__).resolve()} | set((ROOT/'src/quant_research_signals').glob('*.py')) | \
        set((ROOT/'src/quant_research_signal_runtime').glob('*.py'))


def remap_refs(value, store):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            return aer_provider.reference(store.resolve(value['sha256']))
        return {key: remap_refs(child, store) for key, child in value.items()}
    if isinstance(value, list):
        return [remap_refs(child, store) for child in value]
    return value


def saved_table(store, bundle, row, name):
    key = 'run/accounts/'+row['account_id']+'/'+name+'.parquet'
    return pd.read_parquet(store.resolve(bundle['files'][key]['sha256']))


def group_contract(item, kind):
    groups = {'AER254-02': ['159980.SZ', '159981.SZ', '159985.SZ'], 'AER254-03': ['518880.SH'],
              'AER254-04': ['159919.SZ', '159920.SZ'], 'AER254-05': ['512800.SH', '512880.SH'],
              'AER254-06': ['511260.SH', '511010.SH']}
    scope = (GROUP_SCOPE if item != 'AER254-06' else
        'Prespecified06: both TEN and FIVE source-ready realbuys and delay-aligned positive holdings, '
        'dominant and raw selection switch. Source-ready signals mapped by native lag; no event/power equivalence.')
    return {'focus': groups[item], 'label': kind, 'minimum_positive_assets': 1 if item == 'AER254-03' else 2,
            'require_dominant_switch': item != 'AER254-03', 'require_raw_switch': True,
            'require_presence_switch': item == 'AER254-03', 'scope': scope}


def inputs(store, plan, bundle, row):
    config = remap_refs(plan['candidate']['config'], store)
    config['snapshot_root'] = str(ROOT/'artifacts/aer-historical-cohorts-preparation-v1/snapshots'/config['snapshot_identity'])
    snapshot = Snapshot(config['snapshot_root'])
    refs = {'base': aer_provider.reference(store.resolve(bundle['files'][
        'run/accounts/'+row['accounts']['deployed:normal']['account_id']+'/frozen_targets.parquet']['sha256'])),
        'returns': config['risk_returns_ref'], 'observed': config['observed_ref'], 'quotes': config['quote_ref'],
        'base_quotes': aer_provider.reference(snapshot.root/snapshot.manifest['entries']['base_quotes']['file'])}
    for name in ('treasury', 'margin', 'shibor'):
        if name+'_ref' in config:
            refs[name] = config[name+'_ref']
    formats = {name: {'format': 'parquet'} for name in refs}
    view = adapter.read_inputs(refs, formats, ('Historically exposed current-vintage development evidence.',))
    return config, view


def check(args):
    out = Path(args.out).resolve()
    out.relative_to(OUT.resolve())
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    receipt = {'saved_role_paths': 102, 'saved_unique_account_ids': 90, 'checks': {},
               'account_replays': 0, 'tools_executions': 0, 'status': 'running'}
    def observe_execution(event, values):
        if event == 'exec' and '/tools/' in str(values[0].co_filename).replace('\\', '/').lower():
            receipt['tools_executions'] += 1
            raise AssertionError('historical tools execution entered the public AER path')
    sys.addaudithook(observe_execution)
    store = CentralStore()
    matrix = json.loads((ROOT/'reports'/RUN/'receipts/economic-matrix.json').read_bytes())
    paths = sum(len(row['accounts']) for row in matrix['rows'])
    unique = {account['account_id'] for row in matrix['rows'] for account in row['accounts'].values()}
    assert paths == receipt['saved_role_paths'] and len(unique) == receipt['saved_unique_account_ids']
    mandate = json.loads(store.resolve(MANDATE_SHA).read_bytes())
    request_base = {'workspace': str(ROOT), 'lane': aer_provider.LANE, 'execution': mandate['execution'],
                    'constraints': mandate['constraints']}
    try:
        with store.batch_connections():
            for row in matrix['rows']:
                item = row['item_id']
                bundle = json.loads(store.resolve(row['bundle']['sha256']).read_bytes())
                plan = json.loads(store.resolve(bundle['files']['registered-plan.json']['sha256']).read_bytes())
                saved_result = json.loads(store.resolve(bundle['files']['result.json']['sha256']).read_bytes())
                config, view = inputs(store, plan, bundle, row)
                kind = config['kind']
                function = getattr(aer, kind)
                params = {'execution_codes': config['execution_codes'], 'window': plan['window']}
                values = preparation.aer_research_panels(view.values, **params)
                specs, outputs, identity_rows = {}, {}, {}
                signal_identity = adapter.specification_identity(view)
                original_roles = list(dict.fromkeys(key.rsplit(':', 1)[0] for key in row['accounts']))
                request = {**request_base, 'window': plan['window']}
                base_config = {key: value for key, value in config.items()
                               if key not in ('kind', 'role', 'risk_returns_ref', 'observed_ref', 'quote_ref',
                                              'treasury_ref', 'margin_ref', 'shibor_ref')}
                from quant_research.lanes import aer_actual
                base = aer_actual.prepare({**request, 'config': base_config})
                pd.testing.assert_frame_equal(values['base'], base['targets'], check_exact=True)
                for role in original_roles:
                    if role == 'deployed':
                        outputs[role] = base
                        continue
                    public_role = 'candidate' if role == 'information' else 'control:'+role
                    spec = model.SignalSpec(plan['experiment'], function, {'role': role}, **signal_identity,
                        clock={'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
                        roles=(role,), limitations=view.limitations, preparation=preparation.aer_research_panels,
                        preparation_parameters=params)
                    specs[public_role] = spec
                    result = adapter.build_signal(spec, view)
                    target, detail = adapter.legacy_output(result, role)
                    detail['_implementation_check'] = prepare_check(base['adapter'], target, detail, base['sessions'],
                                                                     request['constraints'])
                    outputs[role] = {**base, 'targets': target, 'details': detail}
                providers = None
                campaign = None
                if args.providers:
                    from quant_research_signal_runtime.release import freeze_release
                    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
                        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 1,
                        'prepare_seconds': 120, 'task_seconds': 600, 'process_tree_rss_bytes': 4*2**30, 'max_rows': 200000,
                        'max_sessions': 2000, 'max_definitions': 10, 'budget_basis': 'saved AER254 representative',
                        'stop_rule': 'stop on any exact difference', 'limitations': list(view.limitations)}
                    declarations = {role: {key: value for key, value in aer_provider._body(spec).items()
                        if key not in ('code_files', 'environment', 'input_hashes')} for role, spec in specs.items()}
                    declared = {'scope': scope, 'source_refs': [aer_provider.reference(store.resolve(MANDATE_SHA))],
                        'source_release': freeze_release(ROOT, release_paths()),
                        'cohorts': {'development': {'view': {'references': view.references, 'formats': view.values['_input_formats'],
                            'limitations': list(view.limitations)}, 'specifications': declarations,
                            'base_config': base_config, 'window': plan['window']}}}
                    write_json(out/item/'provider-input.json', declared)
                    providers = aer_provider.freeze_declaration(declared, workspace=ROOT,
                        destination=out/item/'frozen')['providers']['development']
                    public_providers = {'candidate': providers['candidate'], 'deployed': providers['base'],
                                        **{role: provider for role, provider in providers.items() if role.startswith('control:')}}
                    evaluation_spec = {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'aer_descriptive_v1',
                        'gate': {'rule': 'aer_event_activity_v1', 'base': 'deployed', 'control': 'control:matched',
                                 'criteria': mandate['criteria'], 'group_contract': group_contract(item, kind)}}
                    public_mandate = {**mandate, 'purpose': 'engineering_fixture',
                                      'benchmarks': {'deployed': providers['base']}}
                    campaign_request = {**request, 'experiment': plan['experiment'], 'mandate': public_mandate}
                    write_json(out/item/'campaign-input.json', {'request': campaign_request, 'providers': public_providers,
                                                               'evaluation_spec': evaluation_spec, 'trial_kind': plan['kind']})
                    from quant_research.continuity.provider_campaign import ProviderCampaign
                    campaign = ProviderCampaign(public_providers, campaign_request, ROOT,
                                                evaluation_spec=evaluation_spec, trial_kind=plan['kind'])
                    for role in original_roles:
                        public_role = 'deployed' if role == 'deployed' else 'candidate' if role == 'information' else 'control:'+role
                        actual = campaign.prepared[public_role]
                        pd.testing.assert_frame_equal(actual['targets'], outputs[role]['targets'], check_exact=True)
                        pd.testing.assert_frame_equal(actual['details']['receipt'], outputs[role]['details']['receipt'], check_exact=True)
                        outputs[role] = actual
                for path, account in row['accounts'].items():
                    role = path.rsplit(':', 1)[0]
                    target, detail = outputs[role]['targets'], outputs[role]['details']
                    expected = saved_table(store, bundle, account, 'frozen_targets').set_index('formation_date')
                    pd.testing.assert_frame_equal(target.rename_axis('formation_date'), expected, check_exact=True)
                    pd.testing.assert_frame_equal(detail['receipt'], saved_table(store, bundle, account, 'formation_receipt'), check_exact=True)
                    manifest = json.loads(store.resolve(account['manifest_sha256']).read_bytes())
                    assert list(detail['decisions']) == list(pd.DatetimeIndex(manifest['identity']['decision_dates']))
                    if role != 'deployed':
                        assert detail['implementation'] == manifest['identity']['implementation_check']['declaration']
                    identity_rows[path] = manifest['identity']
                tables = {path: {name: saved_table(store, bundle, account, name) for name in aer_provider.ACCOUNT_TABLES}
                          for path, account in row['accounts'].items()}
                activity = {role: aer_evaluation.target_activity(outputs['information']['targets'], outputs[role]['targets'],
                            mandate['criteria']) for role in ('deployed', 'matched')}
                assert json_value(activity) == saved_result['target_activity']
                gates = {role+':'+variant: aer_evaluation.effectiveness(tables['information:'+variant], tables[role+':'+variant],
                    outputs['information']['targets'], outputs[role]['targets'], mandate['criteria'])
                    for role in ('deployed', 'matched') for variant in ('normal', 'cost')}
                assert json_value(gates) == saved_result['gates']
                implementation = {role+':'+variant: aer_evaluation.required_sleeve_participation(outputs[role]['targets'],
                    tables[role+':'+variant], plan['required_instruments'][role],
                    check=outputs[role]['details'].get('_implementation_check'), delay=delay)
                    for role in original_roles if role != 'deployed' for variant, (_, delay) in variants(mandate['execution']).items()}
                for variant, (_, delay) in variants(mandate['execution']).items():
                    key = 'information:'+variant
                    group = aer_evaluation.candidate_group_check(outputs['information'], tables[key], delay=delay,
                                                                 contract=group_contract(item, kind))
                    implementation[key]['private_candidate_group'] = group
                    implementation[key]['passed'] &= group['passed']
                assert json_value(implementation) == saved_result['required_sleeve_participation']
                review = aer_evaluation.financial_review(tables, 'matched', initial_cash=50000.,
                    scenarios=variants(mandate['execution']), identities=identity_rows)
                original_review = json.loads(store.resolve(bundle['files']['development-review.json']['sha256']).read_bytes())
                for field in ('roles', 'bad_windows', 'account_summary'):
                    if field == 'roles':
                        for path, role_result in review[field].items():
                            assert json_value(role_result) == {key: value for key, value in original_review[field][path].items()
                                if key not in ('metrics', 'mean_cash_weight', 'gross_turnover')}
                    else:
                        assert json_value(review[field]) == original_review[field]
                role_names = {role: 'candidate' if role == 'information' else 'deployed' if role == 'deployed' else
                              'control:'+role for role in outputs}
                public_prepared = {role_names[role]: source for role, source in outputs.items()}
                public_tables = {role_names[key.rsplit(':', 1)[0]]+':'+key.rsplit(':', 1)[1]: value
                                 for key, value in tables.items()}
                judged = aer_evaluation.aer_descriptive_v1(public_tables, prepared=public_prepared, mandate=mandate,
                    variants=variants(mandate['execution']), control='control:matched',
                    comparison_protocol=plan['comparison_protocol'], group_contract=group_contract(item, kind))
                assert judged['judgment'] == saved_result['status']
                assert judged['full_candidate_replay_allowed'] == saved_result['full_candidate_replay_allowed']
                assert judged['descriptive_comparison_complete'] == saved_result['descriptive_comparison_complete']
                for role in ('deployed', 'matched'):
                    assert json_value(judged['target_activity'][role_names[role]]) == saved_result['target_activity'][role]
                    for variant in ('normal', 'cost'):
                        assert json_value(judged['gates'][role_names[role]+':'+variant]) == saved_result['gates'][role+':'+variant]
                for role in outputs:
                    if role != 'deployed':
                        assert json_value(judged['required_sleeve_feasibility'][role_names[role]]) == saved_result[
                            'required_sleeve_feasibility'][role]
                        for variant in variants(mandate['execution']):
                            assert json_value(judged['required_sleeve_participation'][role_names[role]+':'+variant]) == saved_result[
                                'required_sleeve_participation'][role+':'+variant]
                if campaign is not None:
                    from quant_research.core.evaluation import CAMPAIGN_EVALUATORS, CAMPAIGN_GATES
                    target_sets = {role: campaign.targets(campaign.keys[0], role) for role in campaign.roles}
                    gate = campaign.evaluation_spec['gate']
                    count = CAMPAIGN_GATES[gate['rule']][0](target_sets, campaign.evaluation_sessions, gate)
                    gate_record = CAMPAIGN_GATES[gate['rule']][1](count, plan['comparison_protocol'], item=item, rule=gate)
                    context = campaign.evaluation_context({role_names[key.rsplit(':', 1)[0]]+':'+key.rsplit(':', 1)[1]:
                        {'identity': identity_rows[key]} for key in tables}, out/item)
                    shared_judgment = CAMPAIGN_EVALUATORS['aer_descriptive_v1']({'accounts': public_tables,
                        'context': context, 'comparison_protocol': plan['comparison_protocol'], 'base_daily': None})
                    assert shared_judgment['judgment'] == judged['judgment']
                    assert json_value(shared_judgment['gates']) == json_value(judged['gates'])
                    assert gate_record['passed'] == all(value['target_interventions_passed'] for value in activity.values())
                receipt['checks'][item] = {'role_paths_exact': len(row['accounts']), 'signal_roles': len(specs),
                    'target_activity': 'exact', 'four_power_gates': 'exact', 'participation_and_group': 'exact',
                    'financial_review': 'exact', 'public_evaluator': 'exact', 'public_frozen_provider': bool(providers)}
                print(item+' exact '+str(len(row['accounts']))+' saved role paths', flush=True)
        receipt['status'] = 'passed'
    except Exception:
        receipt['status'] = 'failed'
        receipt['failure'] = traceback.format_exc()
        raise
    finally:
        receipt.update(elapsed_seconds=time.perf_counter()-started, runtime=runtime_identity(),
            source_files={str(path.relative_to(ROOT)): file_hash(path) for path in (
                ROOT/'src/quant_research_signals/aer.py', ROOT/'src/quant_research_signals/preparation.py',
                ROOT/'src/quant_research/core/aer_evaluation.py', ROOT/'src/quant_research_signal_runtime/aer_provider.py')})
        write_json(out/'receipt.json', receipt)


class BenchmarkBatch:
    """Engineering binding for the public cohort dispatcher on one frozen AER representative."""
    def __init__(self, manifest, output):
        self.manifest, self.output = manifest, output

    def verify(self):
        from quant_research_signal_runtime.release import verify_release
        verify_release(self.manifest['source_release'], ROOT, required_paths=release_paths(), entry_file=__file__)
        assert runtime_identity() == self.manifest['runtime'], 'benchmark source changed after freeze'
        assert environment_identity() == self.manifest['environment'], 'benchmark environment changed after freeze'

    def root(self, key, spec):
        return self.output/key[1]

    def unit(self, key):
        row = self.manifest['cohorts'][key[1]]
        return row, {role: (provider, row['request'], str(ROOT), role) for role, provider in row['providers'].items()}

    def prepare(self, key, store):
        from quant_research.continuity.provider_campaign import ProviderCampaign
        row = self.manifest['cohorts'][key[1]]
        return ProviderCampaign(row['providers'], row['request'], ROOT,
            evaluation_spec=self.manifest['evaluation_spec'], trial_kind='diagnostic'), None

    def options(self, key, spec):
        return {'engineering_fixture': True, 'comparison_protocol': 'descriptive_comparison_v1'}


def benchmark_freeze(output):
    """Freeze the same two actual annual empty-start cohorts before either timing arm."""
    from quant_research_signal_runtime.release import freeze_release
    source_release = freeze_release(ROOT, release_paths())
    store = CentralStore()
    matrix = json.loads((ROOT/'reports'/RUN/'receipts/economic-matrix.json').read_bytes())
    selected = next(row for row in matrix['rows'] if row['item_id'] == 'AER254-06')
    bundle = json.loads(store.resolve(selected['bundle']['sha256']).read_bytes())
    plan = json.loads(store.resolve(bundle['files']['registered-plan.json']['sha256']).read_bytes())
    mandate = json.loads(store.resolve(MANDATE_SHA).read_bytes())
    config, view = inputs(store, plan, bundle, selected)
    base_config = {key: value for key, value in config.items() if key not in
                   ('kind', 'role', 'risk_returns_ref', 'observed_ref', 'quote_ref', 'shibor_ref')}
    calendar = json.loads(Path(config['calendar_ref']['path']).read_bytes())['rows']
    cohorts = {}
    for year in (2022, 2023):
        dates = sorted(pd.Timestamp(row['cal_date']) for row in calendar if row['is_open'] and
                       pd.Timestamp(row['cal_date']).year == year)
        window = {'start': str(dates[0].date()), 'end': str(dates[-1].date())}
        roles = ('information', 'matched', 'parent', 'fixed', 'five', 'ten')
        specifications = {('candidate' if role == 'information' else 'control:'+role): {
            'definition': plan['experiment'], 'mechanism': 'quant_research_signals.aer.shibor_directional_quadratic_variation',
            'parameters': {'role': role}, 'roles': [role], 'limitations': list(view.limitations),
            'clock': {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
            'preparation': 'quant_research_signals.preparation.aer_research_panels',
            'preparation_parameters': {'execution_codes': config['execution_codes'], 'window': window}} for role in roles}
        cohorts['cash_start_'+str(year)] = {'window': window, 'base_config': base_config,
            'view': {'references': view.references, 'formats': view.values['_input_formats'], 'limitations': list(view.limitations)},
            'specifications': specifications}
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': aer_provider.LANE, 'capability': 'weights',
        'account_model': 'aer_actual_daily_etf', 'initial_cash': 50000., 'concurrency': 2,
        'prepare_seconds': 120, 'task_seconds': 720, 'process_tree_rss_bytes': 4*2**30,
        'max_rows': 200000, 'max_sessions': 2000, 'max_definitions': 10,
        'budget_basis': 'Two actual annual AER254-06 cohorts, 42 accounts per cold arm, ABBA.',
        'stop_rule': '180 seconds per arm, 4GiB, stop on any correctness or input failure.', 'limitations': list(view.limitations)}
    declaration = {'scope': scope, 'cohorts': cohorts, 'source_refs': [aer_provider.reference(store.resolve(MANDATE_SHA))],
                   'source_release': source_release}
    write_json(output/'provider-input.json', declaration)
    providers = aer_provider.freeze_declaration(declaration, workspace=ROOT, destination=output/'frozen')['providers']
    rows = {}
    for name, raw in providers.items():
        roles = {'candidate': raw['candidate'], 'deployed': raw['base'],
                 **{role: provider for role, provider in raw.items() if role.startswith('control:')}}
        current = {**mandate, 'purpose': 'engineering_fixture', 'benchmarks': {'deployed': raw['base']}}
        request = {'lane': aer_provider.LANE, 'execution': current['execution'], 'constraints': current['constraints'],
            'mandate': current, 'window': cohorts[name]['window'], 'experiment': plan['experiment']}
        rows[name] = {'providers': roles, 'request': request}
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = {'schema': 'aer_worker_reuse_benchmark_v1', 'cohorts': rows, 'item_id': 'AER254-06',
        'evaluation_spec': {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'aer_descriptive_v1',
            'gate': {'rule': 'aer_event_activity_v1', 'base': 'deployed', 'control': 'control:matched',
                     'criteria': mandate['criteria'], 'group_contract': group_contract('AER254-06', config['kind'])}},
        'runtime': runtime_identity(), 'environment': environment_identity(), 'commit': commit, 'scope': scope,
        'source_release': source_release,
        'arms': ['A', 'B', 'B', 'A'], 'accounts_per_arm': 42, 'arm_seconds_budget': 180,
        'timing_boundary': 'Fresh interpreter, public dispatch preparation, 42 independent account replays, full audit and NAS readback; source freeze is common.',
        'cold_cache': 'Every arm uses a fresh interpreter and new account/output roots; OS and NAS caches are uncontrolled.'}
    write_json(output/'benchmark.json', manifest)
    return manifest


def benchmark_arm(args):
    from quant_research.adapters import placement
    from quant_research.continuity import cohort_batch
    from quant_research.runner import AccountWorkers, run_campaign
    from quant_research_signal_runtime.observation import observe_process
    manifest = json.loads(Path(args.manifest).read_bytes())
    from quant_research_signal_runtime.release import verify_release
    verify_release(manifest['source_release'], ROOT, required_paths=release_paths(), entry_file=__file__)
    output = Path(args.out).resolve()
    output.relative_to(OUT.resolve())
    assert not output.exists(), 'each performance arm needs a cold output/account root'
    output.mkdir(parents=True)
    binding = BenchmarkBatch(manifest, output)
    placed = placement.apply()
    started = time.perf_counter()
    observation = cohort_batch.dispatch([(manifest['item_id'], name) for name in manifest['cohorts']], {}, binding,
        processes=2, observe=lambda: observe_process(output=output/'observation.json'),
        budget_bytes=4*2**30, workers=AccountWorkers, campaign=run_campaign, reuse_worker=args.benchmark_arm == 'B')
    elapsed = time.perf_counter()-started
    write_json(output/'arm.json', {'arm': args.benchmark_arm, 'seconds': elapsed, 'placement': placed,
        'observation': observation, 'runtime': runtime_identity(), 'within_time_budget': elapsed <= manifest['arm_seconds_budget']})
    assert elapsed <= manifest['arm_seconds_budget'], 'benchmark arm exceeded its frozen time budget'


def benchmark(args):
    from quant_research.adapters.storage import RunStore
    from quant_research_signal_runtime.observation import observe_process
    import numpy as np
    output = Path(args.out).resolve()
    output.relative_to(OUT.resolve())
    output.mkdir(parents=True, exist_ok=False)
    manifest = benchmark_freeze(output)
    receipts = []
    with observe_process(output=output/'driver-observation.json') as observation:
        for ordinal, arm in enumerate(manifest['arms']):
            folder = output/(str(ordinal+1)+'-'+arm)
            command = [sys.executable, '-B', str(Path(__file__)), '--manifest', str(output/'benchmark.json'),
                       '--benchmark-arm', arm, '--out', str(folder)]
            started = time.perf_counter()
            with (output/(str(ordinal+1)+'-'+arm+'.stdout.txt')).open('w', encoding='utf8') as stdout, \
                 (output/(str(ordinal+1)+'-'+arm+'.stderr.txt')).open('w', encoding='utf8') as stderr:
                result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            elapsed = time.perf_counter()-started
            receipts.append({'arm': arm, 'returncode': result.returncode, 'root': str(folder), 'seconds': elapsed})
            write_json(output/'attempts.json', receipts)
            assert result.returncode == 0, 'performance arm failed; stdout/stderr and original output retained'
            assert elapsed <= manifest['arm_seconds_budget'], 'fresh-process arm exceeded its frozen time budget'
    assert not observation['observation_errors'] and observation['peak_process_tree_rss_bytes'] <= 4*2**30
    comparisons = []
    first = Path(receipts[0]['root'])
    for attempt in receipts[1:]:
        current = Path(attempt['root'])
        count = 0
        for cohort in manifest['cohorts']:
            left, right = (root/cohort/aer_provider.LANE for root in (first, current))
            a = json.loads((left/'items/AER254-06/result.json').read_bytes())
            b = json.loads((right/'items/AER254-06/result.json').read_bytes())
            for role, ref in a['accounts'].items():
                assert ref['identity'] == b['accounts'][role]['identity'] and ref['audit'] == b['accounts'][role]['audit']
                old, _ = RunStore(left.parent/'_accounts').load_account(ref['account_id'], ref['identity'], required=True)
                new, _ = RunStore(right.parent/'_accounts').load_account(b['accounts'][role]['account_id'], ref['identity'], required=True)
                assert set(old) == set(new) == set(aer_provider.ACCOUNT_TABLES)
                for table in old:
                    pd.testing.assert_frame_equal(old[table], new[table], check_exact=True)
                count += 1
            for field in ('judgment', 'target_activity', 'gates', 'development_metrics', 'comparisons',
                          'development_review', 'required_sleeve_participation', 'required_sleeve_feasibility', 'qualification'):
                assert a[field] == b[field], 'benchmark evaluation differs at '+field
        comparisons.append({'root': str(current), 'exact_accounts': count})
    times = {arm: [row['seconds'] for row in receipts if row['arm'] == arm]
             for arm in ('A', 'B')}
    memory = {arm: [json.loads((Path(row['root'])/'arm.json').read_bytes())['observation']['peak_process_tree_rss_bytes']
                    for row in receipts if row['arm'] == arm] for arm in ('A', 'B')}
    ratio = float(np.median(times['B'])/np.median(times['A']))
    memory_ratio = float(np.median(memory['B'])/np.median(memory['A']))
    write_json(output/'comparison.json', {'schema': manifest['schema'], 'accounts_per_arm': 42, 'arms': receipts,
        'comparisons': comparisons, 'seconds': times, 'median_B_over_A': ratio,
        'paired_B_over_A': [times['B'][0]/times['A'][0], times['B'][1]/times['A'][1]],
        'peak_process_tree_rss_bytes': memory, 'median_RSS_B_over_A': memory_ratio, 'B8_passed': memory_ratio <= 1.1,
        'B3_passed': ratio <= .8, 'other_supported_load_limit_passed': ratio <= 1.1,
        'adopt_reuse_worker': ratio <= .8 and memory_ratio <= 1.1, 'observation': observation})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--providers', action='store_true')
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--benchmark-arm', choices=('A', 'B'))
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args()
    if args.benchmark_arm:
        benchmark_arm(args)
    elif args.benchmark:
        benchmark(args)
    else:
        check(args)
