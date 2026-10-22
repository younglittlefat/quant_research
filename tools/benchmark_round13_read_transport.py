"""One fresh-process, read-only saved-catalog arm; no research/publication writes.

A uses the original per-reference production fallback. B groups exactly those
same resolve_evidence calls in the new read operation. Each CAS is still read
and SHA/size checked on every call. Output belongs to the NAS test namespace.
"""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', choices=('A', 'B'))
    parser.add_argument('--fixture', type=Path)
    parser.add_argument('--item')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--guard-receipt', type=Path)
    args = parser.parse_args()
    if args.arm is None:
        print('DEFAULT STOP: no catalog reads, measurements, funds or PUBLIC')
        return
    from quant_research.adapters import central
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import pinned
    from round13_fixture_storage import ReadOnlyProduction, fixture_output_root
    from benchmark_round13_stages import import_file
    assert all(getattr(args, key) is not None for key in ('fixture', 'item', 'output', 'guard_receipt'))
    assert sys.flags.dont_write_bytecode and not sys.flags.optimize
    workspace = Path.cwd().resolve()
    assert Path(os.environ['PYTHONPATH']).resolve() == workspace/'src'
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in
        ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    fixture_ref = reference(args.fixture)
    fixture = json.loads(pinned(fixture_ref).read_bytes())
    assert fixture['schema'] == 'round13_two_saved_cells_read_transport_v1'
    case = next(case for case in fixture['cases'] if case['item'] == args.item)
    assert len(case['requests']) == 96
    guard = import_file('_round13_original_transport_guard', fixture['original_guard_ref'])
    guard.configure_inspected_receipt(reference(args.guard_receipt))
    guard.no_financial_process()
    output = fixture_output_root(args.output)
    assert not output.exists()
    output.mkdir(parents=True)
    stores, original_class = [], central.CentralStore
    def create():
        store = ReadOnlyProduction()
        stores.append(store)
        return store
    from quant_research.continuity import session
    import round13_fixture_storage
    identity_proof = json.loads(pinned(fixture['source_identity_proof_ref']).read_bytes())
    assert identity_proof['status'] == 'passed' and identity_proof['financial38_unchanged'] is True
    for value in identity_proof['files'].values():
        pinned(value['candidate_ref'])
    source_refs = [reference(central.__file__), reference(session.__file__),
                   reference(round13_fixture_storage.__file__), reference(__file__)]
    resolved = []
    tick, cpu = time.perf_counter(), time.process_time()
    central.CentralStore = create
    try:
        with central.read_evidence_operation() if args.arm == 'B' else nullcontext():
            for row in case['requests']:
                path = central.resolve_evidence(dict(path=row['missing_alias'], sha256=row['sha256']), workspace)
                actual = reference(path)
                assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
                resolved.append(actual)
    finally:
        central.CentralStore = original_class
    wall, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    assert all(store._batch_connection is None and store._batch_owner is None for store in stores)
    assert central._EVIDENCE_READ.get() is None
    assert all(reference(row['path']) == row for row in source_refs)
    guard.no_financial_process()
    measurements = {name: sum(store.measurements[name] for store in stores)
                    for name in stores[0].measurements}
    assert measurements['catalog_queries'] == 96
    assert measurements['connections'] == (96 if args.arm == 'A' else 1)
    result = dict(schema='round13_read_transport_arm_v1', status='passed', arm=args.arm,
        item=args.item, wall_seconds=wall, CPU_seconds=cpu_seconds, fixture_ref=fixture_ref,
        source_refs=source_refs, resolved=resolved, measurements=measurements,
        production_SQL_read_only=True, financial_replays=0, formal_PUBLIC_calls=0,
        scope='96 declared saved-cell CAS fallback reads only; no whole-N/PUBLIC/cell speed claim')
    with (output/'result.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(reference(output/'result.json')), flush=True)


if __name__ == '__main__':
    main()
