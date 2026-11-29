from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
import pandas as pd
import pytest

from ops.backtest_service.supersede import identity, project_head, result_wrapper
from quant_research.continuity.campaign_delivery import final_result
from quant_research.core.evaluation import paired_metrics
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import (
    ATTESTATION_SCHEMA, PLAN_SCHEMA, canonical_bytes, plan_filename, sign_manifest,
)
from quant_research_backtest_service.qualification import historical_qualification
from quant_research_observatory.app import DashboardService, create_app
from quant_research_observatory.data import ObservatoryData, project_index
from quant_research_signal_runtime import reporting, workflow
from test_backtest_service import ArchiveFixture


LANE = 'bank_fire_cashflow'
RUN = 'a' * 32
COHORT = 'cash_start_2020'
DATES = ['2020-01-02', '2020-01-03']
WINDOW = dict(zip(('start', 'end'), DATES))


@pytest.fixture
def replacement(tmp_path, monkeypatch):
    store = ArchiveFixture(tmp_path / 'archive')
    store.archive_root.mkdir()

    def save(name, value):
        path = tmp_path / name
        path.write_bytes(canonical_bytes(value))
        evidence = store.stage_object(path)
        store.register_objects([evidence])
        return {'path': str(path), 'sha256': evidence['sha256'], 'bytes': evidence['byte_size']}

    frozen_plan = {'lane': LANE, 'initial_cash': 1_000_000,
                   'account_jobs': [['candidate', 'candidate', 1, 1, False], ['control', 'control', 1, 1, False]],
                   'delivery_contract': {'sessions': DATES, 'required_tables': ['daily_equity']}}
    plan_ref = save('original-plan.json', frozen_plan)
    plan_id = canonical_hash(frozen_plan)
    identity_base = {'engine': 'SignalFire', 'account_window': WINDOW, 'initial_cash': 1_000_000,
                     'cost': 1, 'delay': 1, 'withdrawal': False, 'sources': {'market': '7' * 64}}
    matrix, old, fresh, daily = [], {}, {}, {}
    bundle_root = tmp_path / 'new-accounts'
    audit = {'status': 'passed'}
    for name, return_ in (('candidate', .04), ('control', -.01), ('base:candidate', .02)):
        old_identity = {**identity_base, 'target': name}
        old_account_id = canonical_hash(old_identity)
        new_identity = {**old_identity, 'replay': 'service'}
        new_account_id = canonical_hash(new_identity)
        stem = f'accounts/{new_account_id}/'
        folder = bundle_root / stem
        folder.mkdir(parents=True)
        frame = pd.DataFrame({'trade_date': DATES, 'daily_return': [0., return_], 'nav': [1e6, 1e6 * (1 + return_)]})
        daily[name] = frame.set_index('trade_date').daily_return
        table_path = folder / 'daily_equity.parquet'
        frame.to_parquet(table_path, index=False)
        table = {'file': 'daily_equity.parquet', 'rows': len(frame), 'columns': list(frame.columns),
                 'sha256': identity(table_path.read_bytes())['sha256']}
        tables = {'daily_equity': table}
        old_manifest = save(f'original-{name.replace(":", "-")}-manifest.json',
                            {'identity': old_identity, 'audit': audit, 'tables': tables})
        old[name] = {'identity': old_identity, 'audit': audit, 'account_id': old_account_id,
                     'manifest_sha256': old_manifest['sha256']}
        report_name = f'verification-{old_account_id}.json'
        (folder / 'manifest.json').write_bytes(canonical_bytes({'identity': new_identity, 'audit': audit, 'tables': tables}))
        (folder / report_name).write_bytes(canonical_bytes({
            'original_account_id': old_account_id, 'original_manifest_sha256': old_manifest['sha256'],
            'new_account_id': new_account_id, 'independent_audit': audit,
            'exact_table_comparison': {'status': 'passed', 'tables': len(tables), 'identity_columns_mapped': 0}}))
        fresh[name] = {'id': new_account_id, 'evidence': [stem + p for p in ('manifest.json', report_name, table['file'])]}
        matrix.append({'role': ('base:candidate' if name.startswith('base:') else name), 'cohort': COHORT,
                       'scenario': 'normal'})

    old_result = {'status': 'completed', 'item_id': 'fixture', 'delivery_comparison_id': 'comparison-fixture',
                  'plan_id': plan_id, 'accounts': {role: old[role] for role in ('candidate', 'control')},
                  'base_accounts': {'base:candidate': old['base:candidate']},
                  'qualification': {'eligible': False}, 'account_metrics': {'candidate': {'annual_return': .11}}}
    result_ref = save('original-result.json', old_result)
    workload_ref = save('original-workload.json', {'plan_id': plan_id, 'item_id': 'fixture',
                                                  'native_accounts': old_result['accounts'],
                                                  'base_accounts': old_result['base_accounts']})
    spec = {'kind': 'campaign', 'comparison_id': 'comparison-fixture', 'item_id': 'fixture', 'candidate_id': 'c' * 64,
            'plan_ref': plan_ref, 'workload_ref': workload_ref, 'result_path': result_ref['path'],
            'account_root': str(tmp_path / 'removed-original-accounts'), 'provider_id': '8' * 64,
            'campaign_id': plan_id, 'accounts': old, 'candidate_role': 'candidate',
            'window': WINDOW, 'sessions': DATES, 'initial_cash': 1_000_000}
    comparisons = {role: paired_metrics(daily['candidate'], daily[role]) for role in ('control', 'base:candidate')}
    scopes = {name: {**WINDOW, 'sessions': len(DATES), 'initial_cash': spec['initial_cash']} for name in comparisons}
    review_ref = save('original-economic-review.json', {'complete': True, 'comparison_id': spec['comparison_id'],
                      'comparison_sha256': canonical_hash(spec), 'comparisons': comparisons, 'cohorts': scopes})
    body = {'lane': LANE, 'run_id': 'original-task', 'comparisons': [spec], 'scope': 'historical_supplement',
            'status': 'closed', 'period_plan_ref': plan_ref,
            'period_windows': [{'cohort': COHORT, **WINDOW}], 'mandate_sha256': '4' * 64,
            'flow_identity': {name: '9' * 64 for name in ('runner.py', 'continuity/session.py', 'adapters/storage.py')},
            'deliveries': [{'comparison_id': spec['comparison_id'], 'item_id': spec['comparison_id'],
                            'status': 'completed', 'result_ref': result_ref, 'economic_review_ref': review_ref}]}
    approved = dict(schema=PLAN_SCHEMA, trial_id=spec['comparison_id'], task_id=body['run_id'], lane=LANE,
                    definition_sha256=spec['candidate_id'], plan_revision=plan_ref['sha256'], build_sha256='b' * 64,
                    principals=['research'], runner='historical', disclosure='owner', accounts=matrix,
                    execution={'comparison_id': spec['comparison_id'], 'run_id': body['run_id'], 'cohort': COHORT,
                               'plan_ref': plan_ref, 'workload_ref': workload_ref, 'workspace': str(tmp_path),
                               'result_ref': result_ref, 'economic_review_ref': review_ref})
    signer = Ed25519PrivateKey.generate()
    trust_dir = tmp_path / 'QuantResearch/BacktestEngineering/releases/census-fixture'
    (trust_dir / 'plans').mkdir(parents=True)
    config = {'environment': 'engineering', 'store_prefix': 'qr_bt_eng_',
              'build_sha256': approved['build_sha256'], 'key_id': 'fixture-key',
              'public_key_hex': signer.public_key().public_bytes_raw().hex()}
    (trust_dir / 'installation.json').write_bytes(canonical_bytes(config))
    (trust_dir / 'plans' / plan_filename(approved['trial_id'], approved['definition_sha256'])).write_bytes(canonical_bytes(approved))
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))

    bundle = store.freeze_tree(bundle_root)
    files = json.loads(Path(bundle['path']).read_bytes())['files']
    paths = store.resolve_many({row['sha256'] for row in files.values()})
    qualification = historical_qualification(frozen_plan, list(old.values()))
    evaluation = {'comparisons': comparisons, 'cohorts': scopes, 'original_review_sha256': review_ref['sha256'],
                  'qualification': qualification}
    manifest = {'schema': ATTESTATION_SCHEMA, 'environment': 'engineering', 'key_id': config['key_id'],
                'audit_version': 'historical_exact_native_v1', 'run_id': RUN, 'trial_id': approved['trial_id'],
                'lane': LANE, 'task_id': body['run_id'], 'plan_sha256': canonical_hash(approved),
                'attested_at': '2026-11-28T03:00:00Z',
                **{key: approved[key] for key in ('definition_sha256', 'build_sha256', 'plan_revision')},
                'evaluation': evaluation, 'artifact_ref': identity(Path(bundle['path']).read_bytes()),
                'accounts': [{**role, 'computation_id': fresh[role['role']]['id'],
                              'evidence': [{'path': name, 'sha256': files[name]['sha256'], 'bytes': files[name]['byte_size']}
                                           for name in fresh[role['role']]['evidence']]} for role in matrix]}

    def adopt(*, mutation=None, old_wire=False, bad_signature=False):
        claims = deepcopy(manifest)
        if old_wire:
            del claims['evaluation']['qualification']
        envelope = sign_manifest(claims, signer)
        if bad_signature:
            envelope['signature'] = '0' * 128
        wrapper = result_wrapper(store, body, spec, body['deliveries'], approved, claims, files, paths, envelope)
        if mutation:
            mutation(wrapper)
        save('approved.json', approved)
        save('wire.json', envelope)
        ref = save('adopted-result.json', wrapper)
        active = project_head(body, 'original-revision', [(spec['comparison_id'], wrapper, ref)])
        return active, wrapper, ref

    def snapshot(active):
        task = {**active, 'record_key': 'fire/task'}
        row = {**spec, **WINDOW, 'record_key': task['record_key']}
        rows = [{**row, 'record_key': task['record_key']} for row in active['deliveries']]
        index = project_index([task], [row], rows, [])
        return {**index, 'source': {}, 'generated_at': '2026-11-28', 'source_revision': 'fixture',
                'stale': False}

    return SimpleNamespace(store=store, adopt=adopt, body=body, spec=spec, snapshot=snapshot, fresh=fresh,
                           workspace=tmp_path, trust_dir=trust_dir)


