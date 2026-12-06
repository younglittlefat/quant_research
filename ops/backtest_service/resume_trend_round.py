"""Resume a centrally bound trend study. Run as python -m ops.backtest_service.resume_trend_round."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import time

from ops.backtest_service import publish_trend_round as publication
from ops.backtest_service.trend_round_timings import client_stage
from quant_research_backtest_service.protocol import receipt_identity
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.provider_binding import _signed_service_scope
from quant_research.continuity.session import (_pointer, close_session, load_session, prepare_session,
                                               materialize_session_body, reference, verify_workspace_runtime)
from quant_research.continuity.session_io import ReadCatalog
from quant_research.core.experiment import canonical_hash
from quant_research.continuity.provider_binding import _signed_service_spec
from quant_research.continuity.campaign_delivery import final_result
from quant_research_backtest_service.jobs import ACTIVE, FAILED, MySQLJobs
from quant_research_backtest_service.protocol import require, run_id_valid
from quant_research_backtest_service.trend_order_contract import financial_execution

COHORTS = publication.COHORT_ORDER


def service_runs(task_id, plans, jobs, submit=None, *, repair_sha=None):
    """MySQL's existing principal/key unique constraint survives a lost HTTP response."""
    requests = {}
    for cohort in COHORTS:
        plan = plans[cohort]
        require(plan['task_id'] == task_id and financial_execution(plan)['cohort'] == cohort, 'trend_service_plan_differs')
        key = task_id + '-' + cohort.replace('_', '-')
        if repair_sha is not None:
            require(re.fullmatch('[0-9a-f]{64}', repair_sha), 'invalid_trend_repair_digest')
            key = 'repair-' + canonical_hash([task_id, cohort, repair_sha])
        requests[cohort] = dict(trial_id=plan['trial_id'], definition_sha256=plan['definition_sha256'],
                                idempotency_key=key)
    saved = jobs.find_submissions('research', (r['idempotency_key'] for r in requests.values()))

    def checked(cohort, job):
        request = requests[cohort]
        require(job['principal'] == 'research' and job['request_sha256'] == canonical_hash(request)
                and job['plan_sha256'] == canonical_hash(plans[cohort]) and run_id_valid(job['run_id'])
                and job['trial_id'] == request['trial_id'] and job['definition_sha256'] == request['definition_sha256']
                and job['state'] in (*ACTIVE, *FAILED, 'succeeded'), 'trend_existing_job_differs:' + cohort)
        failure = job['failure']
        if failure and job['disclosure'] != 'owner':
            failure = 'execution_failed'
        return {'state': job['state'], 'run_id': job['run_id'], 'failure': failure}

    result = {cohort: checked(cohort, saved[r['idempotency_key']]) if r['idempotency_key'] in saved
              else {'state': 'unsubmitted'} for cohort, r in requests.items()}
    if submit is None or any(row['state'] in FAILED for row in result.values()):
        return result
    for cohort, request in requests.items():
        if result[cohort]['state'] == 'unsubmitted':
            reply = submit(plans[cohort]['build_sha256'], request)
            job = jobs.find_submission('research', request['idempotency_key'])
            require(job is not None and job['run_id'] == reply['run_id'], 'trend_submit_receipt_differs')
            result[cohort] = checked(cohort, job)
            if job['state'] in FAILED:
                break
    return result


def wait_for_service(task_id, plans, jobs, states, *, repair_sha=None):
    ids = {row['run_id'] for row in states.values()}
    while any(row['state'] in ACTIVE for row in states.values()) and not any(
            row['state'] in FAILED for row in states.values()):
        time.sleep(10)
        brief = jobs.states('research', ids)
        require(set(brief) == ids and set(brief.values()) <= {*ACTIVE, *FAILED, 'succeeded'},
                'trend_polled_suite_differs')
        if all(state == 'succeeded' for state in brief.values()) or any(state in FAILED for state in brief.values()):
            states = service_runs(task_id, plans, jobs, repair_sha=repair_sha)
            require(all(row.get('run_id') in ids for row in states.values()), 'trend_polled_run_differs')
    return states


