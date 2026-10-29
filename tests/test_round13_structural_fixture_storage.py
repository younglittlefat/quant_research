"""No SQL writes or production filesystem targets are available to the fixture."""
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import EvidenceError, canonical_hash


spec = importlib.util.spec_from_file_location('_r13_structural_fixture_storage',
    Path(__file__).resolve().parents[1]/'tools/round13_fixture_storage.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ReadOnlyInput:
    def __init__(self):
        self.measurements = dict(connections=0, connection_seconds=0., catalog_queries=0,
            catalog_seconds=0., stage_files=0, stage_seconds=0., restore_files=0,
            restore_copy_seconds=0.)
    def __getattr__(self, name):
        raise AssertionError('Unexpected production capability: '+name)
    @contextmanager
    def batch_connections(self):
        yield self


def session_body(root, run_id='saved-fixture'):
    clock = root/'original-task-clock.jsonl'
    clock.write_bytes(b'')
    return dict(lane='adaptive_etf_rotation', run_id=run_id, comparisons=[], deliveries=[],
                timing_path=str(clock))


def store(root):
    body = session_body(root.parent)
    return fixture.NASFixtureStore(root, body, canonical_hash(body), production=ReadOnlyInput())


def test_session_resume_locations_are_private_before_first_checkpoint(tmp_path):
    from copy import deepcopy
    from quant_research.continuity.session import reference
    history = tmp_path/'source-history.json'
    history.write_bytes(b'{"frozen":true,"financial_value":12.5}')
    clock = tmp_path/'source-clock.jsonl'
    clock.write_bytes(b'{"original":true}\n')
    body = dict(lane='bank_fire_cashflow', run_id='saved-fixture',
        comparisons=[{'original': 'unchanged'}], deliveries=[],
        timing_path=str(clock), history_ref=reference(history),
        runtime_location={'source_root': 'frozen-source', 'workspace': 'production'},
        report_directory='production-reports')
    original = deepcopy(body)
    isolated = fixture.NASFixtureStore(tmp_path/'catalog', body, canonical_hash(body),
        production=ReadOnlyInput())
    private = isolated.body
    assert body == original
    assert Path(private['history_ref']['path']).is_relative_to(isolated.fixture_output_root)
    assert Path(private['runtime_location']['workspace']).is_relative_to(isolated.fixture_output_root)
    assert private['runtime_location']['source_root'] == body['runtime_location']['source_root']
    assert private['history_ref']['sha256'] == body['history_ref']['sha256']
    assert Path(private['history_ref']['path']).read_bytes() == history.read_bytes()
    assert private['comparisons'] == body['comparisons']
    assert private['deliveries'] == body['deliveries']
    assert json.loads(isolated.projection_path.read_bytes())['revision'] == canonical_hash(private)
    resumed = fixture.NASFixtureStore.resume(isolated.fixture_output_root, production=ReadOnlyInput())
    assert resumed.body == private and resumed.revision == isolated.revision


def test_fixture_checks_history_sha_before_rebinding(tmp_path):
    clock = tmp_path/'clock.jsonl'
    clock.write_bytes(b'')
    history = tmp_path/'history.json'
    history.write_bytes(b'{"altered":true}')
    body = dict(lane='bank_fire_cashflow', run_id='saved-fixture',
        timing_path=str(clock), history_ref={'path':str(history), 'sha256':'0'*64})
    with pytest.raises(EvidenceError, match='history source differs'):
        fixture.NASFixtureStore(tmp_path/'catalog', body, canonical_hash(body),
            production=ReadOnlyInput())
    assert not (tmp_path/'catalog/session/session.json').exists()


def test_CAS_archive_and_projection_only_touch_independent_NAS_fixture(tmp_path):
    isolated = store(tmp_path/'catalog')
    source = tmp_path/'source.json'
    source.write_text('{"funds":0,"missing":null}', encoding='utf-8')
    from quant_research.continuity.session import reference
    ref = reference(source)
    result = isolated.archive_evidence([ref], tmp_path)
    assert result['unique_objects'] == 1
    restored = isolated.resolve(ref['sha256'])
    assert restored.is_relative_to(isolated.fixture_output_root)
    assert restored.read_bytes() == source.read_bytes()
    expected = isolated.revision
    revision = isolated.put('research_session', 'adaptive_etf_rotation/saved-fixture',
        {**isolated.body, 'deliveries': [{'status': 'completed'}]}, expected=expected)
    assert revision != expected and len(isolated.business_write_barriers) == 1
    with pytest.raises(AssertionError, match='cannot open'):
        isolated.connection()
    with pytest.raises(EvidenceError):
        isolated.put('memory', 'published', {}, expected=revision)
    with pytest.raises(AssertionError, match='unavailable to fixtures'):
        isolated.stream_rows(None, 'lane:adaptive_etf_rotation')


@pytest.mark.parametrize('target', ['D:/git/quant-research',
    r'\\fnos\backtesting_archive\quant_research\working\tests\round13\escape'])
def test_fixture_rejects_local_and_production_roots(target):
    with pytest.raises(EvidenceError, match='independent NAS'):
        fixture.fixture_output_root(target)


def test_projection_path_is_injected_before_original_save_without_writer_patching(tmp_path):
    isolated = store(tmp_path/'catalog')
    writes = []
    def original(ledger, path=None, **kwargs):
        writes.append(path)
        Path(path).write_text('fixture-only', encoding='utf-8')
        return path
    load = fixture.fixture_session_loader(original, isolated)
    assert load(SimpleNamespace(store=isolated)) == isolated.projection_path
    with pytest.raises(EvidenceError, match='production session'):
        load(SimpleNamespace(store=isolated), path=Path('D:/git/quant-research/session.json'))
    assert writes == [isolated.projection_path]


def test_production_connection_is_read_only_and_fixture_cannot_inherit_writes(tmp_path):
    events = []
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, command): events.append(command)
    class Connection:
        def cursor(self): return Cursor()
        def close(self): events.append('close')
    production = fixture.ReadOnlyProduction(connect=Connection, archive_root=tmp_path)
    connection = production._open_connection()
    assert events == ['SET SESSION TRANSACTION READ ONLY']
    connection.close()
    for name in ('put', 'seed', 'stage_object', 'register_objects', 'archive_evidence', 'stream'):
        with pytest.raises(AssertionError, match='read-only production'):
            getattr(production, name)()


