"""Bounded real read-only CAS A/B; all archive writes stay in NAS fixtures."""
import argparse
from contextlib import contextmanager, nullcontext
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import statistics
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.models import period_archive
from round13_fixture_storage import ReadOnlyProduction, fixture_output_root


class ArchiveFixture(CentralStore):
    """Original CAS staging, private catalog; registered input reads use real SQL."""
    formal_writes_forbidden = True

    def __init__(self, root, inputs):
        self.root = fixture_output_root(root)
        self.root.mkdir(parents=True, exist_ok=False)
        super().__init__(archive_root=self.root)
        self.production = ReadOnlyProduction()
        self.inputs = {row['sha256'] for row in inputs}
        self.private = {}

    def connection(self):
        raise AssertionError('Private archive cannot open a production write connection')

    @property
    def batch_connections_active(self):
        return self.production.batch_connections_active

    @contextmanager
    def batch_connections(self):
        with self.production.batch_connections():
            yield self

    def register_objects(self, objects):
        rows = list(objects)
        for row in rows:
            path = self.object_path(row['sha256'])
            assert path.is_file() and path.stat().st_size == row['byte_size']
            assert file_hash(path) == row['sha256']
            assert row['sha256'] not in self.private or self.private[row['sha256']] == row
            self.private[row['sha256']] = row
        with (self.root/'catalog.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(rows, ensure_ascii=False, allow_nan=False)+'\n')

    def resolve(self, digest):
        if digest in self.inputs:
            return self.production.resolve(digest)
        row = self.private[digest]
        path = self.object_path(digest)
        assert path.stat().st_size == row['byte_size'] and file_hash(path) == digest
        return path

    def resolve_many(self, digests):
        digests = list(dict.fromkeys(digests))
        registered = [value for value in digests if value in self.inputs]
        result = self.production.resolve_many(registered) if registered else {}
        result.update((value, self.resolve(value)) for value in digests if value not in self.inputs)
        return {value: result[value] for value in digests}


def normalized(value):
    value = deepcopy(value)
    # Original producer machine clock and explicitly isolated output location.
    value.pop('seconds')
    value['readback'] = '<PRIVATE_READBACK>'
    return value


def main(path):
    q = read_json(path)
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    assert q['financial_calls_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    write_json(root/'input-ref.json', reference(path))
    (root/'executed-validator.py').write_bytes(Path(__file__).read_bytes())
    assert reference(period_archive.__file__) == q['B_entry_ref']
    module_path = pinned(q['A_entry_ref'])
    loader = importlib.util.spec_from_file_location('_frozen_original_archive_AB', module_path)
    old = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(old)
    assert old.ROOT == Path.cwd()
    refs = q['refs']
    assert 1 <= len(refs) <= 100, 'bounded SQL comparison, not a full PUBLIC benchmark'
    for row in refs:
        pinned(row)
    extra = q['extra']
    expected_files = list({(row['path'], row['sha256']): row for row in refs}.values())
    runs, pairs = [], []

    def run(label, folder, *, partial=None, repeat=False, active_scope=False):
        folder.mkdir()
        store = ArchiveFixture(folder/'catalog', refs)
        back, output = folder/'readback', folder/'archive.json'
        if partial is not None:
            back.mkdir()
            for index, row in enumerate(expected_files[:partial]):
                shutil.copyfile(row['path'], back/(str(index)+'-'+Path(row['path']).name))
        tick = time.perf_counter()
        with store.batch_connections() if active_scope else nullcontext():
            if label == 'A':
                old.archive(store, refs, back, output, extra)
            else:
                period_archive.archive(store, refs, back, output, extra,
                                       workspace=Path.cwd(), resume_readback=partial is not None)
        elapsed = time.perf_counter()-tick
        value = read_json(output)
        assert value['status'] == 'passed'
        assert value['files'] == len(expected_files)
        assert set(p.name for p in back.iterdir()) == {
            *(str(i)+'-'+Path(row['path']).name for i, row in enumerate(expected_files)), 'receipt.json'}
        for index, row in enumerate(expected_files):
            assert file_hash(back/(str(index)+'-'+Path(row['path']).name)) == row['sha256']
        assert file_hash(back/'receipt.json') == file_hash(output)
        if repeat:
            original_bytes = output.read_bytes()
            period_archive.archive(store, refs, back, output, extra,
                                   workspace=Path.cwd(), resume_readback=True)
            assert output.read_bytes() == original_bytes
        result = dict(label=label, seconds=elapsed, active_scope=active_scope, output_ref=reference(output),
                      all_input_and_readback_bytes_exact=True,
                      production_SQL=deepcopy(store.production.measurements),
                      formal_writes=0, financial_calls=0)
        write_json(folder/'observation.json', result)
        runs.append(result)
        return result, value

    for index, order in enumerate((('A','B'),('B','A'),('A','B')), 1):
        values = {}
        for label in order:
            values[label] = run(label, root/('pair'+str(index)+'-'+label))
        assert normalized(values['A'][1]) == normalized(values['B'][1])
        a, b = values['A'][0]['seconds'], values['B'][0]['seconds']
        pairs.append(dict(pair=index, order=''.join(order), A_seconds=a, B_seconds=b,
                          speedup=a/b, B_faster=b<a, all_payload_fields_exact=True))
        write_json(root/'progress.json', dict(pairs=pairs, runs=runs, production_writes=0))
        print(json.dumps(pairs[-1]), flush=True)
    active_a, active_a_value = run('A', root/'active-scope-A', active_scope=True)
    active_b, active_b_value = run('B', root/'active-scope-B', active_scope=True)
    assert normalized(active_a_value) == normalized(active_b_value)
    active = dict(all_fields_exact=True, A_seconds=active_a['seconds'], B_seconds=active_b['seconds'],
        B_over_A=active_b['seconds']/active_a['seconds'], same_already_active_connection_scope=True)
    partial, partial_value = run('B', root/'partial-resume', partial=min(5,len(refs)), repeat=True)
    assert normalized(partial_value) == normalized(read_json(runs[0]['output_ref']['path']))
    rejected = []
    for kind in ('changed_copy', 'extra_copy'):
        folder = root/kind
        folder.mkdir()
        back = folder/'readback'
        back.mkdir()
        name = '0-'+Path(expected_files[0]['path']).name if kind == 'changed_copy' else 'not-an-expected-copy'
        (back/name).write_bytes(b'fixture-corrupt-copy-preserved')
        store = ArchiveFixture(folder/'catalog', refs)
        try:
            period_archive.archive(store, refs, back, folder/'archive.json', extra,
                                   workspace=Path.cwd(), resume_readback=True)
        except AssertionError as error:
            rejected.append(dict(case=kind, error=str(error), source_unchanged=True))
        else:
            raise AssertionError('Changed or extra partial copy accepted')
        assert not (folder/'archive.json').exists()
    median = statistics.median(row['speedup'] for row in pairs)
    result = dict(status='passed' if median>=1.10 and all(row['B_faster'] for row in pairs) and active['B_over_A']<=1.10 else 'not_adopted_speed_threshold',
        author='/root', bounded_refs=len(refs), pairs=pairs, paired_median_speedup=median,
        all_fields_exact_except_declared_original_clock_and_private_readback_path=True,
        original_input_and_financial_bytes_exact=True, partial_resume_and_repeat_passed=True,
        negative_cases=rejected, runs=runs, active_scope_regression=active,
        A_entry_ref=q['A_entry_ref'], B_entry_ref=q['B_entry_ref'],
        scope='Archive function only, bounded registered real CAS reads. No full PUBLIC/whole-cell speed or remaining ETA claim.',
        production_writes=0, financial_calls=0, formal_PUBLIC=0, new_native_closures=0)
    write_json(root/'result.json', result)
    print(json.dumps({key:result[key] for key in ('status','bounded_refs','paired_median_speedup')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    main(parser.parse_args().input)
