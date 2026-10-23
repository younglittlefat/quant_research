"""Original archive API recovery, after the full isolated downstream chain.

Only missing original evidence objects are registered. Research streams,
sessions, Source, financial execution and PUBLIC are never written here.
"""
import argparse
import json
from pathlib import Path
import time
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_all_lane_history import ReadOnlyLedger
from round13_fixture_storage import NASFixtureStore, ReadOnlyProduction, fixture_output_root
import round13_fixture_storage as fixture_storage
import round13_lane_recovery_batch as batch
from round13_native_history import hard_rules, original_source_preflight
from round13_original_account_recovery import materialized_spec, original_json
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import delivery, period_coverage as pc
from quant_research.continuity.contracts import verify_ref
from quant_research.core.nas_paths import resolved_nas_unc


def recover(queue_path, bytes_path, cell_key, root, fixture_root):
    started = time.perf_counter()
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    fixture_output_root(fixture_root)
    assert not fixture_root.exists()
    root.mkdir(parents=True)
    (root/'executed-original-evidence-recovery.py').write_bytes(Path(__file__).read_bytes())
    queue_ref, bytes_ref = reference(queue_path), reference(bytes_path)
    queue, recovered = read(queue_ref), read(bytes_ref)
    audit = read(queue['audit_ref']); body = read(audit['body_ref'])
    rules = hard_rules(Path(queue['audit_root']).parents[2])
    original_refs = [row['original_ref'] for row in recovered['rows']]
    source_refs = [row['source_ref'] for row in recovered['rows']]
    assert len({ref['sha256'] for ref in original_refs})==len(original_refs)>0
    for original, source in zip(original_refs, source_refs):
        assert source['sha256']==original['sha256'] and reference(source['path'])==source
        assert resolved_nas_unc(source['path']) is not None
    selected = [item for item in queue['items'] if item['cell_key']==cell_key]
    assert len(selected)==1
    cid = selected[0]['comparison_id']
    production, original_store = ReadOnlyProduction(), central.CentralStore
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        ledger = ReadOnlyLedger(body['lane'], workspace=workspace, store=production)
        before = ledger.status()
        live, revision = production.get('research_session', body['lane']+'/'+body['run_id'])
        assert live==body and revision==audit['production_session_revision']
        spec = materialized_spec(next(row for row in body['comparisons'] if row['comparison_id']==cid), workspace)
        qualified = read(queue['ordered_inventory_classification_ref'])
        metadata = read(qualified['ordered_inventory_diagnosis_ref'])
        checks = next(row for row in metadata['rows'] if row['cell_key']==cell_key)['original_review_checks']
        review_ref = [row['original_review_ref'] for row in checks
                      if row['comparison_id']==cid and row['passed']][-1]
        review = original_json(review_ref, workspace)
    assert not Path(spec['account_root']).exists(), 'Fixture must not write a declared production account root'
    frozen_hashes = {str(Path(ref['path']).resolve()): ref['sha256'] for ref in review['account_refs']}
    frozen = {role:dict(account_id=account['account_id'], manifest_sha256=frozen_hashes[
        str((Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json').resolve())])
        for role, account in spec['accounts'].items()}
    fixture = NASFixtureStore(fixture_root, body, revision, production=production)

    def downstream(store, work, out):
        out.mkdir(parents=True)
        with patch.object(central, 'CentralStore', lambda *a, **k: store), central.read_evidence_operation():
            for original, source in zip(original_refs, source_refs):
                assert verify_ref(original, work).read_bytes()==Path(source['path']).read_bytes()
            plan = pc.load_plan(body['period_plan_ref'], work, lane=body['lane'], started_at=body['started_at'])
            recovery = delivery._account_readback_root(work, body['run_id'])
            assert resolved_nas_unc(recovery) is not None
            if work==fixture_root:
                assert recovery.resolve().is_relative_to(fixture_root.resolve())
            restored = delivery.inspect_accounts(spec, frozen_refs=frozen, workspace=work,
                recovery_root=recovery, restore_missing_root=True, summary_version=2, period_plan=plan[0])
            assert restored['complete'] and not restored['errors']
            observed, eligible, _ = delivery.inspect_comparison(spec, body, before['state'], work, loaded_period_plan=plan)
            assert eligible and observed['complete'] and not observed['errors']
            reader_exact = exact(restored, observed)
            accepted = delivery.verify_review(review_ref, spec, observed, work)
            fields_exact = exact({key:review[key] for key in observed if key in review},
                                 {key:observed[key] for key in observed if key in review})
            row = dict(comparison_id=cid, candidate_id=spec['candidate_id'], backtested=observed['backtested'],
                comparable=True, economic_review=True, cohorts=observed['cohorts'],
                period_accounts={role:dict(opening_cash_start=account['opening_cash_start'],
                    calendar_sha256=account['periods']['continuous']['calendar_sha256'])
                    for role, account in observed['period_analysis'].items()})
            coverage, refs = pc.progress(body, [spec], [row], work, loaded_plan=plan)
            assert coverage['planned']==audit['planned'] and coverage['completed']==1 and not coverage['errors']
        return dict(reader_exact=reader_exact, original_review_all_fields_exact=fields_exact,
            accepted_evidence=len(accepted), observed_ref=save(out/'actual-observed.json', observed),
            coverage_ref=save(out/'original-period-check.json', dict(coverage=coverage, source_refs=refs)))

    cids = {row['comparison_id'] for row in queue['items']}
    fixture_started = time.perf_counter()
    fixture_archive = fixture.archive_evidence(source_refs, workspace)
    fixture_preflight = fixture_root/'full-batch-prerequisites'; fixture_preflight.mkdir()
    with patch.object(central, 'CentralStore', lambda *a, **k: fixture), \
         patch.object(fixture_storage, 'ReadOnlyProduction', lambda: fixture), \
         patch.object(batch, 'ReadOnlyProduction', lambda: fixture):
        fixture_sources = original_source_preflight(fixture_preflight, body, cids)
        fixture_prerequisites = batch.original_review_prerequisites(fixture_preflight, body, cids)
    fixture_result = downstream(fixture, fixture_root, fixture_root/'all-downstream')
    assert fixture.body==body and fixture.revision==revision and not fixture.business_write_barriers
    fixture_ref = save(fixture_root/'complete-chain-proof.json', dict(
        archive=fixture_archive, all_batch_sources_ref=fixture_sources,
        all_batch_review_prerequisites_ref=fixture_prerequisites, downstream=fixture_result,
        financial_calls=0, production_SQL_writes=0, elapsed_seconds=time.perf_counter()-fixture_started))
    assert all(not production.object_registered(ref['sha256']) for ref in original_refs)
    production_started = time.perf_counter()
    archive = original_store().archive_evidence(source_refs, workspace)
    archive_ref = save(root/'original-archive-receipt.json', dict(
        archive=archive, source_refs=source_refs, original_refs=original_refs, fixture_ref=fixture_ref))
    assert archive==fixture_archive
    actual = downstream(production, workspace, root/'all-production-downstream')
    observed_exact = exact(read(fixture_result['observed_ref']), read(actual['observed_ref']))
    after_root = root/'all-batch-prerequisites-after'; after_root.mkdir()
    sources_after = original_source_preflight(after_root, body, cids)
    prerequisites_after = batch.original_review_prerequisites(after_root, body, cids)
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        current, current_revision = production.get('research_session', body['lane']+'/'+body['run_id'])
        assert current==body and current_revision==revision and ledger.status()==before
    result = dict(schema='original_source_hash_archive_registration_recovery',
        status='passed_complete_fixture_then_original_archive_API_and_actual_downstream',
        queue_ref=queue_ref, recovered_bytes_ref=bytes_ref, fixture_ref=fixture_ref,
        original_archive_receipt_ref=archive_ref, actual_downstream=actual,
        fixture_and_production_all_fields_exact=observed_exact,
        all_batch_sources_after_ref=sources_after, all_batch_review_prerequisites_after_ref=prerequisites_after,
        registered_original_objects=len(original_refs), registered_original_bytes=recovered['bytes'],
        research_ledger_writes=0, research_session_writes=0, Source_changes=0,
        financial_calls=0, PUBLIC_calls=0, normal_samples_added=0, original_refs_rewritten=0,
        hard_rules=rules, production_recovery_seconds=time.perf_counter()-production_started,
        total_elapsed_seconds=time.perf_counter()-started, adopted_to_status=False)
    save(root/'result.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('queue', 'bytes', 'root', 'fixture-root'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--cell-key', required=True)
    args = parser.parse_args()
    recover(args.queue, args.bytes, args.cell_key, args.root, args.fixture_root)
