"""One saved AER review binding; all external stage dependencies use its spec."""
from pathlib import Path
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import build_review


BINDER_PORT = 1
ref = session.reference


def bind(ctx, *, lane, run_id, tag, adoption_path, archive_path, output_root):
    from quant_research.continuity.cell_spec import nas_output, pinned
    root, output = ctx.workspace, nas_output(output_root)
    archive = ctx.function('public_archive')
    ref = session.reference
    started = time.perf_counter()
    assert tag and tag.isalnum()
    adoption, archived = read_json(adoption_path), read_json(archive_path)
    assert adoption['status'] == archived['status'] == 'passed'
    assert archived['proof_ref'] == ref(adoption_path)
    rows = adoption['binding_rows']
    assert rows and len({r['comparison_id'] for r in rows}) == len(rows)
    assert adoption['lane'] == lane and adoption['run_id'] == run_id
    evidence_ref = ref(Path(__file__))
    saved_identity = ctx.parameters.get('saved_binder_output_identity_ref')
    if saved_identity is not None:
        assert ctx.spec['purpose'] == 'engineering_fixture'
        pinned(saved_identity)
        evidence_ref = {key: saved_identity[key] for key in ('path', 'sha256')}
    evidence = [evidence_ref, ref(adoption_path), ref(archive_path)]
    all_evidence = list(evidence)
    dest = output/(tag+'-complete-actual-binding')
    assert not dest.exists(), 'Inspect saved prepared/committed state; no automatic retry.'
    store = CentralStore()
    ledger = MySQLResearchLedger(lane, workspace=root, store=store)
    state = ledger.status()['state']
    ledger._preflight(state)
    # The original API still freshly verifies the complete inventory. Preparing
    # one review needs its selected workload, not all historical account data.
    with session.readonly_session_reads():
        body, _, _ = session.load_session(ledger, state=state, materialize_accounts=False)
        assert body['run_id'] == run_id and body['status'] == 'active'
        assert body['scope'] == 'historical_supplement' and not state['lease']
        specs = {s['comparison_id']: s for s in body['comparisons']}
        tags = {r['comparison_id']+':'+tag+'-parent-actual-review' for r in rows}
        assert not any(r.get('item_id') in tags for r in body['deliveries'])
        pending, completed = [], []
        dest.mkdir()
        with session.session_scope(ledger) as timer:
            with timer.stage(tag+'_actual_review_preparation'):
                for r in rows:
                    spec = specs[r['comparison_id']]
                    if 'accounts_digest' in spec:
                        accounts = session._workload_accounts(spec, root)
                        spec = {**{k: v for k, v in spec.items() if k != 'accounts_digest'},
                                'accounts': accounts}
                    assert {k: v['account_id'] for k, v in spec['accounts'].items()} == r['role_account_ids']
                    summary = read_json(verify_ref(r['summary_ref'], root))
                    assert summary['item'] == r['item'] and summary['cohort'] == r['cohort']
                    assert summary['comparison_id'] == r['comparison_id']
                    assert summary['complete'] and summary['eligible'] and not summary['errors']
                    observed = read_json(verify_ref(summary['observed_ref'], root))
                    assert observed['complete'] and not observed['errors']
                    analysis = read_json(verify_ref(r['analysis_ref'], root))
                    report = verify_ref(r['review_ref'], root)
                    assert report.suffix == '.md'
                    row_evidence = [*evidence, r['summary_ref'], r['analysis_ref'],
                        summary['result_ref'], summary['observed_ref'], *r['evidence_refs']]
                    folder = dest/r['item']/r['cohort']
                    review = build_review(spec, report_ref=r['review_ref'], analysis=analysis,
                        evidence_refs=row_evidence, output=folder/'economic-review.json',
                        workspace=root, observed=observed)
                    pending.append({'item_id': r['comparison_id']+':'+tag+'-parent-actual-review',
                        'comparison_id': r['comparison_id'], 'classification': 'inherited',
                        'status': 'completed', 'result_ref': summary['result_ref'], 'economic_review_ref': review})
                    completed.append({'item': r['item'], 'cohort': r['cohort'],
                        'comparison_id': r['comparison_id'], 'review_ref': review,
                        'roles': len(spec['accounts']), 'pairs': len(observed['comparisons'])})
                    all_evidence.extend([*row_evidence[3:], r['review_ref'], review])
    # No readonly cache or connection crosses the original mutation API.
    with session.session_scope(ledger) as timer:
        with timer.stage(tag+'_fresh_raw_review_binding'):
            tick = time.perf_counter()
            result = session.record_deliveries(ledger, deliveries=pending)
            elapsed = time.perf_counter()-tick
            assert len(result) == len(rows)
            with session.readonly_session_reads():
                after, _, _ = session.load_session(ledger)
                assert after['started_at'] == body['started_at']
                # Same original comparison equality, using the verified compact
                # representation after the full fresh post-API materialization.
                assert session.stored_session_body(after, root)['comparisons'] == body['comparisons']
            write_json(dest/'result.json', {'status': 'passed', 'bindings': completed,
                'actual_reviewed_comparisons': len(rows), 'new_funds': 0,
                'record_deliveries_seconds': elapsed, 'whole_history_complete': False,
                'scientific_promotion': False, 'prepared_from_saved_material_then_fresh_raw_API_verified': True})
        with timer.stage(tag+'_review_binding_archive'):
            readback = Path(store.archive_root)/'quant_research/period_readbacks/all-lane-period-coverage-20261006'/(tag+'-complete-binding')
            assert str(readback).startswith('\\\\') and not readback.exists()
            readback.parent.mkdir(parents=True, exist_ok=True)
            archive(store, [*all_evidence, ref(dest/'result.json')],
                    readback, output/(tag+'-complete-binding-archive.json'),
                    {'actual_reviews': len(rows), 'new_funds': 0, 'proof_ref': ref(dest/'result.json')})
    print({'status': 'passed', 'actual_reviews': len(rows), 'seconds': time.perf_counter()-started}, flush=True)