def test_actual_frozen_binding_validates_without_production_mkdir_or_pool_dispatch(tmp_path, monkeypatch):
    from quant_research.continuity import provider_binding, provider_pool
    root = Path(r'\\fnos\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006')
    money = json.loads((root/'Root-AER24404-original2024-Pool-M-current186-solo-Round13-owner72924-attempt01/result.json').read_bytes())
    original_binding = json.loads(Path(money['binding_ref']['path']).read_bytes())
    original_profile = json.loads(Path(original_binding['profile_ref']['path']).read_bytes())
    def gate(root, **kwargs):
        return SimpleNamespace(root=Path(root))
    monkeypatch.setattr(provider_pool, 'ProviderPool',
        fixture.readonly_pool_factory(provider_pool, gate, tmp_path))
    binding, pool, jobs = provider_binding.load_binding(money['binding_ref'],
        Path(__file__).resolve().parents[1], lane='adaptive_etf_rotation')
    assert binding == original_binding and jobs['comparisons']
    assert Path(pool.envelope['output_root']).is_relative_to(tmp_path/'pool')
    assert pool.gate.root == tmp_path/'gates'
    assert {k: v for k, v in pool.envelope.items() if k not in ('output_root', 'gate_root')} == {
        k: v for k, v in original_profile.items() if k not in ('output_root', 'gate_root')}
    assert not hasattr(pool, 'run') and not hasattr(pool, 'batch')
    assert not (tmp_path/'pool').exists() and not (tmp_path/'gates').exists()
    # A runtime repair retains distinct attempt outputs, while a plain append
    # preserves the same mapped output root. Check both against real profiles.
    from quant_research.continuity.cell_pipeline import reference
    alternate = {**original_profile, 'output_root': original_profile['output_root']+'-another-attempt'}
    path = tmp_path/'another-profile.json'
    path.write_text(json.dumps(alternate), encoding='utf-8')
    factory = fixture.readonly_pool_factory(provider_pool, gate, tmp_path)
    another = factory(reference(path), Path(__file__).resolve().parents[1])
    assert another.envelope['output_root'] != pool.envelope['output_root']
    rebound_path = tmp_path/'already-rebound-profile.json'
    rebound_path.write_text(json.dumps(pool.envelope), encoding='utf-8')
    repeated = factory(reference(rebound_path), Path(__file__).resolve().parents[1])
    assert repeated.envelope['output_root'] == pool.envelope['output_root']


