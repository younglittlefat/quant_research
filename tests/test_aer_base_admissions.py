from contextlib import nullcontext
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash
from quant_research.continuity import cell_spec, contracts
from quant_research.continuity.owner_lock import OwnerAlreadyRunning
from quant_research.core import nas_paths
from quant_research_signal_runtime import aer_base_admissions as admissions
from quant_research_signal_runtime import aer_deployed as runtime
from quant_research_signal_runtime import batch_inputs, workflow


@pytest.fixture
def approved_base(tmp_path, monkeypatch):
    objects = {}
    observed = []

    def artifact(name, data):
        path = tmp_path / name
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        path.write_bytes(raw)
        ref = {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}
        objects[ref['sha256']] = path
        return ref

    def resolve(digest):
        path = objects[digest]
        if file_hash(path) != digest:
            raise ValueError('damaged CAS object')
        observed.append(digest)
        return path

    ledger = SimpleNamespace(central_lane='adaptive_etf_rotation', workspace=tmp_path,
                             store=SimpleNamespace(prefix='qr_', resolve=resolve, batch_connections=nullcontext))
    policy = artifact('policy.json', {
        'schema': 'c889_parent_finite_historical_representation_policy_v1',
        'cohorts': ['cash_start_2020', 'continuous'],
        'items': ['AER234-05', 'AER235-01', 'AER235-02', 'AER235-04', 'AER235-05'],
        'initial_cash': 50000, 'initial_positions': {},
        'typed_empty_prefix': {'all_other_original_temporal_guards_preserved': True,
                               'max_date': None, 'method': 'fetch_daily', 'rows': 0,
                               'strictly_before': '2020-11-16', 'ts_code': '588000.SH'},
        'no_new_instruction_dates': list(runtime.C889_NO_INSTRUCTION),
        'no_new_instruction': {'only_actual_no_live_predictions_below_504': True, 'model_or_cash_forecast': False},
    })
    monkeypatch.setattr(runtime, 'C889_POLICY_SHA', policy['sha256'])
    prev = list(pd.bdate_range('2020-01-15', '2020-11-12').strftime('%Y-%m-%d'))[:199]
    days = [*runtime.C889_NO_INSTRUCTION, *prev, '2020-11-13']
    calendar = artifact('calendar.json', {'endpoint': 'trade_cal',
        'fields': ['exchange', 'cal_date', 'is_open', 'pretrade_date'],
        'rows': [{'exchange': 'SSE', 'cal_date': day.replace('-', ''), 'is_open': 1, 'pretrade_date': ''}
                 for day in days]})
    tables = {key: {'ref': artifact(key + '.raw', key.encode())} for key in
              [*('daily_' + code for code in runtime.signal.REQUIRED_CODES), 'shibor', 'hsgt', 'yields', 'lpr']}
    source = artifact('source.json', {'schema': runtime.SCHEMA, 'price_basis': 'raw_price', 'tables': tables})
    code = runtime._native_code_hashes()
    env = {'python': 'fixture', 'process': {'python_hash_seed': '17', 'hash_probe': 42,
                                           'numeric_threads': {'OPENBLAS_NUM_THREADS': '1'}}}
    monkeypatch.setattr(admissions, 'environment_identity', lambda: deepcopy(env))
    validation = artifact('validation.json', {'status': 'passed', 'policy_ref': policy,
        'source_ref': source, 'native_source_sha256': code,
        'cases': [{'date': day, 'exact': True,
                   'kind': 'original_no_instruction' if day in runtime.C889_NO_INSTRUCTION else 'original_target'}
                  for day in days]})
    config = {'source_ref': source, 'calendar_ref': calendar, 'c889_policy_ref': policy,
              'validation_ref': validation, 'dates': days}
    stream = []
    for day in days:
        calls = [{'source': name, 'rows': 0 if name == 'daily_588000.SH' else 1,
                  'max_date': None if name == 'daily_588000.SH' else day} for name in tables]
        row = {'as_of_date': day, 'input_max_dates': calls}
        if day in runtime.C889_NO_INSTRUCTION:
            row.update(decision=None, instruction_status='NO_NEW_INSTRUCTION', actual_target_event=False,
                       original_error='RuntimeError: adaptive ETF true top1 model produced no live predictions')
        else:
            row['decision'] = {'target_weights': {'510300.SH': .75}, 'metadata': {
                'contract_id': runtime.signal.CONTRACT_ID, 'source_model': runtime.signal.MODEL_NAME,
                'model_score_date': day, 'latest_decision_basis_date': day}}
        stream.append(json.dumps(row))
    decisions = artifact('decisions.jsonl', ('\n'.join(stream) + '\n').encode())
    identity = {'source_ref': source, 'native_code_sha256': code, 'calendar_ref': calendar,
                'c889_policy_ref': policy, 'cohort': 'continuous', 'purpose': 'c889_deployed_base_only',
                'environment': env, 'first_date': days[0], 'last_date': days[-1], 'dates_count': len(days),
                'dates_sha256': hashlib.sha256(json.dumps(days, separators=(',', ':')).encode()).hexdigest()}
    batch = {'complete': True, 'decisions_ref': decisions, 'identity': identity, 'worker': {'completed_dates': len(days)}}
    manifest = {'schema': 'aer_deployed_base_v1', 'mode': 'c889_deployed_base_only', 'complete': True,
                'code_files': code, 'decisions_ref': decisions, 'batch_result_ref': artifact('batch.json', batch),
                **{key: config[key] for key in admissions.REF_FIELDS}}
    manifest_ref = artifact('base.json', manifest)
    approvals = {admissions.request_sha256(config): {key: manifest_ref[key] for key in ('sha256', 'bytes')}}
    monkeypatch.setattr(admissions, 'C889_BASE_ADMISSIONS', approvals)
    input_ref = artifact('request.json', config)
    return SimpleNamespace(ledger=ledger, input_ref=input_ref, config=config, manifest=manifest, batch=batch,
                           manifest_ref=manifest_ref, tables=tables, env=env, observed=observed,
                           approvals=approvals, artifact=artifact, objects=objects)


