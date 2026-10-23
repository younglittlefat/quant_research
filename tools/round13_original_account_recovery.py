"""Explicit NAS account retrieval through unchanged original lane readers.

No financial execution, session mutation, PUBLIC or local account output is
available. This is Root's historical-proof orchestration, not a new engine.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
from unittest.mock import patch

from benchmark_round13_stages import exact
from round13_all_lane_history import ReadOnlyLedger, TASKS
from round13_fixture_storage import ReadOnlyProduction
from round13_native_history import hard_rules, original_source_preflight
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import delivery, period_coverage as pc, session
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


def original_json(ref, workspace):
    return json.loads(verify_ref(ref, workspace).read_bytes())


def materialized_spec(compact, workspace):
    if 'accounts_digest' not in compact:
        return compact
    return {**{k:v for k,v in compact.items() if k!='accounts_digest'},
            'accounts': session._workload_accounts(compact, workspace)}


def restore_one(audit_root, label, comparison_id, root):
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    started = time.perf_counter()
    phases = {}
    rules = hard_rules(audit_root.parents[2])
    audit_ref = reference(audit_root/'audit-summary.json')
    audit = read(audit_ref)
    classification_ref = reference(audit_root/'four-way-classification.json')
    classification = read(classification_ref)
    assert audit['lane'] == classification['lane'] == label
    selected = [r for r in classification['rows']
                if r['classification']=='NAS_recoverable' and any(
                    s['comparison_id']==comparison_id for s in r['registered_comparisons'])]
    assert len(selected) == 1
    cell = selected[0]
    save(root/'invocation.json', dict(author='/root', started_at=datetime.now().astimezone().isoformat(),
        code_ref=reference(__file__), audit_ref=audit_ref, classification_ref=classification_ref,
        comparison_id=comparison_id, cell_key=cell['cell_key'], financial_calls_authorized=False,
        production_mutations_authorized=False, automatic_retry=False))
    production = ReadOnlyProduction()
    lane, run_id, denominator = TASKS[label]
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        ledger = ReadOnlyLedger(lane, workspace=workspace, store=production)
        status = ledger.status()
        assert status == read(audit['ledger_ref'])
        body, revision = production.get('research_session', lane+'/'+run_id)
        assert body == read(audit['body_ref']) and revision == audit['production_session_revision']
        spec = materialized_spec(next(s for s in body['comparisons']
                                     if s['comparison_id']==comparison_id), workspace)
        if spec.get('kind') == 'campaign':
            from quant_research.continuity.campaign_delivery import comparison_spec
            current = comparison_spec(status['state'], spec['plan_ref'], spec['workload_ref'],
                                      spec['account_root'], workspace)
        else:
            current = delivery.comparison_spec(status['state'], spec['trial_id'],
                spec['account_root'], spec['accounts'], spec['candidate_role'])
        spec_exact = exact(current, spec)
        spec_ref = save(root/'original-full-comparison.json', spec)
        plan = pc.load_plan(body['period_plan_ref'], workspace, lane=lane, started_at=body['started_at'])
        ids, _ = pc.load_scope(body, plan[0], workspace)
        aliases, _ = pc.definition_bindings(body, plan[0], workspace)
        native_id = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
        days = pc.cohorts(plan[0])[cell['cohort']]
        assert native_id == cell['candidate_id'] and native_id in ids
        assert spec['window'] == dict(start=days[0], end=days[-1])
        assert cell['original_source_exception'] is None
        # The AER FiniteC889 STOP showed why a one-cell check is insufficient.
        # Inspect original execution identities across this definition's saved
        # completed cohorts before restoring any books. Conflicts stay STOP;
        # no engine names or other identity fields are normalized here.
        signatures = []
        completed_ids = {d.get('comparison_id') for d in body['deliveries']
                         if d.get('status')=='completed' and d.get('economic_review_ref')}
        windows = pc.cohorts(plan[0])
        for compact in body['comparisons']:
            other_native = aliases.get(compact['candidate_id'], {}).get(
                'inventory_candidate_id', compact['candidate_id'])
            if other_native != native_id or compact['comparison_id'] not in completed_ids:
                continue
            matched = [c for c,d in windows.items()
                       if compact['window']==dict(start=d[0], end=d[-1])]
            if not matched:
                continue
            assert len(matched) == 1
            other = materialized_spec(compact, workspace)
            signature, _ = pc._period_execution_signature(body, other, windows[matched[0]], workspace)
            signatures.append(dict(comparison_id=other['comparison_id'], cohort=matched[0], signature=signature))
        signature_ref = save(root/'original-cross-cohort-signature-preflight.json', dict(
            rows=signatures, original_function_ref=reference(pc.__file__),
            identity_fields_rewritten=0, production_SQL_writes=0))
        assert signatures and len({r['signature'] for r in signatures}) == 1, (
            'Original cross-cohort identity STOP before books; explicit diagnosis required', signature_ref)
        # Source prerequisites precede account copies. No path substitution or
        # automatic archive registration is performed by this operation.
        source_preflight = original_source_preflight(root, body, {comparison_id})
        phases['scope_spec_and_source_preflight'] = time.perf_counter()-started
        reviews = [d['economic_review_ref'] for d in body['deliveries']
                   if d.get('comparison_id')==comparison_id and d.get('economic_review_ref')]
        originals = [(ref, original_json(ref, workspace)) for ref in reviews]
        assert originals
        frozen = None
        for _, document in originals:
            if document.get('comparison_sha256') != canonical_hash(spec):
                continue
            hashes = {str(Path(r['path']).resolve()): r['sha256'] for r in document['account_refs']}
            proposal = {}
            for role, account in spec['accounts'].items():
                logical = str((Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json').resolve())
                if logical in hashes:
                    proposal[role] = dict(account_id=account['account_id'], manifest_sha256=hashes[logical])
            if set(proposal) == set(spec['accounts']):
                if frozen is not None:
                    assert proposal == frozen
                frozen = proposal
        assert frozen is not None, 'Original complete review manifest inventory required before restoration'
        recovery_root = delivery._account_readback_root(workspace, run_id)
        assert resolved_nas_unc(recovery_root) is not None
        t = time.perf_counter()
        restored = delivery.inspect_accounts(spec, frozen_refs=frozen, workspace=workspace,
            recovery_root=recovery_root, restore_missing_root=True, summary_version=2, period_plan=plan[0])
        phases['original_explicit_restore_and_inspect'] = time.perf_counter()-t
        restore_ref = save(root/'original-explicit-restorer-observed.json', restored)
        assert restored['complete'] and not restored['missing_roles'] and not restored['errors']
        t = time.perf_counter()
        observed, eligible, _ = delivery.inspect_comparison(spec, body, status['state'], workspace,
                                                           loaded_period_plan=plan)
        phases['actual_original_comparison_reader'] = time.perf_counter()-t
        observed_ref = save(root/'actual-original-reader-observed.json', observed)
        assert eligible and observed['complete'] and not observed['errors']
        observed_exact = exact(restored, observed)
        t = time.perf_counter()
        outcomes, valid = [], []
        for ref, document in originals:
            try:
                delivery.verify_review(ref, spec, observed, workspace)
                counts = exact({k:document[k] for k in observed if k in document},
                               {k:observed[k] for k in observed if k in document})
                outcomes.append(dict(ref=ref, passed=True, exact=counts))
                valid.append(ref)
            except Exception as exc:
                outcomes.append(dict(ref=ref, passed=False, preserved_error=str(exc)))
        assert valid
        phases['original_review_verification'] = time.perf_counter()-t
        declared = Path(spec['account_root'])
        actual_root = declared if declared.exists() else recovery_root/canonical_hash({'root':str(declared)})
        t = time.perf_counter()
        files, unique = {}, {}
        for account in spec['accounts'].values():
            aid = account['account_id']
            if aid in unique:
                assert account['identity'] == unique[aid]
                continue
            unique[aid] = account['identity']
            manifest_path = actual_root/'accounts'/aid/'manifest.json'
            manifest = read(reference(manifest_path))
            assert manifest['identity'] == account['identity']
            files[str(manifest_path)] = reference(manifest_path)
            for table in manifest['tables'].values():
                path = (manifest_path.parent/table['file']).resolve()
                assert path.is_relative_to(manifest_path.parent.resolve())
                ref = reference(path)
                assert ref['sha256'] == table['sha256']
                files[str(path)] = ref
        phases['all_original_manifest_and_table_hashes'] = time.perf_counter()-t
        file_refs = save(root/'all-original-account-file-refs.json', files)
        row = dict(comparison_id=comparison_id, candidate_id=spec['candidate_id'],
            backtested=observed['backtested'], comparable=eligible,
            economic_review=bool(valid), cohorts=observed['cohorts'],
            period_accounts={role:dict(opening_cash_start=a['opening_cash_start'],
                calendar_sha256=a['periods']['continuous']['calendar_sha256'])
                for role,a in observed['period_analysis'].items()})
        t = time.perf_counter()
        coverage, refs = pc.progress(body, [spec], [row], workspace, loaded_plan=plan)
        phases['original_period_checker'] = time.perf_counter()-t
        coverage_ref = save(root/'original-period-check-one-cell.json', dict(coverage=coverage, source_refs=refs))
        assert coverage['planned']==denominator and coverage['completed']==1 and not coverage['errors']
        assert dict(candidate_id=native_id, cohort=cell['cohort']) not in coverage['missing_cohorts']
        after, after_revision = production.get('research_session', lane+'/'+run_id)
        assert after==body and after_revision==revision and ledger.status()==status
    result = dict(schema='round13_original_lane_NAS_account_readback',
        status='passed_original_account_review_and_period_readers', lane=label,
        item=spec.get('item_id', spec.get('name')), comparison_id=comparison_id,
        candidate_id=native_id, cohort=cell['cohort'], cell_key=cell['cell_key'],
        production_Source=audit['source_version'], production_session_revision=revision,
        original_spec_ref=spec_ref, original_spec_all_fields_exact=spec_exact,
        original_restorer_ref=restore_ref, observed_ref=observed_ref,
        restored_and_actual_all_fields_exact=observed_exact,
        original_NI=len(unique), roles=len(spec['accounts']), original_files=len(files),
        all_original_file_refs=file_refs, required_tables=spec.get('required_tables'),
        valid_original_review_refs=valid, preserved_review_outcomes=outcomes,
        original_period_check_ref=coverage_ref, source_preflight_ref=source_preflight,
        original_execution_signature_preflight_ref=signature_ref,
        actual_account_root=str(actual_root), frozen_logical_refs_rewritten=0,
        production_SQL_writes=0, financial_calls=0, new_PUBLIC=0, normal_samples_added=0,
        adopted_to_status=False, stage_seconds=phases, elapsed_seconds=time.perf_counter()-started)
    result['hard_rules'] = rules
    save(root/'result.json', result)
    print(json.dumps({k:result[k] for k in ('status','lane','item','cohort','original_NI',
        'roles','original_files','elapsed_seconds','adopted_to_status')}, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--lane', choices=TASKS, required=True)
    parser.add_argument('--comparison-id', required=True)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    restore_one(args.audit, args.lane, args.comparison_id, args.root)


if __name__ == '__main__':
    main()