def delivered_suites(ledger, task, folder):
    """Read the currently delivered comparison references, including their pinned signatures."""
    with ledger.store.connection() as connection, connection.cursor() as cursor:
        state, _, _ = ledger._read(cursor)
    task = materialize_session_body(task, ledger.workspace)
    versions = [row for row in state['versions'] if row['sha256'] == task['mandate_sha256']]
    require(len(versions) == 1, 'trend_delivered_mandate_unavailable')
    mandate = versions[0]['mandate']
    transport, plans, runtime, definition = _signed_service_scope(task, mandate, ledger.workspace)
    effective = plans
    if task.get('signed_service_repair'):
        from quant_research.continuity.provider_binding import _signed_service_execution_scope
        transport, effective, _, _ = _signed_service_execution_scope(task, mandate, ledger.workspace)
    expected = len(definition['candidates']) * len(COHORTS)
    comparisons = [spec for spec in task['comparisons'] if spec.get('kind') == 'campaign']
    deliveries = {row['comparison_id']: row for row in task['deliveries']
                  if row.get('status') == 'completed' and row.get('comparison_id')}
    require(len(comparisons) == len(deliveries) == expected and
            len({spec['comparison_id'] for spec in comparisons}) == expected,
            'trend_delivered_comparison_inventory_differs')
    groups = {cohort: [] for cohort in COHORTS}
    for spec in comparisons:
        cohort, service_plan, role, plan, workload = _signed_service_spec(
            spec, mandate, ledger.workspace, plans, runtime, definition)
        require(Path(spec['account_root']).resolve().parent.parent == folder and
                spec['comparison_id'] in deliveries and
                deliveries[spec['comparison_id']]['result_ref']['path'] == spec['result_path'],
                'trend_delivered_comparison_scope_differs')
        result = read_json(verify_ref(deliveries[spec['comparison_id']]['result_ref'], ledger.workspace))
        final_result(spec, ledger.workspace, result=result)
        require(result.get('deployment_allowed') is False and
                set(result['accounts']) == set(workload['native_accounts']) and
                result['base_equivalences'] == workload['base_equivalences'],
                'trend_delivered_result_differs')
        groups[cohort].append((spec, role, plan, workload, result))
    suites = {}
    for cohort, group in groups.items():
        require({spec['item_id'] for spec, *_ in group} == set(definition['candidates']),
                'trend_delivered_candidate_inventory_differs:' + cohort)
        signed = group[0][4]['signed_service']
        require(all(row[4]['signed_service'] == signed for row in group),
                'trend_delivered_suite_differs:' + cohort)
        manifest, bundle_path = publication._review_attestation(signed, ledger.workspace, transport, effective[cohort])
        claims = {(a['role'], a['cohort'], a['scenario']): a for a in manifest['accounts']}
        require(run_id_valid(manifest['run_id']) and len(claims) == len(manifest['accounts']) == len(plans[cohort]['accounts'])
                and set(claims) == {(a['role'], a['cohort'], a['scenario']) for a in plans[cohort]['accounts']},
                'trend_delivered_suite_inventory_differs:' + cohort)
        proof = read_json(verify_ref(signed['verification_ref'], ledger.workspace))
        require(proof['verified_accounts'] == len(claims) and proof['run_id'] == manifest['run_id'] and
                proof['trial_id'] == plans[cohort]['trial_id'] and proof['scope'] == manifest['environment'] and
                proof['artifact'] == manifest['artifact_ref'], 'trend_delivered_verification_differs')
        bundle = read_json(bundle_path)
        for spec, role, plan, workload, result in group:
            require(result['qualification'] == manifest['evaluation'].get('qualification', {}) and
                    result['base_accounts'] == {name: result['accounts'][alias['native_role']]
                                                for name, alias in workload['base_equivalences'].items()},
                    'trend_delivered_result_differs')
            for name, target, *_ in plan['account_jobs']:
                service_role = role if target == 'candidate' else target
                claim = claims[service_role, cohort, name.rsplit(':', 1)[-1]]
                planned = workload['native_accounts'][name]
                found = result['accounts'][name]
                member = 'accounts/' + claim['computation_id'] + '/manifest.json'
                evidence = next((ref for ref in claim['evidence'] if ref['path'] == member), None)
                require(evidence is not None and member in bundle['files'] and
                        bundle['files'][member]['sha256'] == evidence['sha256'] and
                        bundle['files'][member]['byte_size'] == evidence['bytes'] and
                        found == {**planned, 'audit': found['audit'], 'manifest_sha256': evidence['sha256'],
                                  'reused': True, 'cache_origin': 'signed_service'} and
                        found['audit']['status'] == 'passed' and
                        claim['computation_id'] == planned['account_id'],
                        'trend_delivered_account_differs')
        suites[cohort] = dict(state='succeeded', run_id=manifest['run_id'], artifact=manifest['artifact_ref'],
                              accounts=len(manifest['accounts']))
    require(len({row['run_id'] for row in suites.values()}) == len(COHORTS), 'trend_duplicate_run')
    return suites


