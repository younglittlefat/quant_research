"""AER254 saved evidence against public AER signals, providers and development evaluation.

Run explicitly with --out on the isolated NAS engineering root. No central state is
changed. The default performs no account replay and never executes historical tools.
"""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, json_value, write_json
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import variants
from quant_research.continuity.implementation import prepare_check
from quant_research.core import aer_evaluation
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import adapter, aer_provider
from quant_research_signals import aer, model, preparation


ROOT = Path(__file__).resolve().parents[2]
RUN = 'research-8108679ba1d1423588d60e3fd07cc80d'
OUT = Path(r'\\FNOS\backtesting_archive\quant_research\tests\three-lane-readiness-20261111\aer')
ENGINEERING_ROOT = Path('//FNOS/backtesting_archive/quant_research/tests')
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


def replay_saved(campaign, *, row, plan, original_tables, original_identities, original_result,
                 original_audits, original_config, original_metrics, original_comparisons, output, account_cache=None):
    """Replay a fixed original-role manifest, comparing every original ledger column exactly.

    The current account identity binds the current runtime. The old account's item_id
    is mapped explicitly to its corresponding new account_id, and every other table
    value, dtype, order and missing value remains under the exact comparison.
    """
    from quant_research.adapters import placement
    from quant_research.adapters.storage import RunStore
    from quant_research.runner import account_identity, computation_identity, run_campaign
    from quant_research_signal_runtime.observation import observe_process
    assert row['item_id'] == 'AER254-06' and len(row['accounts']) == 21
    assert len(campaign.account_jobs) == 21 and len(campaign.evaluation_sessions) == 609
    placed = placement.apply()
    root = output/'native-replay'
    started = time.perf_counter()
    result = None
    receipt = {'status': 'running', 'selected_item': row['item_id'], 'role_paths': len(row['accounts']),
        'initial_cash': 50000., 'window': plan['window'], 'sessions': len(campaign.evaluation_sessions),
        'scope': 'Original full609-session window, independently empty-started roles and original three execution scenarios.',
        'item_id_mapping': {}, 'identity_migration': {}, 'table_checks': {}, 'placement': placed}
    try:
        if account_cache is not None:
            shared = RunStore(account_cache)
            for _, role, cost, delay, withdrawal in campaign.account_jobs:
                source = campaign.prepared[role]
                identity = account_identity(source['adapter'], source['targets'], source['details'],
                    cost=cost, delay=delay, withdrawal=withdrawal)
                shared.load_account(canonical_hash(identity), identity, required=True)
        with observe_process(output=output/'replay-observation.json') as observation:
            results = run_campaign(campaign, root, engineering_fixture=True,
                comparison_protocol=plan['comparison_protocol'], account_processes=2, account_cache=account_cache)
        assert len(results) == 1
        result = results[0]
        assert not observation['observation_errors'], 'native replay resource observation failed'
        assert observation['peak_process_tree_rss_bytes'] <= 4*2**30, 'native replay exceeded the frozen4GiB budget'
        cache = RunStore(root/'_accounts')
        role_names = {role: 'candidate' if role == 'information' else 'deployed' if role == 'deployed' else 'control:'+role
                      for role in dict.fromkeys(key.rsplit(':', 1)[0] for key in row['accounts'])}
        expected_paths = {role_names[key.rsplit(':', 1)[0]]+':'+key.rsplit(':', 1)[1] for key in row['accounts']}
        assert set(result['accounts']) == expected_paths
        exact_fields = ('cost', 'decision_dates', 'delay', 'engine', 'fire', 'formation_receipt',
                        'implementation_check', 'initial_cash', 'targets', 'withdrawal')
        for path, saved in row['accounts'].items():
            role, variant = path.rsplit(':', 1)
            current_path = role_names[role]+':'+variant
            ref = result['accounts'][current_path]
            assert ref['reused'] == (account_cache is not None), 'native account reuse differs from the requested scope'
            current, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
            assert canonical_hash(original_identities[path]) == saved['account_id']
            assert canonical_hash(ref['identity']) == ref['account_id']
            for field in exact_fields:
                assert (field in ref['identity']) == (field in original_identities[path]), field+' presence'
                if field in ref['identity']:
                    assert canonical_hash(json_value(ref['identity'][field])) == canonical_hash(original_identities[path][field]), field
            expected_code = computation_identity(campaign.role_adapters[role_names[role]])
            assert ref['identity']['computation_files'] == expected_code
            old_refs = {key: original_config[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}
            packet_path = Path(campaign.providers[role_names[role]]['config']['packet_ref']['path'])
            packet = json.loads(packet_path.read_bytes())
            frozen_config = packet['cohorts']['development']['base_config']
            new_refs = {key: frozen_config[key] for key in old_refs}
            assert {key: value['sha256'] for key, value in old_refs.items()} == {
                key: value['sha256'] for key, value in new_refs.items()}
            assert original_identities[path]['sources']['daily_signal_inputs'] == canonical_hash(old_refs)
            assert ref['identity']['sources']['daily_signal_inputs'] == canonical_hash(new_refs)
            assert original_identities[path]['sources']['etf'] == ref['identity']['sources']['etf']
            receipt['identity_migration'][path] = {'old': original_identities[path], 'new': ref['identity'],
                'exact_fields': list(exact_fields), 'input_refs_sha256_equivalent': True,
                'original_source_refs': old_refs, 'current_source_refs': new_refs,
                'computation_files': 'Original full runtime identity -> current actual engine dependency closure.'}
            receipt['item_id_mapping'][path] = {'original': saved['account_id'], 'current': ref['account_id']}
            assert set(current) == set(original_tables[path]) == set(aer_provider.ACCOUNT_TABLES)
            for table, actual in current.items():
                expected = original_tables[path][table].copy()
                if 'item_id' in expected:
                    assert expected.item_id.eq(saved['account_id']).all()
                    assert actual.item_id.eq(ref['account_id']).all()
                    expected['item_id'] = ref['account_id']
                pd.testing.assert_frame_equal(actual, expected, check_exact=True)
            assert json_value(ref['audit']) == original_audits[path], 'saved native audit differs at '+path
            receipt['table_checks'][path] = {'tables': list(aer_provider.ACCOUNT_TABLES), 'exact': True,
                'audit_exact': True, 'item_id_only_rebound': True}
        assert result['judgment'] == original_result['status']
        assert result['full_candidate_replay_allowed'] == original_result['full_candidate_replay_allowed']
        assert result['descriptive_comparison_complete'] == original_result['descriptive_comparison_complete']
        for role in ('deployed', 'matched'):
            assert json_value(result['target_activity'][role_names[role]]) == original_result['target_activity'][role]
            for variant in ('normal', 'cost'):
                assert json_value(result['gates'][role_names[role]+':'+variant]) == original_result['gates'][role+':'+variant]
        for key, expected in original_metrics.items():
            role, variant = key.rsplit(':', 1)
            assert json_value(result['development_metrics'][role_names[role]+':'+variant]) == expected
        for key, expected in original_comparisons.items():
            role, variant = key.rsplit(':', 1)
            assert json_value(result['comparisons'][role_names[role]+':'+variant]) == expected
        old_public_tables = {role_names[key.rsplit(':', 1)[0]]+':'+key.rsplit(':', 1)[1]: tables
                             for key, tables in original_tables.items()}
        gate = campaign.evaluation_spec['gate']
        expected = aer_evaluation.aer_descriptive_v1(old_public_tables, prepared=campaign.prepared,
            mandate=campaign.request['mandate'], variants=campaign.variants, control=gate['control'],
            base=gate['base'], comparison_protocol=plan['comparison_protocol'], group_contract=gate['group_contract'],
            identities={path: ref['identity'] for path, ref in result['accounts'].items()})
        for field in expected:
            assert json_value(result[field]) == json_value(expected[field]), 'native evaluator differs at '+field
        receipt.update(status='passed', exact_role_paths=len(receipt['table_checks']),
            native_evaluation='exact', observation=observation,
            identity_scope='Ten financial identity fields exact. Source ref path/bytes metadata and actual code closure migrations recorded in full.',
            review_identity_scope='Account-summary identity hashes use the independently verified current identities on both original and replayed ledgers.')
    except Exception:
        receipt.update(status='failed', failure=traceback.format_exc(),
                       completed_account_paths=list(result['accounts']) if result is not None else [])
        raise
    finally:
        receipt['elapsed_seconds'] = time.perf_counter()-started
        receipt['completed_account_paths'] = list(result['accounts']) if result is not None else []
        receipt['account_cache'] = str(account_cache) if account_cache is not None else None
        receipt['new_accounts'] = sum(not ref['reused'] for ref in result['accounts'].values()) if result is not None else None
        receipt['reused_accounts'] = sum(ref['reused'] for ref in result['accounts'].values()) if result is not None else None
        write_json(output/'replay-comparison.json', receipt)
    return receipt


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
    selected = [row for row in matrix['rows'] if not args.replay_saved_item or row['item_id'] == args.replay_saved_item]
    receipt['selected_manifest'] = {row['item_id']: row['accounts'] for row in selected}
    receipt['selected_role_paths'] = sum(len(row['accounts']) for row in selected)
    receipt['selection'] = 'Original 21-path full-window representative' if args.replay_saved_item else 'All original 102 saved paths'
    write_json(out/'selected-manifest.json', receipt['selected_manifest'])
    mandate = json.loads(store.resolve(MANDATE_SHA).read_bytes())
    request_base = {'workspace': str(ROOT), 'lane': aer_provider.LANE, 'execution': mandate['execution'],
                    'constraints': mandate['constraints']}
    try:
        with store.batch_connections():
            for row in selected:
                item = row['item_id']
                bundle = json.loads(store.resolve(row['bundle']['sha256']).read_bytes())
                plan = json.loads(store.resolve(bundle['files']['registered-plan.json']['sha256']).read_bytes())
                saved_result = json.loads(store.resolve(bundle['files']['result.json']['sha256']).read_bytes())
                config, view = inputs(store, plan, bundle, row)
                kind = config['kind']
                function = getattr(aer, kind)
                params = {'execution_codes': config['execution_codes'], 'window': plan['window']}
                values = preparation.aer_research_panels(view.values, **params)
                specs, outputs, identity_rows, audit_rows = {}, {}, {}, {}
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
                    audit_rows[path] = manifest['audit']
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
                if args.replay_saved_item == item:
                    receipt['account_replays'] = None
                    replay = replay_saved(campaign, row=row, plan=plan, original_tables=tables,
                        original_identities=identity_rows, original_result=saved_result, original_audits=audit_rows,
                        original_config=plan['candidate']['config'], output=out/item,
                        account_cache=args.account_cache,
                        original_metrics=json.loads(store.resolve(bundle['files']['development-metrics.json']['sha256']).read_bytes()),
                        original_comparisons=json.loads(store.resolve(bundle['files']['comparisons.json']['sha256']).read_bytes()))
                    receipt['account_replays'] = replay['new_accounts']
                    receipt['reused_accounts'] = replay['reused_accounts']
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


def native_base(out, manifest_path, *, resume=False):
    """True native Base on the existing verified September 30 execution market.

    Freeze all seven annual windows and the continuous window; replay 2020 and
    continuous in each original scenario. The other six windows are prepared,
    not falsely counted as newly replayed. No candidate or central task is run.
    """
    from copy import deepcopy
    from quant_research.adapters.storage import RunStore, read_json
    from quant_research.continuity.execution import prepare
    from quant_research.runner import account_identity, execute_account
    from quant_research_signal_runtime import aer_deployed
    from quant_research_signal_runtime.observation import observe_process

    out = out.resolve()
    out.relative_to(Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-native-base-20261113/aer').resolve())
    original = Path('//FNOS/backtesting_archive/quant_research/research/research-selected-history-aer-20261112/inputs')
    declaration_path = out/'declaration.json'
    manifest_ref = aer_provider.reference(manifest_path)
    native = aer_deployed.load_base(manifest_ref, workspace=ROOT)
    current_code = {name: file_hash(ROOT/'src'/name) for name in native['code_files']}
    assert current_code == native['code_files']
    if not (out/'providers.json').exists():
        assert not resume and not out.exists()
        out.mkdir(parents=True)
        old = read_json(original/'batch-corrected-declaration.json')['items']['AER245-05']['provider_input']
        template = old['cohorts']['continuous']
        sessions = pd.DatetimeIndex(aer_deployed._c889_sessions(native['calendar_ref'], '2026-09-30', ROOT))
        windows = {f'cash_start_{year}': sessions[sessions.year == year] for year in range(2020, 2027)}
        windows['continuous'] = sessions
        config = {key: deepcopy(old[key]) for key in ('scope', 'source_refs')}
        config['scope'].update(process_tree_rss_bytes=8*2**30, concurrency=1,
            budget_basis='Authorized 8 GiB serial engineering Base; frozen original execution market ends September 30.')
        config['source_refs'].append(manifest_ref)
        config['cohorts'] = {}
        for name, days in windows.items():
            row = deepcopy(template)
            row.pop('account_schema', None)
            row['base_config'].pop('finite_c889_representation', None)
            row['native_base_ref'] = manifest_ref
            row['window'] = {'start': str(days.min().date()), 'end': str(days.max().date())}
            row['view']['references'].pop('base')
            row['view']['formats'].pop('base')
            for spec in row['specifications'].values():
                spec['preparation_parameters']['window'] = row['window']
            config['cohorts'][name] = row
        write_json(declaration_path, config)
        with observe_process() as resources:
            frozen = aer_provider.freeze_declaration(config, workspace=ROOT, destination=out/'provider')
        write_json(out/'freeze-resources.json', resources)
        assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes'] <= 8*2**30
        write_json(out/'providers.json', frozen)
        request = read_json(original/'batch-corrected-base-request.json')
        request['mandate']['purpose'] = 'engineering_fixture'
        request['implementation_checks'] = False
        request['runtime'] = runtime_identity()
        write_json(out/'request.json', request)
    config, frozen = read_json(declaration_path), read_json(out/'providers.json')
    for roles in frozen['providers'].values():
        for name, digest in native['code_files'].items():
            assert roles['base']['dependency_modules'][name[:-3].replace('/', '.')]['sha256'] == digest
    request_template = read_json(out/'request.json')
    old_config = read_json(original/'batch-corrected-declaration.json')['items']['AER245-05']['provider_input']['cohorts']['continuous']['base_config']
    from quant_research.lanes import aer_actual
    expected, _ = aer_actual.load_prefixes(old_config, ROOT)
    expected = expected.reindex(columns=old_config['execution_codes'], fill_value=0.).rename_axis(None)
    cache, rows, preparations = RunStore(out/'accounts'), {}, {}
    selected = ('cash_start_2020', 'continuous') if resume else tuple(config['cohorts'])
    for name in selected:
        row = config['cohorts'][name]
        request = {**request_template, 'window': row['window'],
                   'experiment': row['specifications']['candidate']['definition']}
        with observe_process() as observed:
            prepared = prepare(frozen['providers'][name]['base'], request, ROOT, role='deployed')
        assert not observed['observation_errors'] and observed['peak_process_tree_rss_bytes'] <= 8*2**30
        pd.testing.assert_frame_equal(prepared['targets'], expected.loc[row['window']['start']:row['window']['end']],
                                      check_exact=True)
        preparations[name] = {'resources': observed, 'sessions': len(prepared['sessions']),
            'targets_exact': True, 'source_preflight': prepared['source_preflight']}
        if name == 'cash_start_2024' and not resume:
            with observe_process() as candidate_observed:
                candidate = prepare(frozen['providers'][name]['candidate'], request, ROOT, role='candidate')
            assert not candidate_observed['observation_errors'] and candidate_observed['peak_process_tree_rss_bytes'] <= 8*2**30
            assert candidate['targets'].index.equals(prepared['targets'].index)
            preparations[name]['existing_candidate_prepare'] = {
                'resources': candidate_observed, 'sessions': len(candidate['sessions']),
                'scope': 'Existing AER245-05 signal preparation uses the native Base; no candidate account or new research.'}
        write_json(out/('resume-preparations.json' if resume else 'preparations.json'), preparations)
        if name not in ('cash_start_2020', 'continuous'):
            continue
        engine, targets, details = prepared['adapter'], prepared['targets'], prepared['details']
        if resume:
            def forbidden(*args, **kwargs):
                raise AssertionError('native AER successful accounts must not replay on resume')
            engine.replay = forbidden
        for variant, (cost, delay) in variants(request['execution']).items():
            identity = account_identity(engine, targets, details, cost=cost, delay=delay, withdrawal=False)
            with observe_process() as measured:
                _, account = execute_account(engine, cache, cache, canonical_hash(identity), identity,
                    targets, details, cost=cost, delay=delay, withdrawal=False)
            assert account['audit']['status'] == 'passed'
            tables, _ = cache.load_account(account['account_id'], identity, required=True)
            assert set(tables) == set(aer_provider.ACCOUNT_TABLES)
            assert not measured['observation_errors'] and measured['peak_process_tree_rss_bytes'] <= 8*2**30
            if resume:
                assert account['reused']
            rows[name+'/'+variant] = {'account': account, 'resources': measured}
            write_json(out/('resume.json' if resume else 'accounts.json'), rows)
            print(json.dumps({'cohort': name, 'variant': variant, 'reused': account['reused'],
                              'seconds': measured['wall_seconds']}), flush=True)
    assert current_code == {name: file_hash(ROOT/'src'/name) for name in current_code}
    result = {'status': 'passed', 'prepared_cohorts': len(preparations), 'account_paths': len(rows),
              'resume': resume, 'native_base_ref': manifest_ref, 'runtime': runtime_identity(),
              'scope': 'Actual native Base, old verified execution market through September30; no new candidate or latest-market admission.'}
    write_json(out/('resume-summary.json' if resume else 'summary.json'), result)
    return result


def representative_only(out, input_path):
    """One explicit current-source Base through the existing strict seven-step API.

    Inputs name a single cohort and a real saved reference. A source-transition
    mismatch remains a failure; this entry cannot omit receipt columns or turn
    a candidate into an admitted reference. New output roots replay independently.
    """
    from copy import deepcopy
    from quant_research.adapters.storage import RunStore, read_json
    from quant_research.continuity.contracts import require, verify_ref
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.representative import validate_delivery
    from quant_research_signal_runtime.release import freeze_release

    out = out.resolve()
    out.relative_to(ENGINEERING_ROOT.resolve())
    spec = read_json(input_path)
    require(set(spec) == {'declaration_ref', 'request_ref', 'reference_ref', 'cohort'},
            'representative input needs three explicit references and one cohort')
    declaration = read_json(verify_ref(spec['declaration_ref'], ROOT))
    request = deepcopy(read_json(verify_ref(spec['request_ref'], ROOT)))
    reference = read_json(verify_ref(spec['reference_ref'], ROOT))
    require(request.get('mandate', {}).get('purpose') == 'engineering_fixture'
            and request['lane'] == aer_provider.LANE,
            'standalone representative requires the AER engineering purpose')
    require(set(declaration['cohorts']) == {spec['cohort']}, 'standalone representative needs one cohort')
    cohort = declaration['cohorts'][spec['cohort']]
    previous = reference['reference_account']
    require(request['window'] == cohort['window'] == previous['identity']['account_window']
            and request['execution']['initial_cash'] == previous['identity']['initial_cash']
            and request['execution'].get('initial_positions', {}) == {},
            'representative reference cohort, capital or empty start differs')
    current_runtime = runtime_identity()
    require(request.get('runtime') in (None, current_runtime), 'representative request runtime is stale')
    request['runtime'] = current_runtime
    output = RunStore(out)
    output.freeze('input.json', spec)
    output.freeze('request.json', request)
    if (out/'providers.json').exists():
        frozen = read_json(out/'providers.json')
    else:
        declaration = {**declaration, 'source_release': freeze_release(ROOT, release_paths())}
        output.freeze('declaration.json', declaration)
        frozen = aer_provider.freeze_declaration(declaration, workspace=ROOT, destination=out/'provider')
        output.freeze('providers.json', frozen)
    provider = frozen['providers'][spec['cohort']]['base']
    require(provider['entrypoint']['sha256'] == file_hash(aer_provider.__file__),
            'representative frozen provider differs from current source')
    output.freeze('base-provider.json', provider)
    bindings = {'runtime': current_runtime, 'provider_ref': aer_provider.reference(out/'base-provider.json'),
        'request_ref': aer_provider.reference(out/'request.json'), 'input_ref': aer_provider.reference(out/'input.json'),
        'scope': 'One explicitly declared historical Base account; source-transition differences remain exact failures.'}
    receipt = validate_delivery(lambda: prepare(provider, request, ROOT, role='deployed'),
        root=out/'delivery', reference_root=reference['reference_root'], reference_account=previous,
        cost=request['execution']['cost_multiple'], delay=request['execution']['delay_sessions'],
        store=CentralStore(), bindings=bindings,
        computation_files={**current_runtime, 'provider': canonical_hash(provider)})
    return {'status': 'passed', 'representative_ref': receipt,
            'providers_ref': aer_provider.reference(out/'providers.json')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--providers', action='store_true')
    parser.add_argument('--replay-saved-item', choices=('AER254-06',))
    parser.add_argument('--account-cache', type=Path)
    parser.add_argument('--native-base', type=Path, help='Completed native Base manifest; uses current-task isolated output root')
    parser.add_argument('--resume-native', action='store_true')
    parser.add_argument('--representative-input', type=Path,
                        help='Explicit single-cohort current-source Base, request and saved-reference JSON refs')
    args = parser.parse_args()
    if args.resume_native and not args.native_base:
        parser.error('--resume-native requires --native-base')
    if args.account_cache and not args.replay_saved_item:
        parser.error('--account-cache requires --replay-saved-item')
    args.providers = args.providers or bool(args.replay_saved_item)
    if args.representative_input:
        if args.native_base or args.providers or args.resume_native or args.account_cache:
            parser.error('--representative-input cannot be combined with another execution mode')
        print(json.dumps(representative_only(args.out, args.representative_input)))
    elif args.native_base:
        print(json.dumps(native_base(args.out, args.native_base, resume=args.resume_native)))
    else:
        check(args)