@pytest.mark.parametrize('old_wire', [False, True])
def test_current_dashboard_reads_signed_account_ids_and_nav_after_original_path_removed(replacement, old_wire):
    active, wrapper, ref = replacement.adopt(old_wire=old_wire)
    spec = replacement.spec
    assert active['comparisons'] == replacement.body['comparisons'] == [spec]
    assert 'account_metrics' not in wrapper
    assert wrapper['accounts']['candidate']['account_id'] == replacement.fresh['candidate']['id']
    Path(spec['result_path']).unlink()
    Path(ref['path']).unlink()
    reader = ObservatoryData(store=replacement.store)
    service = DashboardService(reader=reader, live_loader=lambda: {'strategies': []})
    service._snapshot = replacement.snapshot(active)
    with TestClient(create_app(service, start=False)) as client:
        response = client.get(f'/api/strategies/{LANE}/{spec["candidate_id"]}', params={'cohort': COHORT})
    assert response.status_code == 200
    body = response.json()
    assert body['selected']['service_result']['run_id'] == RUN
    assert body['selected']['metrics_source'] == ref
    assert body['metrics']['annual_return'] == pytest.approx(1.04 ** 126 - 1)
    assert body['base_metrics']['annual_return'] == pytest.approx(1.02 ** 126 - 1)
    assert body['selected']['qualification']['production_adoption_certified'] is False
    assert any('已签发的工程复测' in row for row in body['limitations'])
    assert body['selected']['service_result']['qualification_source'] == (
        'verified_original_manifests' if old_wire else 'signed_manifest')
    assert body['selected']['comparison_base_account_id'] == spec['accounts']['base:candidate']['account_id']
    assert body['account_refs']['strategy']['account_id'] == replacement.fresh['candidate']['id']
    assert body['account_refs']['base']['account_id'] == replacement.fresh['base:candidate']['id']
    for role in ('strategy', 'base'):
        nav_ref = body['account_refs'][role]['nav_ref']
        assert Path(nav_ref['path']) == replacement.store.object_path(nav_ref['sha256'])
    assert [point['strategy'] for point in body['nav']] == pytest.approx([1., 1.04])
    assert [point['base'] for point in body['nav']] == pytest.approx([1., 1.02])
    assert reader._result_projection(replacement.snapshot(replacement.body)['comparisons'][0])['metrics']['annual_return'] == .11
    frozen = final_result(spec, replacement.workspace, result=wrapper, result_ref=ref, session=active,
                          store=replacement.store)
    assert frozen == spec['accounts']


