"""Closeout commands archive, read back, move and verify without deleting evidence."""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil

import pytest

from quant_research.adapters.storage import file_hash, write_json
from quant_research_signal_runtime import closeout


class FakeStore:
    """The archive API surface used by closeout; objects live in a local directory."""
    prefix = 'qr_'

    def __init__(self, root, columns=('sha256', 'byte_size', 'uri')):
        self.objects, self.columns, self.archived = Path(root), list(columns), []

    @contextmanager
    def batch_connections(self):
        yield

    @contextmanager
    def connection(self):
        store = self

        class Cursor:
            def execute(self, sql):
                assert sql == 'SHOW COLUMNS FROM qr_object'

            def fetchall(self):
                return [(name,) for name in store.columns]

        class Connection:
            def cursor(self):
                @contextmanager
                def opened():
                    yield Cursor()
                return opened()
        yield Connection()

    def stage_object(self, path):
        digest = file_hash(path)
        self.objects.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, self.objects/digest)
        return {'sha256': digest, 'byte_size': Path(path).stat().st_size, 'uri': 'fake://'+digest}

    def register_objects(self, objects):
        pass

    def resolve(self, digest):
        path = self.objects/digest
        assert path.is_file(), 'object is not registered'
        return path

    def freeze_tree(self, root):
        root = Path(root)
        files = {p.relative_to(root).as_posix(): self.stage_object(p) for p in sorted(root.rglob('*'))
                 if p.is_file() and p.name != 'artifact_bundle.json'}
        write_json(root/'artifact_bundle.json', {'schema': 1, 'files': files})
        manifest = self.stage_object(root/'artifact_bundle.json')
        return {'path': str(root/'artifact_bundle.json'), 'sha256': manifest['sha256'], 'uri': manifest['uri']}

    def restore_tree(self, digest, destination):
        manifest = json.loads(self.resolve(digest).read_text(encoding='utf-8'))
        for name, item in manifest['files'].items():
            (destination/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.resolve(item['sha256']), destination/name)
        return {'files': len(manifest['files']), 'path': str(destination), 'manifest_sha256': digest}

    def archive_evidence(self, refs, workspace):
        self.archived.extend(refs)
        return {'refs': len(refs)}


def _tree(root):
    (root/'pytest-01').mkdir(parents=True)
    (root/'pytest-01'/'log.txt').write_text('fixture log', encoding='utf-8')
    (root/'receipt.json').write_text('{"kept": true}', encoding='utf-8')
    return root


def test_archive_readback_checks_schema_and_every_restored_byte(tmp_path):
    store = FakeStore(tmp_path/'objects')
    root = _tree(tmp_path/'engineering')
    result = closeout.archive_readback(store, [root], tmp_path/'readback', tmp_path/'receipt.json')
    assert result['files'] == 2 and result['roots'][0]['archive']['path'].endswith('artifact_bundle.json')
    assert (tmp_path/'readback'/'engineering'/'pytest-01'/'log.txt').read_text(encoding='utf-8') == 'fixture log'
    assert store.resolve(result['receipt_ref']['sha256'])
    with pytest.raises(ValueError, match='readback destination already exists'):
        closeout.archive_readback(store, [root], tmp_path/'readback', tmp_path/'second.json')
    with pytest.raises(ValueError, match='unexpected archive object schema'):
        closeout.archive_readback(FakeStore(tmp_path/'o2', columns=('sha256', 'bytes')), [root],
                                  tmp_path/'readback2', tmp_path/'third.json')


def _planned(tmp_path, store, **extra):
    root = _tree(tmp_path/'engineering')
    archive = closeout.archive_readback(store, [root], tmp_path/'readback', tmp_path/'archive.json')
    manifest = archive['roots'][0]['archive']['path']
    sources = [{'root': str(tmp_path/'readback'/'engineering'), 'manifest': manifest, 'label': 'readback'},
               {'root': str(root), 'manifest': manifest, 'label': 'fixtures', 'members': ['pytest-01']}]
    arguments = dict(sources=sources, destination_root=tmp_path/'cleanup'/'round', plan_path=tmp_path/'cleanup-plan.json',
                     cleanup_root=tmp_path/'cleanup', store=store)
    arguments.update(extra)
    return root, arguments


def test_cleanup_moves_only_archived_files_and_verifies_their_sha(tmp_path):
    store = FakeStore(tmp_path/'objects')
    root, arguments = _planned(tmp_path, store)
    planned = closeout.cleanup_plan(**arguments)
    assert planned['files'] == 3  # two readback files plus the selected fixture; the receipt stays
    moved = closeout.cleanup_move(tmp_path/'cleanup-plan.json')
    assert moved['moved_now'] == 3 and moved['status'] == 'moved_pending_sha_verification'
    assert (root/'receipt.json').is_file() and not (root/'pytest-01'/'log.txt').exists()
    assert (tmp_path/'cleanup'/'round'/'fixtures'/'pytest-01'/'log.txt').is_file()
    assert (tmp_path/'cleanup'/'round'/'cleanup-plan.json').is_file()
    verified = closeout.cleanup_verify(tmp_path/'cleanup-plan.json', store=store)
    assert verified['status'] == 'verified' and Path(verified['complete_ref']['path']).name == 'cleanup-complete.json'
    assert [Path(ref['path']).name for ref in store.archived] == [
        'cleanup-plan.json', 'cleanup-move-receipt.json', 'cleanup-complete.json']
    with pytest.raises(ValueError, match='already exists'):
        closeout.cleanup_verify(tmp_path/'cleanup-plan.json', store=store)


