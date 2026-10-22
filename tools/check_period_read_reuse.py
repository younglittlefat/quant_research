"""Seal and compare completed NAS-only PUBLIC arms without production I/O."""
import argparse
from pathlib import Path
import json
from statistics import median


def bind_checker(root):
    from benchmark_round13_stages import reference
    actual = reference(__file__)
    snapshot = root/('checker-source-'+actual['sha256'][:12]+'.py')
    if not snapshot.exists():
        snapshot.write_bytes(Path(__file__).read_bytes())
    saved = reference(snapshot)
    assert saved['sha256'] == actual['sha256'] and saved['bytes'] == actual['bytes']
    return dict(checker_ref=actual, checker_source_snapshot_ref=saved)


def seal(arm_root):
    from benchmark_round13_stages import producer_manifest, reference, read, save
    from quant_research.continuity.cell_clock import stage_table
    arm_root = arm_root.resolve(strict=True)
    checker = bind_checker(arm_root)
    inputs = read(reference(arm_root/'arm-input.json'))
    measurement = read(reference(arm_root/'measurement.json'))
    canonical = Path(inputs['canonical_root']).resolve(strict=True)
    root = arm_root.parent
    assert canonical == root/'combined-paired-canonical'/measurement['item']/'PUBLIC'
    assert canonical.is_relative_to(root) and canonical != root
    assert measurement['structural_fixture_root'] == str(canonical)
    assert measurement['formal_PUBLIC_calls'] == measurement['financial_replays'] == 0
    assert measurement['engineering_session_CAS_calls'] == 1
    assert measurement['production_SQL_read_only'] is True
    assert measurement['production_write_methods_delegated'] is False
    producers = [Path(p) for p in measurement['producer_roots']]
    producers += [canonical/name for name in ('PUBLIC-request.json', 'PUBLIC-fixture-profile.json',
        'PUBLIC-fixture-acceptance.json', 'policy')]
    producers.append(Path(measurement['fixture_projection_path']))
    assert all(p.resolve().is_relative_to(canonical) for p in producers)
    manifest = producer_manifest(producers)
    all_files = producer_manifest([canonical])
    assert all(Path(row['path']).resolve().is_relative_to(canonical) for row in all_files)
    def save_exact(name, value):
        path = arm_root/name
        if path.exists():
            assert read(reference(path)) == value, 'Partial seal input changed; preserve and STOP'
            return reference(path)
        return save(path, value)

    manifest_ref = save_exact('all-producer-bytes.json', manifest)
    all_ref = save_exact('all-fixture-bytes.json', all_files)
    clock = Path(measurement['actual_timing_clock_root'])
    events = [json.loads(line) for path in clock.glob('spans-*.jsonl')
              for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    timed = [e for e in events if e.get('event') in ('start', 'end')]
    assert timed and all(type(e.get('qpc_ns')) is int for e in timed)
    table = stage_table(clock, start_ns=min(e['qpc_ns'] for e in timed),
        end_ns=max(e['qpc_ns'] for e in timed), cell_id=measurement['item'])
    table_ref = save_exact('stage-table.json', table)
    preserved = arm_root/'preserved'
    preserved.mkdir()
    target = preserved/'PUBLIC'
    assert target.resolve().is_relative_to(root) and not target.exists()
    # This exact checked test subtree is the sole moved directory.
    canonical.rename(target)
    for row in all_files:
        relative = Path(row['path']).relative_to(canonical)
        actual = reference(target/relative)
        assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
    result = dict(schema='round13_PUBLIC_read_reuse_sealed_arm', status='passed',
        arm=measurement['arm'], item=measurement['item'], phase='PUBLIC',
        measurement_ref=reference(arm_root/'measurement.json'),
        producer_manifest_ref=manifest_ref, all_fixture_manifest_ref=all_ref,
        stage_table_ref=table_ref, original_canonical_root=str(canonical),
        preserved_root=str(target), files_preserved=len(all_files),
        production_SQL_calls=0, production_writes=0, financial_replays=0)
    assert reference(__file__) == checker['checker_ref']
    return save(arm_root/'sealed.json', dict(result, **checker))


def compare(paths, output, *, compatibility=False):
    from benchmark_round13_stages import reference, read, save, exact
    output.mkdir(exist_ok=False)
    checker = bind_checker(output)
    arms = [read(reference(path)) for path in paths]
    assert len(arms) in (2, 4, 6)
    if compatibility:
        assert len(arms) == 2
    assert [a['arm'] for a in arms] == list('ABBAAB')[:len(arms)]
    assert all(a['item'] == arms[0]['item'] and a['status'] == 'passed' for a in arms)
    pairs = []
    for offset in range(0, len(arms), 2):
        pair = {a['arm']: a for a in arms[offset:offset+2]}
        a, b = pair['A'], pair['B']
        am, bm = read(a['measurement_ref']), read(b['measurement_ref'])
        ap, bp = read(am['input_protocol_ref']), read(bm['input_protocol_ref'])
        # This spec field selects the B implementation, not a fixture input.
        # Keep both original refs visible; every other input field must match.
        implementation_refs = [p.pop('R13_3_migrated_binder_ref') for p in (ap, bp)]
        exact(ap, bp, '$.frozen_inputs_and_protocol')
        exact(am['benchmark_ref'], bm['benchmark_ref'])
        exact(am['driver_ref'], bm['driver_ref'])
        code_a, code_b = (dict(m['actual_executed_code_identity']) for m in (am, bm))
        implementation = ('continuity/session.py', 'continuity/models/period_aer.py',
                          'continuity/models/period_aer_binder.py', 'continuity/delivery.py')
        executed_implementation = []
        for measurement, code in ((am, code_a), (bm, code_b)):
            for row in measurement['executed_source_snapshots']:
                assert reference(row['snapshot_ref']['path']) == row['snapshot_ref']
            declared = {Path(row['actual_ref']['path']).relative_to(Path.cwd()/'src/quant_research').as_posix():
                        row['actual_ref']['sha256'] for row in measurement['executed_source_snapshots']
                        if Path(row['actual_ref']['path']).is_relative_to(Path.cwd()/'src/quant_research')}
            selected = {key: code.pop(key) for key in implementation if key in code and key in declared}
            exact(selected, declared, '$.executed_implementation_matches_snapshot')
            executed_implementation.append(selected)
        exact(code_a, code_b, '$.unchanged_executed_code')
        exact(am['gate_protocol'], bm['gate_protocol'])
        left, right = read(a['producer_manifest_ref']), read(b['producer_manifest_ref'])
        if left != right:
            first = next(((x, y) for x, y in zip(left, right) if x != y), None)
            save(output/'first-producer-difference.json', dict(first=first,
                A_files=len(left), B_files=len(right)))
        exact(left, right, '$.all_producer_bytes')
        counts = dict(nodes=0, leaves=0)
        for row in left:
            if Path(row['path']).suffix.lower() != '.json':
                continue
            values = []
            for arm in (a, b):
                relative = Path(row['path']).relative_to(Path(arm['original_canonical_root']))
                path = Path(arm['preserved_root'])/relative
                actual = reference(path)
                assert actual['sha256'] == row['sha256'] and actual['bytes'] == row['bytes']
                values.append(read(actual))
            exact(*values, path=row['path'], counts=counts)
        at, bt = read(a['stage_table_ref']), read(b['stage_table_ref'])
        ac, bc = at['counters']['session_materializations'], bt['counters']['session_materializations']
        ratio = am['wall_seconds']/bm['wall_seconds']
        pairs.append(dict(pair=offset//2+1, order=''.join(z['arm'] for z in arms[offset:offset+2]),
            A_seconds=am['wall_seconds'], B_seconds=bm['wall_seconds'], A_over_B=ratio,
            B_over_A=bm['wall_seconds']/am['wall_seconds'],
            A_CPU_seconds=am['CPU_seconds'], B_CPU_seconds=bm['CPU_seconds'],
            A_materializations=ac, B_materializations=bc,
            A_catalog_queries=sum(z['catalog_queries'] for z in am['fixture_catalog_operations']),
            B_catalog_queries=sum(z['catalog_queries'] for z in bm['fixture_catalog_operations']),
            A_model_ref=am['model_ref'], B_model_ref=bm['model_ref'],
            declared_B_implementation_refs=implementation_refs,
            executed_implementation_refs=executed_implementation,
            typed_counts=counts, producer_files=len(left), all_fields_exact=True,
            B_faster=bm['wall_seconds'] < am['wall_seconds'], B_materializations_within_target=bc<=3))
    passed = (len(pairs)==3 and median(p['A_over_B'] for p in pairs)>=1.10
        and all(p['B_faster'] and p['B_materializations_within_target'] for p in pairs))
    if compatibility:
        passed = len(pairs) == 1 and all(p['B_over_A'] <= 1.10 and
                 p['B_materializations_within_target'] for p in pairs)
    assert reference(__file__) == checker['checker_ref']
    return save(output/'result.json', dict(schema='round13_PUBLIC_read_reuse_AB', **checker,
        item=arms[0]['item'], pair_count=len(pairs), pairs=pairs,
        paired_median_A_over_B=median(p['A_over_B'] for p in pairs),
        purpose='compatibility_regression' if compatibility else 'performance_change',
        minimum_paired_median_A_over_B=None if compatibility else 1.10,
        maximum_B_over_A=1.10 if compatibility else None,
        every_B_faster_required=not compatibility,
        actual_materializations_maximum=3, passed=passed,
        all_fields_exact=True, formal_PUBLIC_calls=0, new_financial_replays=0,
        whole_cell_speedup_claim=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', type=Path)
    parser.add_argument('--compare', type=Path, nargs='+')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--compatibility-regression', action='store_true')
    args = parser.parse_args()
    result = seal(args.seal) if args.seal else compare(args.compare, args.output,
        compatibility=args.compatibility_regression)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
