"""Read one authoritative old comparison; every diagnostic output stays on NAS."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import time
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--restore-original-books', action='store_true',
                        help='Original low-level reader, independent NAS fixture only; no production adoption')
    parser.add_argument('--current-caller-after-prepared-mirror', action='store_true')
    args = parser.parse_args()
    from round13_fixture_storage import ReadOnlyProduction, fixture_output_root
    from benchmark_round13_stages import reference, save, exact
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger, session, delivery
    from quant_research.continuity.campaign_delivery import comparison_spec
    from quant_research.continuity.contracts import verify_ref, runtime_identity
    from quant_research.core.experiment import canonical_hash

    output = fixture_output_root(args.output)
    output.mkdir(exist_ok=False)
    code_ref = reference(__file__)
    snapshot = output/'executed-diagnostic.py'
    snapshot.write_bytes(Path(__file__).read_bytes())
    assert reference(snapshot)['sha256'] == code_ref['sha256']
    workspace = Path.cwd().resolve()
    production = ReadOnlyProduction()

    class Ledger(central_ledger.MySQLResearchLedger):
        @contextmanager
        def _transaction(self):
            with self.store.connection() as connection, connection.cursor() as cursor:
                yield cursor

        def _save(self, *args, **kwargs):
            raise AssertionError('Diagnostic cannot save production ledger state')

    started = time.perf_counter()
    with patch.object(central, 'CentralStore', lambda *a, **k: production), \
            central.read_evidence_operation():
        ledger = Ledger('adaptive_etf_rotation', workspace=workspace, store=production)
        status = ledger.status()
        body, revision = production.get('research_session',
            'adaptive_etf_rotation/research-period-aer-20261006')
        assert canonical_hash(body) == revision
        compact_ref = save(output/'original-compact-session.json', body)
        wanted = 'campaign:37d169ad7aa09705220763a7c1df412d401a4e7d3aa97c1460b2c94825bffeb5:A196-01'
        selected = [row for row in body['comparisons'] if row['comparison_id'] == wanted]
        assert len(selected) == 1
        spec = deepcopy(selected[0])
        if 'accounts_digest' in spec:
            accounts = session._workload_accounts(spec, workspace)
            spec = {**{k: v for k, v in spec.items() if k != 'accounts_digest'}, 'accounts': accounts}
        save(output/'original-full-comparison.json', spec)
        current = comparison_spec(status['state'], spec['plan_ref'], spec['workload_ref'],
                                  spec['account_root'], workspace)
        typed = exact(current, spec)
        # Origin exists, so the current original caller cannot choose a local
        # recovery writer. Do not run this diagnostic on a different namespace.
        origin = Path(body.get('origin_workspace', body['runtime_location']['workspace']))
        assert origin.exists() and not Path(spec['account_root']).exists()
        read_workspace = output if args.current_caller_after_prepared_mirror else workspace
        observed, eligible, evidence = delivery.inspect_comparison(spec, body, status['state'], read_workspace)
        observed_ref = save(output/'current-original-observed.json', observed)
        reviews = []
        for row in body['deliveries']:
            if row.get('comparison_id') == wanted and row.get('economic_review_ref'):
                ref = row['economic_review_ref']
                value = json.loads(verify_ref(ref, workspace).read_bytes())
                reviews.append(dict(original_ref=ref, original_review=value))
        save(output/'original-reviews.json', reviews)
        restoration = None
        if args.restore_original_books:
            assert reviews and all(row['original_review']['summary_version'] == 2 for row in reviews)
            hashes = {ref['path']: ref['sha256']
                      for ref in reviews[0]['original_review']['account_refs']}
            frozen = {}
            for role, account in spec['accounts'].items():
                manifest = str(Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json')
                assert manifest in hashes
                frozen[role] = dict(account_id=account['account_id'], manifest_sha256=hashes[manifest])
            from quant_research.continuity.period_coverage import load_plan
            plan, _ = load_plan(body['period_plan_ref'], workspace,
                                lane=body['lane'], started_at=body['started_at'])
            restore_tick = time.perf_counter()
            recovery_root = (output/'artifacts/research-sessions'/body['run_id']/'readback'
                             if args.current_caller_after_prepared_mirror else output/'NAS-original-readback')
            restored = delivery.inspect_accounts(spec, frozen_refs=frozen, workspace=workspace,
                recovery_root=recovery_root, restore_missing_root=True,
                summary_version=2, period_plan=plan)
            restored_ref = save(output/'original-reader-restored-observed.json', restored)
            assert restored['complete'] and not restored['missing_roles'] and not restored['errors']
            counts, review_outcomes = [], []
            for row in reviews:
                original = row['original_review']
                expected = {key: original[key] for key in restored if key in original}
                actual = {key: restored[key] for key in expected}
                # New empty implementation_status was introduced before this
                # repair. It is compared in full in the current A/B, never
                # invented as a field of the older preserved producer.
                assert set(restored)-set(expected) <= {'implementation_status'}
                if 'implementation_status' not in expected:
                    assert restored['implementation_status'] == {}
                try:
                    count = exact(expected, actual)
                    delivery.verify_review(row['original_ref'], spec, restored, workspace)
                    counts.append(count)
                    review_outcomes.append(dict(ref=row['original_ref'], passed=True, typed_counts=count))
                except (AssertionError, KeyError, ValueError, OSError) as exc:
                    review_outcomes.append(dict(ref=row['original_ref'], passed=False,
                                                preserved_difference=str(exc)))
            save(output/'original-review-outcomes.json', review_outcomes)
            assert counts, 'No original review passed the unchanged verifier'
            restoration = dict(status='passed_original_books_and_original_any_review_requirement',
                observed_ref=restored_ref, roles=len(spec['accounts']),
                unique_NI=len({a['account_id'] for a in spec['accounts'].values()}),
                reviews_verified=len(counts), preserved_review_outcomes=review_outcomes, typed_counts=counts,
                original_low_level_reader_no_src_change=True,
                wall_seconds=time.perf_counter()-restore_tick,
                production_Central_writes=0, financial_replays=0)
            if args.current_caller_after_prepared_mirror:
                files = {str(p): reference(p) for p in recovery_root.rglob('*') if p.is_file()}
                tick = time.perf_counter()
                current_observed, current_eligible, _ = delivery.inspect_comparison(
                    spec, body, status['state'], output)
                current_ref = save(output/'current-caller-after-prepared-mirror.json', current_observed)
                current_exact = exact(restored, current_observed)
                assert current_observed['complete'] and current_eligible
                for name, ref in files.items():
                    assert reference(name) == ref, 'Readonly caller changed a prepared original file'
                restoration['current_caller'] = dict(observed_ref=current_ref, eligible=current_eligible,
                    all_current_fields_exact=current_exact, no_prepared_file_writes=True,
                    automatic_recovery_allowed=False, retained_origin_exists=origin.exists(),
                    existing_original_logical_root_unchanged=True, wall_seconds=time.perf_counter()-tick,
                    prepared_files=len(files))
        after_body, after_revision = production.get('research_session',
            'adaptive_etf_rotation/research-period-aer-20261006')
        assert after_revision == revision and after_body == body
        result = dict(schema='native_original_account_retrieval_diagnosis',
            status='diagnosed_original_missing_root', item=spec['item_id'], comparison_id=wanted,
            production_Source=status['state']['active_version'], production_session_revision=revision,
            original_compact_body_ref=compact_ref, original_spec_ref=reference(output/'original-full-comparison.json'),
            observed_ref=observed_ref, eligible=eligible, missing_roles=observed['missing_roles'],
            errors=observed['errors'], original_review_count=len(reviews),
            restoration=restoration,
            origin_exists=origin.exists(), account_root_exists=False,
            original_current_comparison_exact=typed,
            actual_runtime=runtime_identity(), diagnostic_ref=code_ref,
            diagnostic_snapshot_ref=reference(snapshot),
            delivery_source_ref=reference(delivery.__file__),
            wall_seconds=time.perf_counter()-started,
            production_business_writes=0, financial_replays=0, source_or_path_rules_changed=False)
        save(output/'result.json', result)
        print(json.dumps(dict(status=result['status'], wall_seconds=result['wall_seconds'],
            missing_roles=result['missing_roles'], errors=result['errors'],
            result_ref=reference(output/'result.json'))), flush=True)


if __name__ == '__main__':
    main()