@contextmanager
def _operator(store, task_id):
    # Serialize the multi-step projection/publication of this task. The service
    # separately enforces submission idempotence and the research ledger uses CAS.
    name = 'qr:trend:' + task_id
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SELECT GET_LOCK(%s,0)', (name,))
        require(cursor.fetchone()[0] == 1, 'trend_resume_operator_already_active')
        try:
            yield
        finally:
            cursor.execute('SELECT RELEASE_LOCK(%s)', (name,))


def _current(ledger, task_id):
    task, _, _ = load_session(ledger, materialize_accounts=False)
    require(task['run_id'] == task_id and task['status'] == 'active', 'trend_resume_active_task_differs')
    return task


def _restore_pointer(ledger, task_id):
    pointer = _pointer(ledger, publication.LANE)
    if pointer.exists():
        ref = read_json(pointer)
        if ref['run_id'] == task_id and Path(ref['path']).is_file():
            return
        if ref['run_id'] != task_id:
            old, revision = ledger.store.get('research_session', publication.LANE + '/' + ref['run_id'])
            require(canonical_hash(old) == revision and old['run_id'] == ref['run_id']
                    and old['status'] != 'active', 'trend_resume_active_task_differs')
    prepare_session(ledger, run_id=task_id, resume=True)


def _installed(instance, transport):
    require(isinstance(instance, str) and re.fullmatch('[a-z0-9][a-z0-9-]*', instance),
            'trend_resume_needs_engineering_instance')
    pointer = Path(os.environ['LOCALAPPDATA'])/'QuantResearch'/'BacktestEngineering'/f'active-release-{instance}.txt'
    release = Path(pointer.read_text('utf-8-sig').strip()).resolve()
    settings = read_json(release/'installation.json')
    require(all(settings[k] == transport[k] for k in
                ('environment', 'store_prefix', 'archive_root', 'build_sha256')) and receipt_identity(settings) == receipt_identity(transport),
            'trend_resume_instance_differs_from_mandate')
    return release, settings


def _submit(instance, build, request):
    _, reply = publication._client(instance, build, 'submit', '--trial-id', request['trial_id'],
                                   '--definition-sha256', request['definition_sha256'],
                                   '--idempotency-key', request['idempotency_key'])
    return reply


def _closeout(ledger, study, task_id, path):
    requested = read_json(path)
    require(isinstance(requested, dict) and {'conclusion', 'evidence_refs'} <= set(requested) and
            set(requested) <= {'conclusion', 'evidence_refs', 'log_paths', 'report_dirs', 'document_metadata'},
            'trend_resume_closeout_input_differs')
    binding = {'schema': 'trend_closeout_input_v1', 'task_id': task_id, 'input': requested}
    binding_path = study/'closeout-binding.json'
    if binding_path.is_file() and read_json(binding_path) != binding:
        prior = read_json(binding_path)
        before, after = prior.get('input', {}), requested
        key = 'document_metadata'
        require(prior.get('schema') == binding['schema'] and prior.get('task_id') == task_id
                and {k: v for k, v in before.items() if k != key} ==
                    {k: v for k, v in after.items() if k != key}
                and isinstance(after.get(key), dict)
                and all(after[key].get(k) == v for k, v in before.get(key, {}).items()),
                'trend_resume_frozen_closeout_differs')
        # A missing document registration may be supplied after a failed closeout.
        # Retain the first request and bind the exact supplement to the published result.
        binding_path = study / ('closeout-binding-' + canonical_hash(binding) + '.json')
    RunStore(study).freeze(binding_path.name, binding)
    receipt = close_session(ledger, **{**requested,
        'evidence_refs': [*requested['evidence_refs'], reference(binding_path)]})
    require(receipt['run_id'] == task_id, 'trend_resume_closeout_task_differs')
    return receipt