def test_cleanup_rejects_unsafe_or_unarchived_inputs_before_moving(tmp_path):
    store = FakeStore(tmp_path/'objects')
    root, arguments = _planned(tmp_path, store)
    with pytest.raises(ValueError, match='under the cleanup root'):
        closeout.cleanup_plan(**{**arguments, 'destination_root': tmp_path/'elsewhere'})
    config = tmp_path/'batch.json'
    config.write_text('{"fixture": "pytest-01"}', encoding='utf-8')
    with pytest.raises(ValueError, match='active configuration mentions'):
        closeout.cleanup_plan(**arguments, guard_files=[config], guard_terms=['pytest-01'])
    typo = [dict(arguments['sources'][1], members=['pytest-1'])]
    with pytest.raises(ValueError, match='members not found'):
        closeout.cleanup_plan(**{**arguments, 'sources': typo})
    (root/'pytest-01'/'log.txt').write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='differs from its archived manifest'):
        closeout.cleanup_plan(**arguments)
    (root/'pytest-01'/'log.txt').write_text('fixture log', encoding='utf-8')
    with pytest.raises(AssertionError, match='not registered'):
        closeout.cleanup_plan(**{**arguments, 'store': FakeStore(tmp_path/'empty')})
    assert not (tmp_path/'cleanup-plan.json').exists() and (root/'pytest-01'/'log.txt').is_file()


def test_cleanup_move_continues_after_an_interrupted_move(tmp_path):
    store = FakeStore(tmp_path/'objects')
    _, arguments = _planned(tmp_path, store)
    closeout.cleanup_plan(**arguments)
    plan = json.loads((tmp_path/'cleanup-plan.json').read_text(encoding='utf-8'))
    first = plan['files'][0]
    Path(first['destination']).parent.mkdir(parents=True)
    shutil.move(first['source'], first['destination'])
    moved = closeout.cleanup_move(tmp_path/'cleanup-plan.json')
    assert (moved['moved_before'], moved['moved_now']) == (1, 2)
    assert closeout.cleanup_verify(tmp_path/'cleanup-plan.json')['files'] == 3


def test_timing_reads_the_wrapped_task_projection(tmp_path, monkeypatch):
    log = tmp_path/'timing.jsonl'
    log.write_text('', encoding='utf-8')
    session = tmp_path/'session.json'
    write_json(session, {'record': {'run_id': 'fixture', 'timing_path': str(log)}})
    from quant_research.adapters import research_efficiency
    monkeypatch.setattr(research_efficiency, 'summarize', lambda logs: {'logs': logs, 'attempts': [], 'incomplete': []})
    result = closeout.timing(session, tmp_path/'timing-summary.json')
    assert result['run_id'] == 'fixture' and result['logs'] == 1
    with pytest.raises(ValueError, match='already exists'):
        closeout.timing(session, tmp_path/'timing-summary.json')


def test_closeout_template_collects_evidence_and_leaves_the_conclusion_to_write(tmp_path):
    store = FakeStore(tmp_path/'objects')
    research = tmp_path/'research'
    research.mkdir()
    (research/'receipt.json').write_text('{}', encoding='utf-8')
    (research/'run.log').write_text('log', encoding='utf-8')
    (research/'notes.txt').write_text('not evidence', encoding='utf-8')
    archived = closeout.archive_readback(store, [_tree(tmp_path/'engineering')], tmp_path/'readback',
                                         research/'archive-readback.json')
    task = tmp_path/'task'
    task.mkdir()
    (task/'timing.jsonl').write_text('', encoding='utf-8')
    (task/'earlier.jsonl').write_text('', encoding='utf-8')
    (task/'timing-links.jsonl').write_text(json.dumps({'run_id': 'fixture', 'path': str(task/'earlier.jsonl')}),
                                           encoding='utf-8')
    write_json(task/'session.json', {'record': {'run_id': 'fixture', 'timing_path': str(task/'timing.jsonl'),
                                                'document_baseline': {}}})
    result = closeout.closeout_template(session_path=task/'session.json', output=research/'closeout-input.json',
                                        roots=[research], archive_receipts=[research/'archive-readback.json'])
    draft = json.loads((research/'closeout-input.json').read_text(encoding='utf-8'))
    names = sorted(Path(ref['path']).name for ref in draft['evidence_refs'])
    assert names == ['archive-readback.json', 'artifact_bundle.json', 'earlier.jsonl', 'receipt.json', 'run.log']
    assert draft['conclusion'] == '' and draft['document_metadata'] == {} and result['to_write'] == ['conclusion']
    assert archived['roots'][0]['archive']['path'] in [ref['path'] for ref in draft['evidence_refs']]


def test_document_links_reports_only_missing_relative_targets(tmp_path):
    (tmp_path/'code.py').write_text('', encoding='utf-8')
    page = tmp_path/'page.md'
    page.write_text('[a](code.py) [b](code.py:3) [c](https://x.test/y) [d](#part) [e](gone.md#part)', encoding='utf-8')
    assert closeout.document_links([page])['missing_links'] == [{'file': str(page), 'link': 'gone.md#part'}]
    assert closeout.main(['doc-links', str(page)]) == 1
