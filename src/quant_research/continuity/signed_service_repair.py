"""Verify an engineering build repair of a frozen Rust trend comparison batch."""

from hashlib import sha256
from pathlib import Path

from .contracts import require
from .provider_binding import _signed_read
from ..adapters.central import CentralStore, artifact_file_identity
from ..adapters.storage import file_hash, read_json
from ..core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import RESULT_SCHEMA, PlanRegistry, digest, plan_filename, run_id_valid


def successor_scope(repair, workspace, original):
    transport, plans, runtime, definition = original
    successor = _signed_read(repair['transport_ref'], workspace)
    different = {'build_sha256', 'plan_refs'}
    require({k: v for k, v in transport.items() if k not in different} ==
            {k: v for k, v in successor.items() if k not in different}
            and transport.get('receipt_schema') == RESULT_SCHEMA
            and digest(successor.get('build_sha256'))
            and successor['build_sha256'] != transport['build_sha256']
            and set(successor.get('plan_refs', ())) == set(plans),
            'Rust trend repair changed transport authority or cohort inventory')
    corrected = {cohort: _signed_read(ref, workspace) for cohort, ref in successor['plan_refs'].items()}
    PlanRegistry(list(corrected.values()))
    for cohort, old in plans.items():
        new = corrected[cohort]
        require(old['runner'] == 'historical' and old['execution'].get('formation_contract') == 'trend_round'
                and old['execution'].get('schema') == 'qr-cash-orders-v1'
                and old['build_sha256'] == transport['build_sha256']
                and new['build_sha256'] == successor['build_sha256']
                and _financial_plan(old) == _financial_plan(new)
                and old['definition_sha256'] != new['definition_sha256']
                and new['plan_revision'] == canonical_hash(new['execution'])
                and new['definition_sha256'] == canonical_hash({
                    **new['execution'], 'schema': 'qr-cash-orders-definition-v1', 'lane': new['lane']}),
                'Rust trend repair changed the frozen ordered plan', cohort=cohort)
    return successor, corrected, runtime, definition


def _financial_plan(plan):
    execution = {k: v for k, v in plan['execution'].items() if k != 'admission_ref'}
    return {**{k: v for k, v in plan.items() if k not in
               ('build_sha256', 'definition_sha256', 'plan_revision')}, 'execution': execution}


def _installed_plans(transport, plans, workspace):
    paths = {cohort: Path(ref['path']) for cohort, ref in transport['plan_refs'].items()}
    releases = {path.parent.parent for path in paths.values()}
    require(len(releases) == 1, 'Rust trend repair spans different installations')
    release, = releases
    settings = read_json(release / 'installation.json')
    require(all(settings.get(key) == transport[key] for key in
                ('environment', 'archive_root', 'store_prefix', 'build_sha256', 'receipt_schema'))
            and file_hash(release / 'qr-backtest.exe') == transport['build_sha256'],
            'Rust trend repair installation differs from the actual build')
    for cohort, plan in plans.items():
        path = paths[cohort]
        require(path.is_absolute() and path.parent == release / 'plans'
                and path.name == plan_filename(plan['trial_id'], plan['definition_sha256'])
                and path.is_file() and _signed_read(transport['plan_refs'][cohort], workspace) == plan,
                'Rust trend repair requires the operator-registered plan', cohort=cohort)
    return release


def _admission(release, plan, workspace):
    ref = plan['execution']['admission_ref']
    reference = {**ref, 'path': str(release / 'order-admissions' / (ref['sha256'] + '.json'))}
    body = _signed_read(reference, workspace)
    require(body['schema'] == 'qr-research-order-admission-v2' and body['formation_contract'] == 'trend_round'
            and all(body[key] == plan[key] for key in ('trial_id', 'task_id', 'lane', 'build_sha256'))
            and plan['principals'] == [body['principal']] == ['research']
            and all(body[key] == plan['execution'][key] for key in ('accounts', 'source_execution'))
            and body['strategy_ref'] == body['source_execution']['definition_ref']
            and body['market_ref'] == body['source_execution']['runtime_ref'],
            'Rust trend repair admission differs from the registered plan')
    return body, reference