def test_public_c889_lookup_reads_complete_registered_closure_without_task_or_generation(approved_base, monkeypatch):
    h = approved_base
    monkeypatch.setattr(workflow, 'task', lambda *_args: pytest.fail('read-only lookup needs no task'))
    monkeypatch.setattr(runtime, 'freeze_base', lambda **_args: pytest.fail('an approved Base cannot regenerate'))
    assert batch_inputs.check('batch-base-stream', {'input_ref': h.input_ref}, h.ledger.workspace)['status'] == 'passed'
    result = workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref)
    assert result == {'native_base_ref': h.manifest_ref, 'stream_mode': 'admitted_c889_reuse',
                      'dates_count': 209, 'request_sha256': admissions.request_sha256(h.config)}
    assert len(h.tables) == 25 and {table['ref']['sha256'] for table in h.tables.values()} <= set(h.observed)
    assert len(set(h.observed)) == len(h.observed)


def test_mismatch_requires_active_cold_task_and_preserves_explicit_manifest_entry(approved_base, monkeypatch):
    h = approved_base
    seed = h.env['process']
    key = admissions.request_sha256(h.config)
    for field, value in [('python_hash_seed', '18'), ('numeric_threads', {'OPENBLAS_NUM_THREADS': '2'})]:
        original = seed[field]
        seed[field] = value
        assert admissions.request_sha256(h.config) != key
        seed[field] = original
    h.approvals.clear()
    with pytest.raises(ValueError, match='No approved C889 Base match'):
        workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref)
    monkeypatch.setattr(workflow, 'task', lambda *_args: {'status': 'active', 'lane': h.ledger.central_lane})
    monkeypatch.setattr(workflow, '_research_paths', lambda *_args: None)
    monkeypatch.setattr(runtime, 'freeze_base', lambda **scope: h.manifest_ref)
    assert workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked',
                                        destination=h.ledger.workspace/'cold')['stream_mode'] == 'cold'
    explicit = h.artifact('explicit.json', {'native_base_ref': h.manifest_ref})
    assert workflow.prepare_base_stream(h.ledger, input_ref=explicit, run_id='tracked')['stream_mode'] == 'validated_reuse'


def test_registered_damage_fails_without_cold_fallback(approved_base, monkeypatch):
    h = approved_base
    monkeypatch.setattr(workflow, 'task', lambda *_args: {'status': 'active', 'lane': h.ledger.central_lane})
    monkeypatch.setattr(runtime, 'freeze_base', lambda **_args: pytest.fail('damaged approval cannot generate'))
    one_table = next(iter(h.tables.values()))['ref']
    h.objects[one_table['sha256']].write_bytes(b'changed contents')
    with pytest.raises(ValueError, match='damaged CAS object'):
        workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked',
                                     destination=h.ledger.workspace/'cold')


def test_active_task_records_admitted_reuse_in_the_existing_clock(approved_base, monkeypatch):
    h = approved_base
    task_root = h.ledger.workspace/'artifacts'/'research-sessions'/'tracked'
    task_root.mkdir(parents=True)
    monkeypatch.setattr(workflow, 'task', lambda *_args: {'status': 'active', 'lane': h.ledger.central_lane})
    destination = h.ledger.workspace/'unused-output'
    chosen = workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked', destination=destination)
    records = [json.loads(line) for line in (task_root/'machine.jsonl').read_text(encoding='utf-8').splitlines()]
    assert records[-1]['counters']['stream_mode'] == chosen['stream_mode'] == 'admitted_c889_reuse'
    assert records[-1]['counters']['dates_count'] == 209 and not destination.exists()


