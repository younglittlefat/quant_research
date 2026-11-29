"""Collect registered engineering backtests in order through the normal HTTP API."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4


ACTIVE = frozenset({'queued', 'replaying', 'verifying', 'sealing'})
FAILED = frozenset({'replay_failed', 'verification_failed', 'seal_failed'})
RETRYABLE_HTTP = frozenset({429, 502, 503, 504})


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read(path):
    from quant_research_backtest_service.protocol import parse_json
    return parse_json(path.read_bytes())


def _approved(plan, build):
    from quant_research.core.experiment import canonical_hash

    _require(plan['build_sha256'] == build and plan['disclosure'] == 'owner',
             'selected plan build or result disclosure differs')
    _require(plan['runner'] in ('historical', 'aer_reconstruction', 't43_reconstruction', 'fire53_reconstruction',
                                'fire_reserve_reconstruction', 'trend_recent_reconstruction'),
             'standard-period batch requires a historical plan')
    return canonical_hash(plan), plan


def select_plans(registry, plans, directories, priority, *, principal, build, lanes=(), tasks=()):
    files = [(path, True) for path in list(priority) + list(plans)]
    for directory in directories:
        _require(directory.is_dir(), 'registered plan directory is missing')
        files.extend((path, False) for path in sorted(directory.glob('*.json')))
    selected = {}
    for path, explicit in files:
        proposal = _read(path)
        plan = registry.get(proposal['trial_id'], proposal['definition_sha256'], principal)
        _require(proposal == plan, 'selected plan differs from the approved registry')
        if not explicit and plan['runner'] != 'historical':
            continue
        if (lanes and plan['lane'] not in lanes) or (tasks and plan['task_id'] not in tasks):
            _require(not explicit, 'explicit plan is outside the selected lane or task')
            continue
        fingerprint, plan = _approved(plan, build)
        selected.setdefault(fingerprint, plan)
    _require(selected, 'select at least one registered historical plan')
    return list(selected.items())


def resume_selection(path, registry, *, principal, build):
    records = _read(path)['plans']
    _require(records, 'frozen batch selection is empty')
    selected = []
    for record in records:
        plan = registry.get(record['trial_id'], record['definition_sha256'], principal)
        fingerprint, plan = _approved(plan, build)
        _require(fingerprint == record['plan_sha256'], 'registered plan changed since batch start')
        selected.append((fingerprint, plan))
    return selected


def freeze_selection(evidence, selected, settings):
    from quant_research.adapters.storage import write_json

    body = {'schema': 'qr-backtest-period-batch-v1', 'environment': settings['environment'],
            'build_sha256': settings['build_sha256'], 'key_id': settings['key_id'],
            'plans': [{'plan_sha256': digest, 'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256']}
                      for digest, plan in selected]}
    path = evidence / 'batch-selection.json'
    if path.is_file():
        _require(_read(path) == body, 'evidence directory already binds another selection or release')
    else:
        evidence.mkdir(exist_ok=True, parents=True)
        write_json(path, body)
    return body


class Observations:
    def __init__(self, root, fingerprint, plan):
        from quant_research_backtest_service.protocol import digest, run_id_valid

        _require(digest(fingerprint), 'invalid frozen plan digest')
        self.folder = root / fingerprint
        self.binding = {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'],
                        'plan_sha256': fingerprint}
        self.events = []
        ids = set()
        for path in sorted(self.folder.glob('*.json')):
            record = _read(path)
            _require(all(record.get(key) == value for key, value in self.binding.items()), 'batch observation belongs to another plan')
            _require(record['event'] != 'verified' or run_id_valid(record.get('run_id')),
                     'verified observation has no valid run ID')
            if record.get('run_id') is not None:
                _require(run_id_valid(record['run_id']), 'invalid run ID in batch observation')
                ids.add(record['run_id'])
            self.events.append(record)
        _require(len(ids) <= 1, 'batch observations disagree about the idempotent run')
        self.run_id = next(iter(ids), None)

    def append(self, event, **details):
        from quant_research.adapters.storage import write_json

        self.folder.mkdir(parents=True, exist_ok=True)
        record = {**self.binding, 'event': event, 'run_id': self.run_id,
                  'observed_at': datetime.now(timezone.utc).isoformat(), **details}
        order = len(self.events) + 1
        write_json(self.folder / f'{order:06}-{uuid4().hex}.json', record)
        self.events.append(record)
        return record


def _call(client, journal, action, *, tries, interval, transport, **arguments):
    from quant_research_backtest_service.protocol import ServiceError

    for attempt in range(1, tries + 1):
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.perf_counter()
        try:
            response = client(action, **arguments)
            transport.append({'action': action, 'attempt': attempt, 'started_at': started_at,
                              'finished_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.perf_counter() - started})
            return response
        except ServiceError as error:
            observed = {'action': action, 'attempt': attempt, 'started_at': started_at,
                        'finished_at': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.perf_counter() - started,
                        'failure': error.code, 'http_status': error.status}
            transport.append(observed)
            journal.append('request_failed', action=action, failure=error.code, http_status=error.status, attempt=attempt,
                           http_requests=[observed])
            if error.status not in RETRYABLE_HTTP or attempt == tries:
                raise
            time.sleep(interval)


def _status(response, plan, existing_run):
    from quant_research_backtest_service.protocol import run_id_valid

    _require(response['trial_id'] == plan['trial_id'] and response['definition_sha256'] == plan['definition_sha256']
             and run_id_valid(response['run_id']) and (existing_run is None or response['run_id'] == existing_run)
             and response['state'] in ACTIVE | FAILED | {'succeeded'}, 'API response belongs to another run or has an unknown state')
    return response


def _checkpoint_payload(observed, journal, trust, allow_legacy):
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.protocol import canonical_bytes

    payload = observed['payload']
    core = {'run_id': journal.run_id, 'plan_sha256': journal.binding['plan_sha256'], 'sha256': canonical_hash(payload)}
    if set(observed) == {*core, 'payload'}:
        _require(allow_legacy and all(observed[key] == value for key, value in core.items()),
                 'unsigned legacy operator checkpoint is unapproved or differs')
        return payload, 'legacy_digest_bound_unsigned'

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    _require(trust is not None, 'signed operator checkpoint requires an installed public trust record')
    claims = {**core, 'schema': 'qr-backtest-stage-checkpoint-v1', 'stage': 'replay', 'environment': trust['environment'],
              'build_sha256': trust['build_sha256'], 'key_id': trust['key_id']}
    _require(set(observed) == {*claims, 'payload', 'signature'} and all(observed[key] == value for key, value in claims.items()),
             'signed operator checkpoint scope differs')
    public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(trust['public_key_hex']))
    public_key.verify(bytes.fromhex(observed['signature']), canonical_bytes(claims))
    return payload, 'ed25519_signed_replay_checkpoint'


def _counts(manifest, journal, operator_audit, trust, allow_legacy):

    computations = Counter(account['computation_id'] for account in manifest['accounts'])
    counts = {'role_accounts': computations.total(), 'distinct_computations': len(computations),
              'logical_aliases': computations.total() - len(computations), 'new_accounts': None,
              'reused_verified_accounts': None, 'account_work_source': 'unavailable'}
    if operator_audit is None:
        return counts
    checkpoint = operator_audit / journal.run_id / 'replay.json'
    observed = _read(checkpoint)
    payload, guarantee = _checkpoint_payload(observed, journal, trust, allow_legacy)
    receipt = payload['receipt']
    _require(Counter(row['account_id'] for row in receipt['accounts'].values()) == computations,
             'operator replay counts do not match signed computation identities')
    new = receipt['new_accounts']
    reused = receipt.get('reused_verified_accounts', 0)
    _require(type(new) is int and type(reused) is int and min(new, reused) >= 0 and new + reused == len(computations)
             and receipt.get('logical_aliases', counts['logical_aliases']) == counts['logical_aliases'],
             'operator actual work counts do not match signed role coverage')
    return {**counts, 'new_accounts': new, 'reused_verified_accounts': reused, 'replay_input': receipt['replay_input'],
            'account_work_source': {'path': str(checkpoint), 'checkpoint_payload_sha256': observed['sha256'],
                                    'guarantee': guarantee}}


def collect_one(evidence, fingerprint, plan, *, client, verify, operator_audit=None, poll=2.0,
                wait_seconds=None, network_tries=3, checkpoint_trust=None, allow_legacy_checkpoint=False,
                idempotency_key=None):
    """Resume a known job or submit once. Return whether the next plan may be submitted."""
    from quant_research.core.experiment import canonical_hash

    started = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat()
    transport = []
    readback = None
    journal = Observations(evidence, fingerprint, plan)
    prior = next((event for event in reversed(journal.events) if event['event'] == 'verified'), None)
    phase = 'status' if journal.run_id else 'submit'
    call = lambda action, **kwargs: _call(client, journal, action, tries=network_tries, interval=poll, transport=transport, **kwargs)
    timing = lambda: {'client_started_at': started_at, 'http_requests': list(transport), 'independent_readback_seconds': readback,
                      'client_seconds_including_readback': time.perf_counter() - started}
    try:
        if prior is None:
            if journal.run_id is None:
                key = idempotency_key or 'replay-' + fingerprint
                response = _status(call('submit', trial_id=plan['trial_id'], definition_sha256=plan['definition_sha256'],
                                        idempotency_key=key), plan, None)
                journal.run_id = response['run_id']
                journal.append('submitted', state=response['state'], service_created_at=response['created_at'],
                               idempotency_key=key, **timing())
            else:
                response = _status(call('status', run_id=journal.run_id), plan, journal.run_id)
            phase = 'status'
            seen = None
            while response['state'] in ACTIVE:
                state = response['state']
                if state != seen:
                    journal.append('service_state', state=state, service_updated_at=response['updated_at'], **timing())
                    seen = state
                if wait_seconds is not None and time.perf_counter() - started >= wait_seconds:
                    return journal.append('waiting', state=state, **timing()), False
                time.sleep(poll)
                response = _status(call('status', run_id=journal.run_id), plan, journal.run_id)
            if response['state'] in FAILED:
                return journal.append('service_failed', state=response['state'], failure=response['failure'],
                                      service_updated_at=response['updated_at'], **timing()), True
            phase = 'result'
            envelope = call('result', run_id=journal.run_id)
        else:
            envelope = prior['envelope']
        phase = 'independent_readback'
        verification_started = time.perf_counter()
        try:
            manifest = verify(plan, fingerprint, journal.run_id, envelope)
        finally:
            readback = time.perf_counter() - verification_started
        phase = 'operator_audit'
        counts = _counts(manifest, journal, operator_audit, checkpoint_trust, allow_legacy_checkpoint)
        if prior is not None and operator_audit is None and prior['account_work_source'] != 'unavailable':
            recorded = ('new_accounts', 'reused_verified_accounts', 'replay_input', 'account_work_source')
            counts.update({key: prior[key] for key in recorded})
        elapsed = time.perf_counter() - started
        if prior is not None and prior is journal.events[-1] and all(prior.get(k) == value for k, value in counts.items()):
            return {**prior, 'reused_verified_observation': True, 'client_seconds_including_readback': elapsed}, True
        return journal.append('verified', state='succeeded', envelope=envelope, artifact=manifest['artifact_ref'],
                              outcome_sha256=canonical_hash(manifest['evaluation']), **counts,
                              **timing()), True
    except Exception as error:
        record = journal.append('collection_failed', phase=phase, failure=getattr(error, 'code', type(error).__name__),
                                **timing())
        return record, phase in ('result', 'independent_readback', 'operator_audit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('plans', type=Path, nargs='*')
    parser.add_argument('--plan-dir', type=Path, action='append', default=[])
    parser.add_argument('--lane', action='append', default=[], help='Select registered plans for this lane')
    parser.add_argument('--task-id', action='append', default=[], help='Select plans from this original research run')
    parser.add_argument('--priority', metavar='REGISTERED_PLAN', type=Path, action='append', default=[])
    parser.add_argument('--principal', default='research')
    parser.add_argument('--installed-client', action='store_true',
                        help='Submit and verify through the repository client.ps1 for this installed release')
    parser.add_argument('--operator-audit', type=Path, help='Volume containing this environment’s protected run directories')
    parser.add_argument('--allow-legacy-checkpoint', action='store_true',
                        help='Allow the older digest-bound operator checkpoint without a stage signature')
    parser.add_argument('--poll-seconds', type=float, default=2.0)
    parser.add_argument('--wait-seconds', type=float)
    parser.add_argument('--network-tries', type=int, default=3)
    parser.add_argument('--keep-going', action='store_true', help='Continue after a known terminal service or collection failure')
    parser.add_argument('--pause-file', type=Path,
                        help='Finish the active cell, then stop before the next one while this file exists')
    parser.add_argument('--check-only', action='store_true', help='Validate the selection without submitting or writing evidence')
    args = parser.parse_intermixed_args()
    _require(args.poll_seconds > 0 and args.network_tries > 0 and (args.wait_seconds is None or args.wait_seconds > 0),
             'polling and retry limits must be positive')
    root = args.release.resolve(strict=True)
    sys.path.insert(0, str(root / 'src'))
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.owner_lock import exclusive_owner
    from quant_research_backtest_service.cli import dispatch
    from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation

    settings = _read(root / 'installation.json')
    registry = PlanRegistry([], plan_dir=root / 'plans')
    binding = dict(principal=args.principal, build=settings['build_sha256'])
    frozen = args.evidence / 'batch-selection.json'
    if not any((args.plans, args.plan_dir, args.priority, args.lane, args.task_id)) and frozen.is_file():
        selected = resume_selection(frozen, registry, **binding)
    else:
        selected = select_plans(registry, args.plans, args.plan_dir, args.priority, **binding,
                                lanes=args.lane, tasks=args.task_id)
    if args.check_only:
        print(json.dumps([{'trial_id': plan['trial_id'], 'plan_sha256': digest} for digest, plan in selected], indent=2))
        return 0
    if not os.environ.get('QR_BACKTEST_TOKEN'):
        os.environ.setdefault('QR_BACKTEST_TOKEN_FILE', str(root.parents[1] / 'private/client.token'))
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])

    def installed_client(*arguments):
        script = Path(__file__).resolve().parents[2] / 'ops/backtest_service/client.ps1'
        env = {**os.environ, 'QR_BACKTEST_RELEASE_NAME': root.name}
        env.pop('QR_BACKTEST_INSTANCE', None)
        _require(root == (Path(env['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering/releases' / root.name).resolve(),
                 'research client must bind the registered local installation')
        output = subprocess.check_output(['pwsh', '-NoProfile', '-File', str(script), *arguments], env=env,
                                         creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        return json.loads(output)

    def client(action, **kwargs):
        if args.installed_client and action == 'submit':
            return installed_client('submit', '--trial-id', kwargs['trial_id'],
                                    '--definition-sha256', kwargs['definition_sha256'],
                                    '--idempotency-key', kwargs['idempotency_key'])
        return dispatch(argparse.Namespace(url=f"http://127.0.0.1:{settings['port']}", action=action, **kwargs))

    def verify(plan, fingerprint, run_id, envelope):
        if args.installed_client:
            checked = installed_client('verify', run_id, plan['trial_id'], plan['definition_sha256'])
            _require(checked['artifact'] == envelope['manifest']['artifact_ref'] and checked['run_id'] == run_id,
                     'published client and batch received different signed results')
        return verify_attestation(envelope, {settings['key_id']: settings['public_key_hex']},
                                  environment=settings['environment'], trial_id=plan['trial_id'], task_id=plan['task_id'],
                                  lane=plan['lane'], run_id=run_id, definition_sha256=plan['definition_sha256'],
                                  plan_revision=plan['plan_revision'], build_sha256=settings['build_sha256'],
                                  plan_sha256=fingerprint, expected_accounts=plan['accounts'], resolve_many=store.resolve_many)

    with exclusive_owner(args.evidence / 'period-batch.lock', metadata={'operation': 'collect_backtests'}):
        freeze_selection(args.evidence, selected, settings)
        failed = False
        for fingerprint, plan in selected:
            if args.pause_file is not None and args.pause_file.is_file():
                print(json.dumps({'event': 'batch_paused', 'next_trial_id': plan['trial_id']}), flush=True)
                return 2
            record, may_continue = collect_one(args.evidence, fingerprint, plan, client=client, verify=verify,
                                               operator_audit=args.operator_audit, poll=args.poll_seconds,
                                               wait_seconds=args.wait_seconds, network_tries=args.network_tries,
                                               checkpoint_trust=settings, allow_legacy_checkpoint=args.allow_legacy_checkpoint)
            print(json.dumps({k: record.get(k) for k in ('trial_id', 'run_id', 'event', 'state', 'new_accounts',
                                                        'reused_verified_accounts', 'failure')}, ensure_ascii=False), flush=True)
            if record['event'] != 'verified':
                failed = True
                if not args.keep_going or not may_continue:
                    break
        return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