def test_batch_inspection_and_report_follow_current_delivery(replacement, monkeypatch):
    active, _, ref = replacement.adopt()
    spec = replacement.spec
    Path(spec['result_path']).unlink()
    ledger = SimpleNamespace(store=replacement.store, workspace=replacement.workspace)
    monkeypatch.setattr(workflow, 'task', lambda *_: active)
    monkeypatch.setattr(workflow, 'period_windows', lambda *_: ({}, {COHORT: WINDOW}))
    monkeypatch.setattr(workflow, 'period_items', lambda *_: ['fixture'])
    monkeypatch.setattr('quant_research.core.nas_paths.resolved_nas_unc', lambda value: Path(value).resolve())
    report, = workflow.inspect_batch(ledger, run_id=active['run_id'])['rows']
    assert report['result_ref'] == ref
    assert report['account_ids']['candidate'] == replacement.fresh['candidate']['id']
    destination = replacement.store.archive_root / 'quant_research/tests/collection.json'
    workflow.collect_batch(ledger, run_id=active['run_id'], output=destination)
    collected = json.loads(destination.read_bytes())['items']['fixture'][COHORT]
    assert collected['result_ref'] == ref
    assert collected['accounts']['candidate']['account_id'] == replacement.fresh['candidate']['id']
    assert collected['comparisons']['base:candidate']['control']['annual_return'] == pytest.approx(1.02 ** 126 - 1)
    current = reporting.current_comparison(active, spec, ledger.store, cohort=COHORT)
    accounts, books = reporting._replacement_books(current[1])
    assert accounts['candidate']['account_id'] == replacement.fresh['candidate']['id']
    assert books['candidate']['daily_equity'].daily_return.tolist() == [0., .04]


