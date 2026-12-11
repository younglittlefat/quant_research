"""Read and reconcile the completed A/B/D V3 accounts against the sealed finalists."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from review_accounts import HELPER, clean, compare, read_source
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.ledger import Ledger, identity


WINDOWS = {
    'V3-Early': {'start': '2015-01-05', 'end': '2017-12-29', 'sessions': 732},
    'V3-Recent': {'start': '2025-01-02', 'end': '2026-12-07', 'sessions': 467},
}


def main(args):
    started = datetime.now(timezone.utc).isoformat()
    clock = time.perf_counter()
    acceptance_raw = args.acceptance.read_bytes()
    if sha256(acceptance_raw).hexdigest() != args.acceptance_sha256:
        raise ValueError('Root acceptance SHA differs')
    acceptance = json.loads(acceptance_raw)
    if acceptance['campaign_id'][4].upper() not in ('A', 'B', 'D'):
        raise ValueError('Campaign is outside the released scope')
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    sealed_ref = acceptance['refs']['sealed_audit']
    sealed_raw = store.resolve(sealed_ref['sha256']).read_bytes()
    if len(sealed_raw) != sealed_ref['bytes'] or sha256(sealed_raw).hexdigest() != sealed_ref['sha256']:
        raise ValueError('Sealed audit differs from Root acceptance')
    sealed = json.loads(sealed_raw)
    audit = Ledger(store).audit(acceptance['campaign_id'])
    if audit != json.loads(args.audit.read_bytes()) or audit['campaign']['phase'] != 'unsealed':
        raise ValueError('V3 export differs from the current central audit')
    finalists = acceptance['finalists']
    ids = [item['trial_id'] for item in finalists]
    if sealed['campaign']['finalists'] != ids or audit['campaign']['finalists'] != ids:
        raise ValueError('Finalists differ from the sealed release')
    parent_id = acceptance.get('parent_control', acceptance.get('v1_control'))
    parent_finalists = [item for item in finalists if item['kind'] == 'inherited_control']
    if len(parent_finalists) != 1 or parent_finalists[0]['trial_id'] != parent_id:
        raise ValueError('Inherited parent finalist differs from the release')
    originals = {row['id']: row for row in sealed['trials'] if row['vault'] == 'V1'}
    rows = [row for row in audit['trials'] if row['vault'] in ('V3-Early', 'V3-Recent')]
    if len(rows) != 6 or audit['campaign']['counts']['V3'] != 6:
        raise ValueError('V3 reservation count differs from the frozen batch')
    by_id = {item['trial_id']: item for item in finalists}
    seen = set()
    for row in rows:
        key = (row['finalist'], row['vault'])
        if key in seen or row['finalist'] not in by_id:
            raise ValueError('Unexpected or duplicate V3 finalist window')
        seen.add(key)
        original = originals[row['finalist']]
        if (row['definition'] != by_id[row['finalist']]['definition']
                or original['definition'] != row['definition'] or original['spec'] != row['spec']
                or identity(row['spec']) != row['definition']):
            raise ValueError('V3 definition differs from sealed finalist')
    expected = {(tid, vault) for tid in ids for vault in ('V3-Early', 'V3-Recent')}
    if seen != expected:
        raise ValueError('V3 account matrix is incomplete')
    summary = json.loads(args.summary.read_bytes())
    summaries = {(row['finalist'], row['vault']): row for row in summary['trials']
                 if row['vault'] in ('V3-Early', 'V3-Recent')}
    readback = FrozenReadback(lambda ref: ref['path'])
    cache, results = {}, {}
    with ServiceClient() as client:
        for row in sorted(rows, key=lambda item: (item['vault'], item['finalist'])):
            key = (row['finalist'], row['vault'])
            result = {'trial_id': row['id'], 'finalist': row['finalist'], 'definition': row['definition'],
                      'vault': row['vault'], 'status': row['status'], 'exposure': 'contaminated_retest'}
            results[key] = result
            if row['status'] == 'failed':
                result['error'] = row['error']
                continue
            if row['status'] != 'done':
                raise ValueError('V3 has an unfinished trial')
            run, artifact = row['receipt'].split('/')
            summary_row = summaries[key]
            if summary_row['run_id'] != run or summary_row['artifact']['sha256'] != artifact:
                raise ValueError('V3 summary receipt differs from central audit')
            job = client.status(run)
            receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True, include_plan=True)
            if receipt['artifact']['sha256'] != artifact:
                raise ValueError('V3 artifact differs from central audit')
            if {(a['role'], a['scenario']) for a in receipt['accounts']} != {('candidate', 'normal'), ('base', 'normal')}:
                raise ValueError('Unexpected V3 account roles or scenarios')
            admission = json.loads(HELPER.resolved_bytes(store, receipt['verified_plan']['execution']['admission_ref']))
            strategy = json.loads(HELPER.resolved_bytes(store, admission['strategy_ref']))
            _, targets = HELPER.read_frozen_targets(store, admission)
            HELPER.validate_strategy_formation(strategy, row, targets)
            result['accounts'] = {}
            for account in receipt['accounts']:
                metric, = [item for item in summary_row['accounts'] if item['role'] == account['role']
                           and item['scenario'] == account['scenario']]
                window = {name: metric[name] for name in ('start', 'end', 'sessions')}
                if window != WINDOWS[row['vault']]:
                    raise ValueError('V3 window differs from the frozen window')
                source = {'run_id': run, 'artifact_sha256': artifact,
                          **{name: account[name] for name in ('role', 'scenario', 'cohort', 'computation_id')}}
                result['accounts'][account['role']] = read_source(client, store, readback, source, window, cache)
            print(f'verified {row["vault"]} {row["finalist"]} {run}', flush=True)
    for key, result in results.items():
        if result['status'] != 'done':
            continue
        parent = results[(parent_id, key[1])]
        result['comparisons'] = {'base': compare(result['accounts']['candidate'], result['accounts']['base']),
                                 'parent': (compare(result['accounts']['candidate'], parent['accounts']['candidate'])
                                            if parent['status'] == 'done' else None)}
    output = clean({'schema': 'qr-r108-v3-original-review-v1', 'campaign_id': acceptance['campaign_id'],
                    'acceptance_sha256': args.acceptance_sha256, 'sealed_audit_ref': sealed_ref,
                    'unsealed_audit_sha256': sha256(args.audit.read_bytes()).hexdigest(),
                    'finalists': finalists, 'started_at': started,
                    'completed_at': datetime.now(timezone.utc).isoformat(),
                    'wall_seconds': time.perf_counter() - clock, 'verified_unique_runs': len(cache),
                    'trials': list(results.values())})
    raw = json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8') + b'\n'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'output': str(args.output), 'sha256': sha256(raw).hexdigest(),
                      'bytes': len(raw), 'runs': len(cache)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acceptance', type=Path, required=True)
    parser.add_argument('--acceptance-sha256', required=True)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    main(parser.parse_args())