def _completed_closeout_input(ledger, task, folder, requested, frozen):
    binding_path = (folder.parent/'closeout-binding.json').resolve()
    refs = []
    for ref in frozen['evidence_refs']:
        path = Path(ref['path']).resolve()
        if path.parent == binding_path.parent and (path == binding_path or
                re.fullmatch(r'closeout-binding-[0-9a-f]{64}\.json', path.name)):
            refs.append(ref)
    if refs:
        require(len(refs) == 1, 'trend_resume_closeout_binding_differs')
        binding = read_json(verify_ref(refs[0], ledger.workspace))
        require(binding == {'schema': 'trend_closeout_input_v1', 'task_id': task['run_id'],
                            'input': requested}, 'trend_resume_published_closeout_differs')
        return
    # Older closeouts did not bind their complete request. Admit only fields
    # independently visible in the published result; reject unverifiable extras.
    frozen_refs = {(ref['path'], ref['sha256']): ref for ref in frozen['evidence_refs']}
    require(set(requested) <= {'conclusion', 'evidence_refs', 'log_paths', 'report_dirs', 'document_metadata'} and
            requested['conclusion'] == frozen['conclusion'] and
            all((ref['path'], ref['sha256']) in frozen_refs and
                all(frozen_refs[ref['path'], ref['sha256']].get(key) == value
                    for key, value in ref.items() if key not in ('path', 'sha256'))
                for ref in requested['evidence_refs']),
            'trend_resume_published_closeout_differs')
    require(not requested.get('log_paths') or
            all(str(Path(path).resolve()) in frozen['timing_logs'] for path in requested['log_paths']),
            'trend_resume_legacy_closeout_logs_unverifiable')
    task_reports = (ledger.workspace/'reports'/task['run_id']).resolve()
    require(all((ledger.workspace/path).resolve() == task_reports for path in requested.get('report_dirs', ())),
            'trend_resume_legacy_closeout_reports_unverifiable')
    documents = {row['path']: row for row in frozen['documents']}
    for name, metadata in (requested.get('document_metadata') or {}).items():
        require(name in documents and isinstance(metadata, dict) and
                all(documents[name].get(key) == value for key, value in metadata.items()),
                'trend_resume_legacy_closeout_document_unverifiable')