def test_current_consumers_find_the_signatures_review_among_completed_deliveries(replacement):
    active, _, _ = replacement.adopt()
    spec = replacement.spec
    original, = active['deliveries']
    decoy = {**original, 'economic_review_ref': {'sha256': 'f' * 64}}
    active['deliveries'] = [{**decoy, 'item_id': 'first'}, original, {**decoy, 'item_id': 'last'}]
    assert reporting.current_comparison(active, spec, replacement.store, cohort=COHORT)[0]['service_run_id'] == RUN
    reader = ObservatoryData(store=replacement.store)
    row, = replacement.snapshot(active)['comparisons']
    assert reader._result_projection(row)['service_result']['run_id'] == RUN
    original['status'] = 'blocked'
    with pytest.raises(ValueError, match='active_historical_replacement_run_or_review_differs'):
        reporting.current_comparison(active, spec, replacement.store, cohort=COHORT)
    row, = replacement.snapshot(active)['comparisons']
    with pytest.raises(ValueError, match='active_historical_replacement_run_or_review_differs'):
        reader._result_projection(row)


def test_dashboard_does_not_share_a_verified_result_across_task_or_period_scope(replacement):
    active, _, _ = replacement.adopt()
    row, = replacement.snapshot(active)['comparisons']
    reader = ObservatoryData(store=replacement.store)
    assert reader._result_projection(row)['service_result']['run_id'] == RUN
    with pytest.raises(ValueError, match='historical_replacement_original_scope_differs'):
        reader._result_projection({**row, 'run_id': 'wrong-task'})
    with pytest.raises(ValueError, match='cohort differs'):
        reader._result_projection({**row, 'cohort': 'cash_start_2021'})


@pytest.mark.parametrize(('bad', 'error'), [
    ('wrong_run', 'active_historical_replacement_run_or_review_differs'),
    ('role_swap', 'historical_replacement_account_binding_differs'),
    ('old_top_account', 'historical_replacement_projected_account_differs'),
    ('extra_finance', 'invalid_historical_replacement_result_fields'),
    ('bad_signature', 'invalid_attestation_signature'),
    ('missing_delivery', 'adopted service result is missing from the active delivery'),
])
def test_adopted_current_result_fails_closed(replacement, bad, error):
    def mutate(wrapper):
        layer = wrapper['service_supersession']
        if bad == 'role_swap':
            layer['account_refs']['base:candidate'] = layer['account_refs']['control']
        elif bad == 'old_top_account':
            wrapper['accounts']['candidate']['account_id'] = replacement.spec['accounts']['candidate']['account_id']
        elif bad == 'extra_finance':
            wrapper['account_metrics'] = {'candidate': {'annual_return': .11}}

    active, _, _ = replacement.adopt(mutation=mutate, bad_signature=bad == 'bad_signature')
    pointer = active['service_supersessions'][replacement.spec['comparison_id']]
    if bad == 'wrong_run':
        pointer['service_run_id'] = 'f' * 32
    if bad == 'missing_delivery':
        del active['deliveries'][0]['result_ref']
    reader = ObservatoryData(store=replacement.store)
    snapshot = replacement.snapshot(active)
    reader.hydrate_metrics(snapshot, cohort=COHORT)
    assert snapshot['source']['metrics_failed'] == 1
    row, = snapshot['comparisons']
    assert row['metrics_error'] == error
    assert not row['metrics_loaded']
    assert row['metrics']['annual_return'] is None
