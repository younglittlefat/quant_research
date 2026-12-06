"""Operator-only historical result replacement through the existing research-session CAS."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from quant_research.adapters.central import CentralStore
from quant_research.continuity.campaign_delivery import final_result
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_backtest_service.historical_replacement import (
    historical_account_predecessor, historical_audit_version, historical_execution, historical_original_accounts, historical_store_prefix,
    is_exact_historical_plan, read_active_replacement, verify_historical_signal_proof,
)
from quant_research_backtest_service.historical_replay import logical_account
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import canonical_bytes, digest, parse_json, token, verify_attestation, receipt_authority
from quant_research_backtest_service.qualification import SCHEMA as QUALIFICATION, historical_qualification

if __package__:
    from .verify import approved_release
else:
    from verify import approved_release


SCHEMA = 'qr-historical-service-supersession-v1'
FIELD = 'service_supersessions'


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def identity(raw):
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def ref_digest(ref, approved):
    return (ref['sha256'] == approved['sha256']
            and ('bytes' not in ref or ref['bytes'] == approved['bytes']))


def read_ref(store, ref):
    path = store.resolve(ref['sha256'])
    raw = path.read_bytes()
    check(ref_digest(ref, identity(raw)), 'Archived document differs from its reference')
    return parse_json(raw)


def archive_source_documents(store, execution):
    return {key: read_ref(store, execution[key]) for key in (
        'plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref')}


def approved_candidate(spec, body, plan, original_plan, review, *, execution=None):
    candidate = spec['candidate_id']
    definition = plan['definition_sha256']
    if candidate.removeprefix('legacy:') == definition:
        return candidate, None

    # The historical catalogue can use an inventory identity registered for
    # an authorized reconstruction while the comparison keeps its economic ID.
    item = spec['item_id']
    inventory_id = f'legacy:{definition}'
    admission = original_plan.get('historical_supplement') or {}
    link = admission.get('definition_bindings', {}).get(item)
    check(body.get('scope') == 'historical_supplement' and link
          and link['inventory_candidate_id'] == inventory_id
          and admission.get('definitions', {}).get(item) == candidate == review.get('candidate_id'),
          'Approved service plan identifies a different original comparison')
    from quant_research.continuity.period_coverage import supplement_admission

    if execution is None:
        execution = plan['execution']
    check(supplement_admission(original_plan['experiments'], body, execution['workspace'],
                               execution=False) == admission,
          'Approved candidate differs from the registered historical definition binding')
    return inventory_id, {'economic_candidate_id': candidate, **link}


def research_contract(spec, body, plan, execution, source, rows):
    comparison_id = spec['comparison_id']
    original_plan, workload, original, review = (source[key] for key in (
        'plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref'))
    check(is_exact_historical_plan(plan) and plan['lane'] == body['lane'] == original_plan['lane']
          and plan['task_id'] == body['run_id'] == execution['run_id']
          and plan['trial_id'] == execution['comparison_id'] == comparison_id
          and plan['plan_revision'] == execution['plan_ref']['sha256']
          and spec['kind'] == 'campaign',
          'Approved service plan identifies a different original comparison')
    check(all(ref_digest(spec[key], execution[key]) for key in ('plan_ref', 'workload_ref'))
          and Path(spec['result_path']) == Path(execution['result_ref']['path'])
          and spec['campaign_id'] == canonical_hash(original_plan) == workload['plan_id']
          and workload['item_id'] == spec['item_id'],
          'Frozen plan, workload or original result path differs')
    check(rows and all(ref_digest(row['result_ref'], execution['result_ref']) for row in rows)
          and any(row.get('economic_review_ref')
                  and ref_digest(row['economic_review_ref'], execution['economic_review_ref']) for row in rows),
          'Official completion or full economic review differs from the approved plan')
    check(review.get('complete') is True and review['comparison_id'] == comparison_id
          and review['comparison_sha256'] == canonical_hash(spec),
          'Economic review does not bind the frozen original comparison')
    candidate, binding = approved_candidate(spec, body, plan, original_plan, review, execution=execution)
    original_accounts = final_result(spec, execution['workspace'], result=original)
    inventory = {**workload['native_accounts'], **workload['base_accounts']}
    sessions = original_plan['delivery_contract']['sessions']
    check(sessions and spec['window'] == {'start': sessions[0], 'end': sessions[-1]}
          and spec['sessions'] == sessions and spec['initial_cash'] == original_plan['initial_cash']
          and set(inventory) == set(spec['accounts']) == set(original_accounts)
          and all(inventory[name]['identity'] == spec['accounts'][name]['identity'] == row['identity']
                  and inventory[name]['account_id'] == spec['accounts'][name]['account_id'] == row['account_id']
                  and canonical_hash(row['identity']) == row['account_id']
                  and row['audit']['status'] == 'passed'
                  for name, row in original_accounts.items()),
          'Original account matrix, capital, or cohort differs')
    return original_accounts, candidate, binding


def read_signed_result(release, receipt):
    envelope = receipt['envelope']
    claims = envelope['manifest']
    settings, plan = approved_release(release, claims['build_sha256'], claims['plan_sha256'],
                                      claims['trial_id'], claims['definition_sha256'], claimed_key=claims.get('key_id'))
    build = settings['build_sha256']
    check(settings['environment'] == 'engineering' and settings['store_prefix'] == historical_store_prefix(plan, settings=settings)
          and plan['build_sha256'] == build and is_exact_historical_plan(plan)
          and receipt['event'] == 'verified' and receipt['state'] == 'succeeded'
          and all(receipt[key] == claims[key] for key in ('trial_id', 'run_id', 'definition_sha256', 'plan_sha256')),
          'Receipt is outside the trusted historical service')
    archive = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    job = MySQLJobs(archive, settings['environment']).get(claims['run_id'])
    check(job and job['state'] == 'succeeded' and job['attestation'] == envelope
          and job['exposed_at'] and job['principal'] in plan['principals']
          and all(job[key] == claims[key] for key in ('trial_id', 'definition_sha256', 'plan_sha256')),
          'Receipt differs from the committed, issued engineering result')
    bundle = claims['artifact_ref']
    raw = archive.resolve(bundle['sha256']).read_bytes()
    paths = {}

    def resolve_expected(sizes):
        paths.update(archive.resolve_many(sizes, expected_sizes=sizes))
        return paths

    manifest = verify_attestation(envelope, receipt_authority(settings, archive, job=job),
                                  environment=settings['environment'], trial_id=plan['trial_id'],
                                  task_id=plan['task_id'], lane=plan['lane'],
                                  definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
                                  expected_accounts=plan['accounts'], resolve_many=archive.resolve_many,
                                  build_sha256=build, run_id=job['run_id'], plan_sha256=canonical_hash(plan),
                                  audit_version=historical_audit_version(plan, claims.get('audit_version')), resolve_expected=resolve_expected,
                                  verified_bundle_bytes=raw)
    check(receipt['artifact'] == bundle, 'Receipt archive marker differs from the signed archive')
    check(plan['runner'] != 't43_reconstruction' or manifest['evaluation'].get('opening_policy') == 'original',
          'Signed trend reconstruction does not retain the original opening policy')
    files = parse_json(raw)['files']
    execution = historical_execution(plan, release_root=release.parent)
    if plan['execution'] is execution:
        check(manifest['evaluation'].get('independent_signal_source_ref') == execution.get('independent_signal_source_ref'),
              'Signed FIRE68 reconstruction does not bind the approved independent formation source')
    verify_historical_signal_proof(plan, execution, manifest['evaluation'], files, paths)
    return plan, manifest, files, paths


def account_projection(store, manifest, files, verified_paths, original_plan, original_accounts, cohort,
                       *, predecessors=None):
    def member(name, evidence=None):
        entry = files[name]
        ref = {'path': name, 'sha256': entry['sha256'], 'bytes': entry['byte_size']}
        check(evidence is None or evidence.get(name) == ref, 'Account member is outside its signed evidence')
        return ref

    def read_member(ref):
        raw = verified_paths[ref['sha256']].read_bytes()
        check(ref_digest(ref, identity(raw)), 'Verified account bytes changed before projection')
        return parse_json(raw)

    accounts = {(row['role'], row['scenario']): row for row in manifest['accounts']}
    check(len(accounts) == len(manifest['accounts']) == len(original_accounts)
          and {logical_account(name, original_plan) for name in original_accounts} == accounts.keys()
          and all(row['cohort'] == cohort for row in accounts.values()), 'Signed roles or cohort differ')
    old_manifests = store.resolve_many({old['manifest_sha256'] for old in original_accounts.values()})
    selected = {}
    current_accounts = {}
    originals = {}
    original_manifest_refs = {}
    for name, old in original_accounts.items():
        role = logical_account(name, original_plan)
        row = accounts[role]
        old_id, old_manifest = historical_account_predecessor(old, predecessors[role] if predecessors else None)
        computation = row['computation_id']
        signed = {ref['path']: ref for ref in row['evidence']}
        folder = 'accounts/' + computation + '/'
        manifest_ref = member(folder + 'manifest.json', signed)
        verification_ref = member(folder + f'verification-{old_id}.json', signed)
        saved = read_member(manifest_ref)
        report = read_member(verification_ref)
        check(canonical_hash(saved['identity']) == computation and saved['audit']['status'] == 'passed'
              and report['new_account_id'] == computation and report['original_account_id'] == old_id
              and report['original_manifest_sha256'] == old_manifest
              and report['exact_table_comparison']['status'] == 'passed'
              and report['independent_audit']['status'] == 'passed',
              'Signed account proof does not bind the original role and manifest')
        old_sha = old['manifest_sha256']
        if old['account_id'] not in originals:
            raw = old_manifests[old_sha].read_bytes()
            check(identity(raw)['sha256'] == old_sha, 'Original manifest changed before qualification')
            originals[old['account_id']] = parse_json(raw)
            original_manifest_refs[old['account_id']] = identity(raw)
        original = originals[old['account_id']]
        tables = {table: member(folder + entry['file'], signed) for table, entry in saved['tables'].items()}
        check(original['identity'] == old['identity'] and set(tables) == set(original['tables'])
              and set(original_plan['delivery_contract']['required_tables']) <= set(tables)
              and report['exact_table_comparison']['tables'] == len(tables)
              and all(tables[key]['sha256'] == entry['sha256'] for key, entry in saved['tables'].items()),
              'Original and signed account inventory differ')
        selected[name] = {'computation_id': computation, 'manifest_ref': manifest_ref,
                          'tables': tables, 'verification_ref': verification_ref}
        current_accounts[name] = {'account_id': computation, 'identity': saved['identity'], 'audit': saved['audit'],
                                  'manifest_sha256': manifest_ref['sha256'], 'manifest_ref': manifest_ref,
                                  'verification_ref': verification_ref}
    return selected, current_accounts, original_manifest_refs


def metric_aliases(original, metrics):
    """Keep a historical singular alias only if a signed paired output supplies it."""
    aliases = {}
    for field in ('comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison'):
        matches = sorted(name for name, value in metrics.items() if field in original and value == original[field])
        if matches:
            aliases[field] = matches
    return aliases


def result_wrapper(store, body, spec, rows, plan, manifest, files, paths, envelope, *, release_root=None):
    execution = historical_execution(plan, release_root=release_root)
    source = archive_source_documents(store, execution)
    original = source['result_ref']
    original_plan = source['plan_ref']
    originals, candidate, candidate_binding = research_contract(spec, body, plan, execution, source, rows)
    check(FIELD not in original and 'service_supersession' not in original, 'Original result already has a successor wrapper')
    review = source['economic_review_ref']
    evaluation = manifest['evaluation']
    scopes = evaluation['cohorts']
    check(evaluation['original_review_sha256'] == execution['economic_review_ref']['sha256']
          and evaluation['comparisons'] and evaluation['comparisons'] == review['comparisons']
          and scopes == review['cohorts'] and scopes.keys() == evaluation['comparisons'].keys()
          and all(value == {**spec['window'], 'sessions': len(spec['sessions']), 'initial_cash': spec['initial_cash']}
                  for value in scopes.values()), 'Signed economic review or cohort differs')
    predecessors = historical_original_accounts(plan, manifest, release_root=release_root)
    accounts, current_accounts, original_manifest_refs = account_projection(
        store, manifest, files, paths, original_plan, originals, execution['cohort'], predecessors=predecessors)
    unique_originals = {row['account_id']: row for row in originals.values()}
    qualification = historical_qualification(original_plan, list(unique_originals.values()),
                                             original_t43=plan['runner'] == 't43_reconstruction')
    signed_qualification = evaluation.get('qualification')
    check(qualification['schema'] == QUALIFICATION and (signed_qualification is None or signed_qualification == qualification),
          'Signed qualification differs from the exact original account evidence')
    metrics = evaluation['comparisons']
    aliases = metric_aliases(original, metrics)
    result = {
        **{key: original[key] for key in ('plan_id', 'item_id', 'delivery_comparison_id', 'status')},
        **{field: metrics[roles[0]] for field, roles in aliases.items()},
        'candidate_id': candidate,
        'lane': manifest['lane'],
        'cohort': execution['cohort'],
        'window': spec['window'],
        'initial_cash': spec['initial_cash'],
        'accounts': {name: current_accounts[name] for name in original['accounts']},
        'base_accounts': {name: current_accounts[name] for name in original['base_accounts']},
        'comparisons': metrics,
        'base_comparisons': {name: value for name, value in metrics.items() if name.startswith('base:')},
        'cohorts': scopes,
        'qualification': qualification,
        'environment': manifest['environment'],
        'service_run_id': manifest['run_id'],
        'build_sha256': manifest['build_sha256'],
        'artifact_ref': manifest['artifact_ref'],
        'deployment_allowed': False,
        'deployment_qualified': False,
    }
    result['service_supersession'] = {
        'schema': SCHEMA,
        'original_result_ref': execution['result_ref'],
        'original_economic_review_ref': execution['economic_review_ref'],
        'original_comparison_sha256': canonical_hash(spec),
        'original_result_path': spec['result_path'],
        'original_qualification': original.get('qualification'),
        'approval': {key: manifest[key] for key in ('build_sha256', 'plan_sha256', 'plan_revision', 'definition_sha256', 'key_id')},
        'artifact_ref': manifest['artifact_ref'],
        'signed_attestation': envelope,
        'approved_plan_ref': identity(canonical_bytes(plan)),
        'signed_wire_ref': identity(canonical_bytes(envelope)),
        'account_refs': accounts,
        'original_manifest_refs': original_manifest_refs,
        'comparisons': evaluation['comparisons'],
        'cohorts': scopes,
        'qualification': qualification,
        'qualification_source': 'signed_manifest' if signed_qualification is not None else 'verified_original_manifests',
        'metric_aliases': aliases,
        **({'candidate_binding': candidate_binding} if candidate_binding is not None else {}),
    }
    return result


def target_for(store, task, comparison_id, run_id):
    root = store.archive_root.resolve(strict=True) / 'quant_research/research/service-results'
    path = root / task / canonical_hash(comparison_id) / run_id / 'result.json'
    check(path.resolve() == path and path.is_relative_to(root), 'Unsafe production result publication path')
    return path


def completed_rows(body, comparison_id):
    return [row for row in body['deliveries']
            if row.get('comparison_id') == comparison_id and row['status'] == 'completed']


def project_head(current, revision, updates, *, rotate=()):
    body = deepcopy(current)
    slots = body.setdefault(FIELD, {})
    for comparison_id, wrapper, ref in updates:
        metadata = wrapper['service_supersession']
        service_run = metadata['signed_attestation']['manifest']['run_id']
        rows = completed_rows(body, comparison_id)
        if comparison_id in slots:
            active = slots[comparison_id]
            check(rows and all(row['result_ref'] == active['result_ref'] for row in rows),
                  'Current completion rows differ from the existing supersession')
            if active['result_ref'] == ref and active['service_run_id'] == service_run:
                continue
            check(comparison_id in rotate and active['original_result_ref'] == metadata['original_result_ref']
                  and active['service_run_id'] != service_run,
                  'A different result is already active or the original result changed')
            for row in rows:
                row['result_ref'] = ref
            slots[comparison_id] = {**active, 'result_ref': ref, 'service_run_id': service_run,
                                    'previous_supersession_revision': revision}
            continue
        check(rows and len({row['item_id'] for row in rows}) == len(rows), 'Missing or duplicate completion rows')
        affected = [{'item_id': row['item_id'], 'result_ref': row['result_ref']} for row in rows]
        for row in rows:
            row['result_ref'] = ref
        slots[comparison_id] = {'result_ref': ref, 'original_result_ref': metadata['original_result_ref'],
                                'service_run_id': service_run, 'source_revision': revision,
                                'replaced_delivery_refs': affected}
    return body


def source_rows(body, comparison_id):
    rows = completed_rows(body, comparison_id)
    active = body.get(FIELD, {}).get(comparison_id)
    if active is None:
        return rows
    originals = {row['item_id']: row['result_ref'] for row in active['replaced_delivery_refs']}
    check(set(originals) == {row['item_id'] for row in rows}
          and all(row['result_ref'] == active['result_ref'] for row in rows),
          'Current completion rows differ from the existing supersession')
    return [{**row, 'result_ref': originals[row['item_id']]} for row in rows]


def verify_current_successor(store, release, key, body, spec, plan):
    """Confirm the outgoing signature and its attachment to the frozen originals."""
    cid = spec['comparison_id']
    active = body[FIELD][cid]
    execution = historical_execution(plan, release_root=release.parent)
    ref = active['result_ref']
    outgoing, verified = read_active_replacement(
        active, result_ref=ref, comparison_id=cid, lane=body['lane'], task_id=body['run_id'],
        original_plan_ref=execution['plan_ref'], original_review_ref=execution['economic_review_ref'],
        store=store, release_root=release.parent)
    target = target_for(store, body['run_id'], cid, active['service_run_id'])
    source, _ = store.get('research_session', key, active['source_revision'])
    original_rows = [{'item_id': row['item_id'], 'result_ref': row['result_ref']}
                     for row in completed_rows(source, cid)]
    check(target == Path(ref['path']) and target.read_bytes() == canonical_bytes(outgoing)
          and active['replaced_delivery_refs'] == original_rows
          and verified['original_result_ref'] == execution['result_ref']
          and outgoing['service_supersession']['original_comparison_sha256'] == canonical_hash(spec),
          'Outgoing supersession does not bind the same frozen comparison and original deliveries')


def immutable_result(path, raw):
    """Publish the named JSON after CAS registration, without replacing another writer."""
    path.parent.mkdir(parents=True, exist_ok=True)
    check(path.resolve() == path, 'Production result path was redirected')
    from uuid import uuid4
    private = path.with_name(f'.{uuid4().hex}.partial')
    try:
        with private.open('xb') as stream:
            stream.write(raw)
        try:
            # Windows rename fails if a concurrent writer won the destination.
            if os.name == 'nt':
                private.rename(path)
            else:
                os.link(private, path)
        except FileExistsError:
            pass
        check(path.read_bytes() == raw, 'Conflicting immutable production result')
    finally:
        private.unlink(missing_ok=True)


def stage_publication(store, pending):
    expected = {}
    with TemporaryDirectory(prefix='qr-historical-adoption-') as temporary:
        staged = []

        def stage(ref, source):
            key, count = ref['sha256'], ref['bytes']
            if key in expected:
                check(expected[key] == count, 'Conflicting evidence byte count')
                return
            item = store.stage_object(source, expected=key)
            check(item['byte_size'] == count, 'Staged evidence size changed')
            staged.append(item)
            expected[key] = count

        for path, ref, wrapper, plan, members, paths in pending:
            metadata = wrapper['service_supersession']
            for member in members.values():
                stage({'sha256': member['sha256'], 'bytes': member['byte_size']}, paths[member['sha256']])
            bundle = metadata['artifact_ref']
            stage(bundle, paths[bundle['sha256']])
            for item, raw in ((metadata['approved_plan_ref'], canonical_bytes(plan)),
                              (metadata['signed_wire_ref'], canonical_bytes(metadata['signed_attestation'])),
                              (ref, canonical_bytes(wrapper))):
                source = Path(temporary) / item['sha256']
                source.write_bytes(raw)
                stage(item, source)
        store.register_objects(staged)
        check(set(store.resolve_many(expected, expected_sizes=expected)) == set(expected),
              'Production evidence readback incomplete')
        for path, ref, wrapper, *_ in pending:
            immutable_result(path, canonical_bytes(wrapper))
            check(identity(path.read_bytes()) == {key: ref[key] for key in ('sha256', 'bytes')},
                  'Production result readback changed')


def stage_and_commit(store, key, old, revision, proposal, pending):
    if proposal == old:
        return revision
    stage_publication(store, pending)
    wanted = canonical_hash(proposal)
    changed = store.put('research_session', key, proposal, expected=revision)
    restored, observed = store.get('research_session', key, changed)
    check(wanted == changed == observed and restored == proposal, 'Central research-session revision readback differs')
    return changed


def rollback_proposal(current, target, target_revision=None):
    """Reverse supersessions while retaining the exact original delivery references."""
    check(FIELD in current, 'There are no active historical supersessions to roll back')
    restored = deepcopy(current)
    target_slots = target.get(FIELD, {})
    slots = restored[FIELD]
    for cid, entry in target_slots.items():
        active = slots.get(cid)
        if active == entry:
            continue
        check(active and target_revision and active.get('previous_supersession_revision') == target_revision
              and all(active[k] == entry[k] for k in ('source_revision', 'original_result_ref', 'replaced_delivery_refs')),
              'Rollback would change another successor')
        rows = completed_rows(restored, cid)
        check(rows and all(row['result_ref'] == active['result_ref'] for row in rows),
              'Rollback current completion rows differ from the supersession')
        for row in rows:
            row['result_ref'] = entry['result_ref']
        slots[cid] = entry
    for cid in slots.keys() - target_slots.keys():
        for old in source_rows(restored, cid):
            for row in completed_rows(restored, cid):
                if row['item_id'] == old['item_id']:
                    row['result_ref'] = old['result_ref']
        del slots[cid]
    if FIELD not in target and not slots:
        del restored[FIELD]
    check(restored == target and restored != current, 'Rollback would overwrite other research or lifecycle changes')
    return restored


def restore_rollback_projections(store, current, target, *, apply):
    """Restore a previously rotated named projection from its verified CAS copy."""
    slots = current[FIELD]
    comparisons = {spec['comparison_id']: spec for spec in target['comparisons']}
    for cid, previous in target.get(FIELD, {}).items():
        if previous == slots[cid]:
            continue
        ref = previous['result_ref']
        path = target_for(store, target['run_id'], cid, previous['service_run_id'])
        check(path == Path(ref['path']), 'Unexpected named rollback projection path')
        verified, _ = read_active_replacement(
            previous, result_ref=ref, comparison_id=cid, lane=target['lane'], task_id=target['run_id'],
            original_plan_ref=comparisons[cid]['plan_ref'], store=store,
            original_review_refs=[row['economic_review_ref'] for row in completed_rows(target, cid)
                                  if row.get('economic_review_ref')])
        raw = canonical_bytes(verified)
        check(not path.exists() or path.read_bytes() == raw, 'Conflicting immutable rollback projection')
        if apply:
            immutable_result(path, raw)


def input_receipts(args):
    files = list(args.receipt)
    for root in args.batch:
        check(root.is_dir(), 'Receipt batch directory does not exist')
        files.extend(root.glob('*/*.json'))
    selection = set(args.comparison_id)
    receipts = {}
    for path in sorted(set(files)):
        receipt = parse_json(path.read_bytes())
        if receipt.get('event') != 'verified':
            continue
        manifest = receipt['envelope']['manifest']
        cid = manifest['trial_id']
        if manifest['task_id'] != args.task or manifest['lane'] != args.lane or (selection and cid not in selection):
            continue
        if cid in receipts:
            check(all(receipts[cid][key] == receipt[key] for key in
                      ('envelope', 'event', 'state', 'trial_id', 'run_id', 'definition_sha256', 'plan_sha256', 'artifact')),
                  'Multiple distinct verified results selected for one comparison')
        receipts[cid] = receipt
    check(receipts and (not selection or selection == receipts.keys()), 'No verified receipts for the complete requested subset')
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', required=True)
    parser.add_argument('--task', required=True)
    parser.add_argument('--release', type=Path)
    parser.add_argument('--batch', type=Path, action='append', default=[])
    parser.add_argument('--receipt', type=Path, action='append', default=[])
    parser.add_argument('--comparison-id', action='append', default=[])
    parser.add_argument('--rotate-existing', action='append', default=[], metavar='COMPARISON_ID',
                        help='Explicitly rotate an already adopted result for the same frozen comparison')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--expected-revision')
    parser.add_argument('--expected-proposal')
    parser.add_argument('--rollback-to')
    args = parser.parse_args()
    check(all(token(value) and '/' not in value and '\\' not in value and ':' not in value
              and value not in ('.', '..') for value in (args.lane, args.task)), 'Invalid production session identity')
    check(not args.apply or (digest(args.expected_revision) and digest(args.expected_proposal)),
          'Apply needs both check-only digests')
    store = CentralStore(prefix='qr_')
    check(resolved_nas_unc(store.archive_root) is not None, 'Production history must use its configured NAS archive')
    key = args.lane + '/' + args.task
    current, revision = store.get('research_session', key)
    check((current['lane'], current['run_id']) == (args.lane, args.task)
          and current['status'] in ('completed', 'retired'),
          'Only a closed original research session can receive replacements')
    check(args.expected_revision is None or args.expected_revision == revision
          or (args.apply and args.rotate_existing and args.expected_proposal == revision),
          'Research session head changed')
    pending = []
    if args.rollback_to:
        check(digest(args.rollback_to) and not args.batch and not args.receipt and not args.comparison_id
              and not args.rotate_existing,
              'Rollback needs a retained revision and no result selection')
        target, _ = store.get('research_session', key, args.rollback_to)
        proposal = rollback_proposal(current, target, args.rollback_to)
    else:
        trusted = (Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering/releases').resolve(strict=True)
        release = args.release.resolve(strict=True) if args.release else None
        check(release is not None and release.parent == trusted and (release / 'installation.json').is_file(),
              'Select a retained operator-managed engineering release')
        receipts = input_receipts(args)
        selected = [spec for spec in current['comparisons'] if spec['comparison_id'] in receipts]
        check(len(selected) == len(receipts) and {spec['comparison_id'] for spec in selected} == receipts.keys(),
              'Missing or duplicate selected original comparisons')
        specs = {}
        from quant_research.continuity.session import materialize_session_body
        materialized = materialize_session_body({**current, 'comparisons': selected}, Path.cwd())
        for spec in materialized['comparisons']:
            cid = spec['comparison_id']
            specs[cid] = spec
        updates = []
        rotate = set(args.rotate_existing)
        check(rotate <= receipts.keys() and rotate <= current.get(FIELD, {}).keys(),
              'Rotation requires a selected receipt and a current adopted result for each comparison')
        for cid, receipt in receipts.items():
            plan, manifest, files, paths = read_signed_result(release, receipt)
            wrapper = result_wrapper(store, current, specs[cid], source_rows(current, cid),
                                     plan, manifest, files, paths, receipt['envelope'], release_root=release.parent)
            path = target_for(store, args.task, cid, manifest['run_id'])
            raw = canonical_bytes(wrapper)
            ref = {'path': str(path), **identity(raw)}
            active = current.get(FIELD, {}).get(cid)
            if active is not None and active['result_ref'] == ref:
                check(read_ref(store, ref) == wrapper and path.read_bytes() == raw,
                      'Existing active result is unavailable or differs')
            else:
                if active is not None:
                    check(cid in rotate, 'A different result is already active')
                    verify_current_successor(store, release, key, current, specs[cid], plan)
                check(not path.exists() or path.read_bytes() == raw, 'Conflicting immutable production result')
                pending.append((path, ref, wrapper, plan, files, paths))
            updates.append((cid, wrapper, ref))
        proposal = project_head(current, revision, updates, rotate=rotate)
    wanted = canonical_hash(proposal)
    check(args.expected_proposal is None or args.expected_proposal == wanted, 'Supersession proposal changed')
    if args.rollback_to:
        restore_rollback_projections(store, current, proposal, apply=args.apply)
    observed = stage_and_commit(store, key, current, revision, proposal, pending) if args.apply else revision
    slots = proposal.get(FIELD, {})
    previous_slots = current.get(FIELD, {})
    selected = {cid: row for cid, row in slots.items() if row != previous_slots.get(cid)}
    removed = sorted(previous_slots.keys() - slots.keys())
    print(json.dumps({'action': 'apply' if args.apply else 'check', 'research_session': key,
                      'expected_revision': revision, 'proposal_sha256': wanted, 'observed_revision': observed,
                      'changed_comparisons': len(selected) + len(removed), 'rolled_back_comparisons': removed,
                      'verified_results': [{'comparison_id': cid, **row} for cid, row in selected.items()]},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