def _advance(ledger, args, research_root, task):
    require(task['status'] == 'active', 'trend_resume_active_task_differs')
    with ledger.store.connection() as connection, connection.cursor() as cursor:
        state, _, _ = ledger._read(cursor)
    mandate = ledger.mandate(state)
    repair = task.get('signed_service_repair')
    repair_sha = repair['transport_ref']['sha256'] if repair else None
    if repair:
        from quant_research.continuity.provider_binding import _signed_service_execution_scope
        transport, plans, _, definition = _signed_service_execution_scope(task, mandate, ledger.workspace)
    else:
        transport, plans, _, definition = _signed_service_scope(task, mandate, ledger.workspace)
    config = mandate['benchmarks'][mandate['target']]['config']
    definition_path = verify_ref(config['definition_ref'], ledger.workspace)
    runtime_path = verify_ref(config['runtime_ref'], ledger.workspace)
    # The central archive may resolve a missing file to its content-addressed object.
    # New output always lives under the registered research folder, never beside the CAS object.
    study = (ledger.workspace/config['definition_ref']['path']).resolve().parent
    require(study.is_relative_to(research_root/task['run_id']), 'trend_resume_definition_outside_task')
    folder = study/'native-comparisons'
    archive = CentralStore(prefix=transport['store_prefix'], archive_root=transport['archive_root'])
    jobs = MySQLJobs(archive, transport['environment'])
    count = len(definition['candidates'])*len(COHORTS)
    campaigns = [row for row in task['comparisons'] if row['kind'] == 'campaign']
    require(len(campaigns) <= count and all(Path(row['account_root']).resolve().parent.parent == folder
                                           for row in campaigns), 'trend_resume_unexpected_campaign')
    completed_ids = {row.get('comparison_id') for row in task['deliveries']
                     if row.get('status') == 'completed' and row.get('comparison_id')}
    if len(campaigns) == count and {row['comparison_id'] for row in campaigns} == completed_ids:
        suites = delivered_suites(ledger, task, folder)
        if not args.apply:
            return dict(stage='needs_closeout', registered=count, expected=count, cohorts=suites)
        require(task['mandate_sha256'] == state['versions'][state['active_version']]['sha256'],
                'trend_resume_active_mandate_differs')
        _restore_pointer(ledger, task['run_id'])
        _current(ledger, args.task_id)
        if args.analysis is not None:
            _check_existing_analysis(ledger, task['deliveries'], args.analysis)
        if args.closeout is None:
            return dict(stage='needs_closeout', cohorts=suites)
        study.mkdir(parents=True, exist_ok=True)
        with client_stage(study, 'closeout'):
            receipt = _closeout(ledger, study, task['run_id'], args.closeout)
        return dict(stage='completed', cohorts=suites, result_ref=receipt['result_ref'])
    states = service_runs(task['run_id'], plans, jobs, repair_sha=repair_sha)
    if len(campaigns) < count:
        require(all(row['state'] == 'unsubmitted' for row in states.values()), 'trend_job_before_freeze')
        if not args.apply:
            return dict(stage='freeze', registered=len(campaigns), expected=count, cohorts=states)
    if not args.apply:
        stage = 'service'
        if any(row['state'] in FAILED for row in states.values()):
            stage = 'service_failed'
        elif all(row['state'] == 'succeeded' for row in states.values()):
            stage = 'ready_to_collect' if len(task['deliveries']) < count else 'needs_closeout'
        return dict(stage=stage, registered=len(campaigns), expected=count, cohorts=states)
    if any(row['state'] in FAILED for row in states.values()):
        return dict(stage='service_failed', cohorts=states)
    require(task['mandate_sha256'] == state['versions'][state['active_version']]['sha256'],
            'trend_resume_active_mandate_differs')
    release, settings = _installed(args.instance, transport)
    _restore_pointer(ledger, task['run_id'])
    _current(ledger, args.task_id)
    inputs = (ledger, archive, release, runtime_path, definition_path, folder)
    if len(campaigns) < count:
        with client_stage(study, 'freeze'):
            publication.freeze(ledger, publication.prepare_freeze(*inputs), apply=True)
    # This binds every preregistered account, control, native provider and release
    # before the first request that can disclose a financial result.
    with client_stage(study, 'dispatch-preflight'):
        rows = publication._publish_frozen_rows(*inputs, settings, for_collect=True)
    _current(ledger, args.task_id)
    if any(row['state'] == 'unsubmitted' for row in states.values()):
        with client_stage(study, 'submission'):
            states = service_runs(task['run_id'], plans, jobs,
                                  lambda build, request: _submit(args.instance, build, request), repair_sha=repair_sha)
    if all(row.get('run_id') for row in states.values()):
        runs = {cohort: row['run_id'] for cohort, row in states.items()}
        index = f'service-runs-{repair_sha}.json' if repair else 'service-runs.json'
        RunStore(study).freeze(index, runs)
        publication._archive_files(ledger.store, [study/index])
    if not args.no_wait and all(row['state'] not in FAILED for row in states.values()) and any(
            row['state'] in ACTIVE for row in states.values()):
        with client_stage(study, 'service-wait'):
            states = wait_for_service(task['run_id'], plans, jobs, states, repair_sha=repair_sha)
    if any(row['state'] in FAILED for row in states.values()):
        return dict(stage='service_failed', cohorts=states)
    if not all(row['state'] == 'succeeded' for row in states.values()):
        return dict(stage='service', cohorts=states)
    task = _current(ledger, args.task_id)
    runs = {cohort: row['run_id'] for cohort, row in states.items()}
    ids = {row['comparison_id'] for row in rows}
    delivered = {d['comparison_id'] for d in task['deliveries'] if d.get('status') == 'completed'}
    require(delivered <= ids, 'trend_resume_delivery_outside_suite')
    if delivered == ids and args.analysis is not None:
        _check_existing_analysis(ledger, task['deliveries'], args.analysis)
    if delivered != ids:
        with client_stage(study, 'collect'):
            publication.collect(ledger, archive, ledger.store, rows, runs, args.instance, transport, apply=True, resume=True)
        if args.review_output:
            with client_stage(study, 'numeric-review'):
                numeric = publication.review(ledger, folder)
                raw = (json.dumps(numeric, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
                       + '\n').encode()
                path = args.review_output.resolve()
                require(path.is_relative_to(study) and path.suffix == '.json', 'trend_resume_review_outside_task')
                publication._retain_exact(path, raw)
        if args.analysis is None:
            return dict(stage='needs_economic_analysis', cohorts=states)
        with client_stage(study, 'publish'):
            publication.publish(ledger, publication._publish_frozen_rows(*inputs, settings),
                                read_json(args.analysis), apply=True)
    if args.closeout is None:
        return dict(stage='needs_closeout', cohorts=states)
    _current(ledger, args.task_id)
    with client_stage(study, 'closeout'):
        receipt = _closeout(ledger, study, task['run_id'], args.closeout)
    return dict(stage='completed', cohorts=states, result_ref=receipt['result_ref'])


def _check_existing_analysis(ledger, delivered, path):
    supplied = read_json(path)
    require(set(supplied) == {row['comparison_id'] for row in delivered}, 'trend_resume_analysis_inventory_differs')
    for row in delivered:
        review = read_json(verify_ref(row['economic_review_ref'], ledger.workspace))
        require(review['comparison_id'] == row['comparison_id'] and review['complete']
                and supplied[row['comparison_id']] == {**review['analysis'], 'classification': row['classification']},
                'trend_resume_published_analysis_differs')


def run(ledger, args, root):
    task = publication.central_task(ledger, args.task_id)
    if task['status'] == 'completed':
        folder = publication.comparison_folder(task, root)
        receipt = read_json(verify_ref(task['closeout_ref'], ledger.workspace))
        require(receipt['run_id'] == task['run_id'] and receipt['task_status'] == 'completed',
                'trend_resume_closeout_task_differs')
        if args.analysis is not None:
            _check_existing_analysis(ledger, task['deliveries'], args.analysis)
        if args.closeout is not None:
            requested = read_json(args.closeout)
            frozen = read_json(verify_ref(receipt['result_ref'], ledger.workspace))
            require(isinstance(requested, dict) and {'conclusion', 'evidence_refs'} <= set(requested),
                    'trend_resume_published_closeout_differs')
            _completed_closeout_input(ledger, task, folder, requested, frozen)
        result = dict(stage='completed', cohorts=delivered_suites(ledger, task, folder),
                      result_ref=receipt['result_ref'])
    else:
        result = _advance(ledger, args, root, task)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-id', required=True)
    parser.add_argument('--instance', help='Named, already-admitted engineering service')
    parser.add_argument('--review-output', type=Path, help='Optional immutable numeric review JSON inside the study')
    parser.add_argument('--analysis', type=Path, help='Researcher-authored economic analysis by comparison')
    parser.add_argument('--closeout', type=Path, help='Researcher-authored conclusion and evidence references')
    parser.add_argument('--repair-transport', type=Path,
                        help='Register the readmitted Rust plans for a failed frozen study before dispatch')
    parser.add_argument('--apply', action='store_true', help='Advance the named active task')
    parser.add_argument('--no-wait', action='store_true', help='Return immediately if service jobs are in progress')
    args = parser.parse_args()
    require(args.repair_transport is None or args.apply, 'trend_repair_registration_needs_apply')
    require(re.fullmatch(r'research-[0-9a-f]{32}', args.task_id), 'trend_review_invalid_task_id')
    store = CentralStore() if args.apply else ReadCatalog()
    ledger = MySQLResearchLedger(publication.LANE, workspace=publication.WORKSPACE, store=store)
    verify_workspace_runtime(ledger.workspace)
    root = (store.archive_root/'quant_research'/'research').resolve()
    if args.apply:
        with _operator(store, args.task_id):
            if args.repair_transport is not None:
                from quant_research.continuity.session import register_signed_service_repair
                _restore_pointer(ledger, args.task_id)
                task = _current(ledger, args.task_id)
                study = publication.comparison_folder(task, root).parent
                register_signed_service_repair(ledger, transport_ref=reference(args.repair_transport.resolve()),
                    original_runs_ref=reference(study/'service-runs.json'),
                    reason='Rust replay failed creating the same physical account directory for a second role')
            result = run(ledger, args, root)
    else:
        result = run(ledger, args, root)
    print(json.dumps(dict(task_id=args.task_id, **result), ensure_ascii=False, allow_nan=False))
    return int(result['stage'] == 'service_failed')


if __name__ == '__main__':
    raise SystemExit(main())