def _same_formation(store, old, new):
    old_ref, new_ref = old['formation_ref'], new['formation_ref']
    old_path = store.object_path(old_ref['sha256'])
    new_path = store.object_path(new_ref['sha256'])
    if old_ref == new_ref:
        require(artifact_file_identity(old_path) == old_ref, 'Rust trend repair formation bytes changed')
        return
    raw = old_path.read_bytes()
    stamp = b'"order_formation_build":"' + old['build_sha256'].encode() + b'"'
    # External admission copies the source proof and writes the admitting build.
    revised = raw.replace(stamp, b'"order_formation_build":"' + new['build_sha256'].encode() + b'"', 1)
    require(old_ref == {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
            and raw.count(stamp) == 1
            and new_ref == {'sha256': sha256(revised).hexdigest(), 'bytes': len(revised)}
            and artifact_file_identity(new_path) == new_ref,
            'Rust trend repair changed frozen formation evidence')


def _alias_failure_expected(plan):
    identities = {}
    alias = False
    for row in plan['execution']['accounts']:
        account = row['account_identity']['account_id']
        refs = (row['input_ref'], row['orders_ref'], row['account_identity'])
        if account in identities:
            require(identities[account] == refs, 'Rust trend repair has conflicting account aliases')
            alias = True
        identities[account] = refs
    return alias


def validate_registration(body, workspace, repair, original):
    transport, plans, _, definition = original
    successor, corrected, _, _ = successor_scope(repair, workspace, original)
    require(len(body['comparisons']) == len(plans) * len(definition['candidates'])
            and all(row['kind'] == 'campaign' for row in body['comparisons'])
            and not any(row.get('status') == 'completed' and row.get('comparison_id')
                        for row in body['deliveries']),
            'Rust trend repair needs the original registered and undelivered matrix')
    run_ids = _signed_read(repair['original_runs_ref'], workspace)
    require(set(run_ids) == set(plans) and all(run_id_valid(run) for run in run_ids.values())
            and len(set(run_ids.values())) == len(plans), 'Rust trend repair original run inventory differs')
    store = CentralStore(prefix=transport['store_prefix'], archive_root=transport['archive_root'])
    keys = {cohort: body['run_id'] + '-' + cohort.replace('_', '-') for cohort in plans}
    jobs = MySQLJobs(store, transport['environment']).find_submissions('research', keys.values())
    failures = {}
    for cohort, plan in plans.items():
        job = jobs.get(keys[cohort], {})
        request = {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'],
                   'idempotency_key': keys[cohort]}
        require(job.get('run_id') == run_ids[cohort] and job.get('principal') == 'research'
                and job.get('trial_id') == request['trial_id']
                and job.get('definition_sha256') == request['definition_sha256']
                and job.get('request_sha256') == canonical_hash(request)
                and job.get('plan_sha256') == canonical_hash(plan)
                and job.get('state') == 'replay_failed' and job.get('failure') == 'invalid_cash_orders_contract'
                and job.get('attestation') is None and job.get('exposed_at') is None
                and _alias_failure_expected(plan),
                'Rust trend repair needs the original unexposed alias replay failure', cohort=cohort)
        failures[cohort] = job
    old_release = _installed_plans(transport, plans, workspace)
    new_release = _installed_plans(successor, corrected, workspace)
    admission_refs = []
    for cohort, old_plan in plans.items():
        old, old_ref = _admission(old_release, old_plan, workspace)
        new, new_ref = _admission(new_release, corrected[cohort], workspace)
        allowed = {'build_sha256', 'formation_ref'}
        require({k: v for k, v in old.items() if k not in allowed} ==
                {k: v for k, v in new.items() if k not in allowed},
                'Rust trend repair changed admission terms', cohort=cohort)
        _same_formation(store, old, new)
        admission_refs.extend((old_ref, new_ref))
    return failures, admission_refs