def test_original_ledger_save_and_downstream_reads_use_only_seeded_NAS_fixture(tmp_path):
    class Production(ReadOnlyInput):
        def object_registered(self, digest):
            return False

        def resolve(self, digest):
            raise EvidenceError('central_storage', 'object is not registered')

    body = session_body(tmp_path)
    isolated = fixture.NASFixtureStore(tmp_path/'catalog', body, canonical_hash(body),
                                       production=Production())
    state = dict(lane=body['lane'], counter=0)
    event = dict(sequence=1, previous=None, changes=[dict(path=[], value=state)])
    raw = json.dumps(event, ensure_ascii=False)
    rows = [(1, raw, canonical_hash(event))]
    ledger = fixture.NASFixtureLedger(body['lane'], workspace=Path(__file__).resolve().parents[1],
                                      store=isolated, seed_rows=rows)
    assert ledger.path.is_relative_to(isolated.fixture_output_root)
    assert ledger.workspace.is_relative_to(isolated.fixture_output_root)
    assert not (ledger.workspace/'src').exists()
    source = tmp_path/'new-reference.json'
    source.write_text('{"exact":true,"missing":null}', encoding='utf-8')
    from quant_research.continuity.session import reference
    ref = reference(source)
    with ledger._transaction() as connection:
        before, head, sequence = ledger._read(connection)
        assert list(ledger._rows(connection)) == rows
        result = ledger._save(connection, {**before, 'counter': 1, 'evidence': ref},
                              'fixture-test', {}, head, sequence, before=before)
    with ledger._transaction() as connection:
        restored, head, sequence = ledger._read(connection)
        assert list(ledger._rows(connection))[0] == rows[0]
    assert sequence == 2 and restored == result['state'] and head == result['sha256']
    assert isolated.resolve(ref['sha256']).read_bytes() == source.read_bytes()
    assert isolated.resolve(ref['sha256']).is_relative_to(isolated.fixture_output_root)
    revision = isolated.put('research_session', body['lane']+'/'+body['run_id'],
                            {**isolated.body, 'deliveries': [{'fixture_ledger_head': head}]},
                            expected=isolated.revision)
    assert isolated.get('research_session', body['lane']+'/'+body['run_id'])[1] == revision
    with pytest.raises(AssertionError, match='unavailable to fixtures'):
        isolated.stream('lane:'+body['lane'])
    with pytest.raises(EvidenceError, match='other MySQL SQL'):
        with ledger._transaction() as connection:
            connection.execute('INSERT INTO qr_event VALUES (%s)', ('production',))


def test_fixture_ledger_rejects_altered_original_seed_and_replacement(tmp_path):
    isolated = store(tmp_path/'catalog')
    lane = isolated.body['lane']
    state = dict(lane=lane)
    event = dict(sequence=1, previous=None, changes=[dict(path=[], value=state)])
    rows = [(1, json.dumps(event), '0'*64)]
    with pytest.raises(EvidenceError, match='ledger chain changed'):
        fixture.NASFixtureLedger(lane, workspace=tmp_path, store=isolated, seed_rows=rows)
    with pytest.raises(EvidenceError, match='never overwrite seed'):
        fixture.NASFixtureLedger(lane, workspace=tmp_path, store=isolated, seed_rows=rows)


def test_previous_completed_session_is_readonly_and_fixture_resume_preserves_rows(tmp_path):
    reads = []
    class Production(ReadOnlyInput):
        def get(self, kind, key, revision=None):
            reads.append((kind, key, revision))
            return {'status': 'completed'}, 'historical-revision'
    production = Production()
    body = session_body(tmp_path, run_id='active')
    isolated = fixture.NASFixtureStore(tmp_path/'catalog', body, canonical_hash(body), production=production)
    state = dict(lane=body['lane'])
    event = dict(sequence=1, previous=None, changes=[dict(path=[], value=state)])
    head = canonical_hash(event)
    rows = [(1, json.dumps(event), head)]
    ledger = fixture.NASFixtureLedger(body['lane'], workspace=tmp_path, store=isolated, seed_rows=rows)
    projection_bytes = isolated.projection_path.read_bytes()
    resumed_store = fixture.NASFixtureStore.resume(isolated.fixture_output_root, production=production)
    resumed = fixture.NASFixtureLedger.resume(workspace=tmp_path, store=resumed_store,
                                             expected_head=head, expected_sequence=1)
    assert resumed.workspace.is_relative_to(isolated.fixture_output_root)
    with resumed._transaction() as connection:
        assert list(resumed._rows(connection)) == rows
    assert resumed_store.projection_path.read_bytes() == projection_bytes
    assert resumed_store.get('research_session', body['lane']+'/previous') == (
        {'status': 'completed'}, 'historical-revision')
    assert reads == [('research_session', body['lane']+'/previous', None)]
    with pytest.raises(EvidenceError, match='fixture task changed'):
        resumed_store.put('research_session', body['lane']+'/previous', {}, expected=isolated.revision)
    with pytest.raises(EvidenceError, match='ledger differs'):
        fixture.NASFixtureLedger.resume(workspace=tmp_path, store=resumed_store,
                                        expected_head='0'*64, expected_sequence=1)