def test_trusted_entry_cannot_select_a_bound_manifest_from_another_environment(approved_base):
    h = approved_base
    batch = deepcopy(h.batch)
    batch['identity']['environment']['process']['python_hash_seed'] = 'elsewhere'
    wrong_batch = h.artifact('other-batch.json', batch)
    wrong_manifest = h.artifact('other-base.json', {**h.manifest, 'batch_result_ref': wrong_batch})
    h.approvals[admissions.request_sha256(h.config)] = {key: wrong_manifest[key] for key in ('sha256', 'bytes')}
    with pytest.raises(ValueError, match='environment or dates differ'):
        workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref)


@pytest.fixture
def cold_base(approved_base, monkeypatch):
    h = approved_base
    h.approvals.clear()
    monkeypatch.setattr(contracts, 'environment_identity', lambda: deepcopy(h.env))
    monkeypatch.setattr(workflow, 'task', lambda *_args: {'status': 'active', 'lane': h.ledger.central_lane})
    monkeypatch.setattr(workflow, '_research_paths', lambda *_args: None)
    h.root = h.ledger.workspace/'cold'
    h.root.mkdir()
    h.manifest_path = h.root/'base-manifest.json'
    return h


def test_same_destination_retry_validates_the_completed_manifest(cold_base, monkeypatch):
    h = cold_base
    h.manifest_path.write_bytes(Path(h.manifest_ref['path']).read_bytes())
    monkeypatch.setattr(runtime, 'freeze_base', lambda **_args: pytest.fail('completed Base cannot regenerate'))
    result = workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked', destination=h.root)
    assert result == {'native_base_ref': workflow.reference(h.manifest_path),
                      'stream_mode': 'verify_existing_base', 'dates_count': 209}


@pytest.mark.parametrize(('change', 'message'), [
    ('validation_ref', 'policy or validation differs'),
    ('calendar_ref', 'policy or validation differs'),
    ('source_ref', 'policy or validation differs'),
    ('c889_policy_ref', 'policy or validation differs'),
    ('dates', 'dates differ'),
    ('environment', 'environment differs'),
    ('code', 'completion or code differs'),
    ('decisions', 'local evidence missing or changed'),
])
def test_same_destination_conflict_never_regenerates(cold_base, monkeypatch, change, message):
    h = cold_base
    original = Path(h.manifest_ref['path']).read_bytes()
    h.manifest_path.write_bytes(original)
    config = deepcopy(h.config)
    if change in admissions.REF_FIELDS:
        config[change] = h.artifact('alternate.json', {})
    elif change == 'dates':
        config['dates'][10] = '2020-01-18'  # Keep the endpoints and count, change an interior session.
        config['dates'].sort()
    elif change == 'environment':
        h.env['process']['numeric_threads']['OPENBLAS_NUM_THREADS'] = '9'
    elif change == 'code':
        monkeypatch.setattr(runtime, '_native_code_hashes', lambda: {'changed.py': 'different'})
    else:
        Path(h.manifest['decisions_ref']['path']).write_bytes(b'corrupt')
    request = h.artifact('retry.json', config)
    monkeypatch.setattr(runtime, 'freeze_base', lambda **_args: pytest.fail('conflicting output cannot regenerate'))
    with pytest.raises(ValueError, match=message):
        workflow.prepare_base_stream(h.ledger, input_ref=request, run_id='tracked', destination=h.root)
    assert h.manifest_path.read_bytes() == original


@pytest.mark.skipif(os.name != 'nt', reason='The NAS owner uses Windows byte-range locking')
def test_nas_owner_covers_cold_manifest_publication(cold_base, monkeypatch):
    h = cold_base
    alias = h.root.parent/'alias'
    monkeypatch.setattr(nas_paths, 'resolved_nas_unc', lambda path: h.root if Path(path) in (h.root, alias) else None)
    monkeypatch.setattr(cell_spec, 'nas_output', Path)

    def publish(**scope):
        assert scope['destination'] == h.root
        h.manifest_path.write_bytes(Path(h.manifest_ref['path']).read_bytes())
        with pytest.raises(OwnerAlreadyRunning, match='base-writer.lock'):
            workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked', destination=alias)
        ref = workflow.reference(h.manifest_path)
        runtime.load_base(ref, workspace=h.ledger.workspace)
        return ref

    monkeypatch.setattr(runtime, 'freeze_base', publish)
    first = workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked', destination=h.root)
    again = workflow.prepare_base_stream(h.ledger, input_ref=h.input_ref, run_id='tracked', destination=alias)
    assert first['stream_mode'] == 'cold' and again['stream_mode'] == 'verify_existing_base'
    assert first['native_base_ref'] == again['native_base_ref']
