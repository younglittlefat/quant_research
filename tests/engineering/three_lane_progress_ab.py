"""Read-only whole-round delivery check against the three original publications."""
import argparse
import json
import os
import time
from pathlib import Path

from quant_research.adapters import placement
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity import delivery, session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session_io import ReadCatalog
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime.observation import observe_process


def account_slices(body, workspace):
    from quant_research.continuity import period_coverage
    from quant_research.continuity.contracts import verify_ref
    plan, _ = period_coverage.load_plan(body['period_plan_ref'], workspace, lane=body['lane'],
                                        started_at=body['started_at'])
    periods = period_coverage.cohorts(plan)
    first_item = body['comparisons'][0]['item_id']
    runs = []
    for cohort in ('continuous', 'cash_start_2020'):
        days = periods[cohort]
        spec, = (s for s in body['comparisons'] if s['item_id'] == first_item and
                 s['window'] == {'start': days[0], 'end': days[-1]})
        reviews = [v['economic_review_ref'] for v in body['deliveries']
                   if v.get('comparison_id') == spec['comparison_id'] and v.get('economic_review_ref')]
        golden = read_json(verify_ref(reviews[-1], workspace))['period_analysis']
        book_store = RunStore(spec['account_root'])
        for role, row in spec['accounts'].items():
            tables, _ = book_store.load_account(row['account_id'], row['identity'], required=True)
            start, cpu = time.perf_counter(), time.process_time()
            result = period_coverage.analyze(tables, row['identity'], plan)
            seconds, cpu_seconds = time.perf_counter()-start, time.process_time()-cpu
            assert result == golden[role], (cohort, role)
            runs.append(dict(cohort=cohort, role=role, seconds=seconds, cpu=cpu_seconds,
                             result=canonical_hash(result)))
    return runs


def published_closeout(body, root):
    from quant_research.continuity.contracts import verify_ref
    receipt = read_json(verify_ref(body['closeout_ref'], root))
    frozen = read_json(verify_ref(receipt['result_ref'], root))
    assert frozen['run_id'] == body['run_id']
    return frozen


def closeout_reads(body, root, catalog, evidence):
    """Measure both source checks and the registered CAS readback in their original order."""
    from quant_research.continuity.documents import collect_documents
    from quant_research.continuity.contracts import verify_ref
    # Recover historical source revisions by their registered hashes.
    refs = delivery._review_source_refs(evidence, root)
    before = time.perf_counter()
    resolved, _ = collect_documents({'lane':body['lane'], 'run_id':body['run_id']}, root, refs)
    scan_seconds = time.perf_counter()-before
    assert {r['sha256'] for r in resolved} == {r['sha256'] for r in refs}
    before = time.perf_counter()
    if hasattr(session, 'verify_closeout_refs'):
        session.verify_closeout_refs(resolved, root)
    else:
        for ref in resolved:
            verify_ref(ref, root)
    prearchive_seconds = time.perf_counter()-before
    before = time.perf_counter()
    objects = catalog.resolve_many(r['sha256'] for r in refs)
    readback_seconds = time.perf_counter()-before
    assert set(objects) == {r['sha256'] for r in refs}
    return dict(scan_seconds=scan_seconds, prearchive_seconds=prearchive_seconds,
                readback_seconds=readback_seconds, paths=len(resolved),
                objects=len(objects), refs=canonical_hash(resolved), archive=canonical_hash(list(objects)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', choices=['trend-disagreement', 'aer-core-offense', 'fire-dividend-decomposition'])
    parser.add_argument('output', type=Path)
    parser.add_argument('--account-slices', action='store_true')
    parser.add_argument('--closeout-reads', action='store_true')
    args = parser.parse_args()
    root = Path.cwd()
    run = 'research-' + args.run + '-20261118'
    nas = Path('//FNOS/backtesting_archive/quant_research')
    assert args.output.resolve().is_relative_to((nas/'tests/three-lane-performance-20261118').resolve())
    assert not args.output.exists()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    original = read_json(nas/'research'/run/'closeout-output.json')
    lane = original['lane']
    catalog = ReadCatalog()
    ledger = MySQLResearchLedger(lane, workspace=root, store=catalog)
    placed = placement.apply()
    body, revision = catalog.get('research_session', lane+'/'+run)
    assert canonical_hash(body) == revision and body['status'] == 'completed'
    expected = read_json(nas/'research'/run/('progress-final-v2-output.json' if lane=='adaptive_etf_rotation' else 'progress-final.json'))
    frozen = published_closeout(body, root)
    assert expected == frozen['delivery_progress'] and expected['period_coverage']['completed'] == 40 and expected['ready']
    if args.closeout_reads:
        from quant_research.adapters import central
        from quant_research.continuity import documents
        with observe_process() as resources:
            record = closeout_reads(body, root, catalog, frozen['evidence_refs'])
        assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes'] <= 8*2**30
        write_json(args.output, dict(run=run, resources=resources, placement=placed, **record,
                                     code={m.__name__:file_hash(m.__file__) for m in (central,documents,session)}))
        return
    del frozen
    body = session.materialize_session_body(body, root)
    if args.account_slices:
        from quant_research.continuity import period_coverage
        with observe_process() as resources:
            rows = account_slices(body, root)
        assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes'] <= 8*2**30
        write_json(args.output, dict(run=run, seconds=sum(r['seconds'] for r in rows), rows=rows,
                                     resources=resources, source=file_hash(period_coverage.__file__), placement=placed))
        return
    with catalog.connection() as con, con.cursor() as cursor:
        state, head, seq = ledger._read(cursor)
    before = time.perf_counter()
    cpu = time.process_time()
    with observe_process() as resources:
        result = delivery.progress(body, state, root, store=catalog)
    seconds = time.perf_counter()-before
    refs = result.pop('evidence_refs')
    if result != expected:
        differing = [name for name in set(expected) | set(result) if expected.get(name) != result.get(name)]
        errors = [(row.get('item_id'), row['errors'][:2]) for row in result['candidates'] if row['errors']]
        write_json(args.output.with_suffix('.failed.json'), dict(differing=differing, errors=errors,
                   seconds=seconds, expected=canonical_hash(expected), observed=canonical_hash(result)))
        raise AssertionError((run, differing, errors[:2]))
    assert len(result['candidates']) == 40
    assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes'] <= 8*2**30
    record = dict(run=run, seconds=seconds, cpu=time.process_time()-cpu, resources=resources,
                  authority_revision=revision, head=head, sequence=seq, python=os.sys.version,
                  source=file_hash(delivery.__file__), placement=placed, result=canonical_hash(result),
                  evidence=canonical_hash(refs), evidence_count=len(refs))
    write_json(args.output, record)
    print(json.dumps(record, ensure_ascii=True))


if __name__ == '__main__':
    main()
