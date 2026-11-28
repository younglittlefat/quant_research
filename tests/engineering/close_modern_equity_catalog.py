"""Bind original SignalFSTA, SignalEMN and legacy C5 sources in a clean child."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from uuid import uuid4

from close_modern_aer_catalog import checkout_free_reads, is_nas, reference, write


SCRIPT = Path(__file__).resolve()
SOURCE = SCRIPT.parents[2] / 'src'
GROUPS = ('research-fsta-signal-20261105.json', 'research-fsta-signal-20261105-recovery.json',
          'research-fsta-workflow-20261106.json', 'research-legacy-top10-emn-20261115.json')


def checks(execution, stage):
    from quant_research_backtest_service.historical_replay import _Accounts, _manifest, logical_account

    workload = _Accounts(execution, stage)
    if workload.engines not in ({'SignalFSTA'}, {'SignalEMN'}, {'C5PeriodEMN'}):
        raise ValueError(f'Unexpected original accounts {workload.engines}')
    checked, recovery_views, engine = [], {}, next(iter(workload.engines))
    for name in workload.accounts:
        _, _, _, _, identity = workload.by_name(name)
        if hasattr(workload, 'original_manifest'):
            _, manifest, recovered = workload.original_manifest(name)
        else:
            _, manifest = _manifest(workload.source_root, workload.gold[name], workload.workspace)
            recovered = {}
        if manifest['identity']['engine'] != identity['engine'] or engine != identity['engine']:
            raise ValueError('Prepared account has a different economic engine')
        role, scenario = logical_account(name, workload.plan)
        checked.append({'role': role, 'scenario': scenario, 'original_computation_id': workload.gold[name]['account_id']})
        if recovered:
            recovery_views[name] = recovered['original_recovery_views']
    return {'engine': engine, 'logical_roles': len(checked),
            'distinct_original_accounts': len({item['original_computation_id'] for item in checked}),
            'matched_roles': checked, 'recovery_audit_views': recovery_views, 'funded_replays': 0}


def _child(draft, stage):
    from quant_research.adapters import central
    from quant_research.continuity.contracts import environment_identity
    from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope

    if any(k in os.environ for k in ('HOME', 'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH')) or any(
            k.startswith(('MYSQL_', 'QR_BACKTEST_READ_', 'TUSHARE')) for k in os.environ):
        raise RuntimeError('Historical identity preflight inherited credentials or a user home')
    row = json.loads(draft.read_bytes())
    observed = environment_identity()
    if row['environment'] and row['environment'] != observed or Path.cwd() != stage:
        raise ValueError('Historical child interpreter, thread or working directory differs')
    lookups = set()
    with historical_catalog_scope(row['execution']), checkout_free_reads():
        state = central._EVIDENCE_READ.get()
        catalog = state['store']

        class Recorder:
            def resolve(self, digest):
                path = catalog.resolve(digest)
                lookups.add(digest)
                return path

            def resolve_many(self, digests):
                return {digest: self.resolve(digest) for digest in dict.fromkeys(digests)}

        state['store'] = Recorder()
        counts = checks(row['execution'], stage)
    print(json.dumps({**counts, 'credential_free': True, 'home_free': True, 'observed_environment': observed,
                      'original_environment_recorded': bool(row['environment']),
                      'child_observed_digests': sorted(lookups),
                      'source_root': str(Path(os.environ['PYTHONPATH'])), 'workspace': str(stage)}, sort_keys=True))


def groups(root, family, item, cohort):
    if family == 'C5':
        output = []
        for source in sorted((root / 'execution-ready' / 'equity_market_neutral').glob('E53-*.json')):
            row = json.loads(source.read_bytes())
            if not row['execution'].get('c5_inputs_ref') or item and row['item_id'] != item or cohort and row['cohort'] != cohort:
                continue
            if row['state'] != 'descriptor_ready' or row['preflight_missing'] or row['environment']:
                raise ValueError(f'Unexpected archived C5 descriptor state: {source}')
            output.append((reference(source), row))
        return output
    eligible = {}
    for filename in GROUPS:
        path = root / 'admitted' / filename
        source_ref = reference(path)
        for row in json.loads(path.read_bytes())['rows']:
            name = row['item_id']
            if not name.startswith(family) or item and name != item or cohort and row['cohort'] != cohort:
                continue
            key = name, row['cohort']
            if key in eligible:
                previous = eligible[key][1]
                if ('recovery' not in filename or previous['state'] == 'descriptor_ready'
                        or any(previous[field] != row[field] for field in ('comparison_id', 'candidate_id', 'result_ref'))):
                    raise ValueError(f'Ambiguous scoped comparison {key}')
            eligible[key] = source_ref, row
    for key, (_, row) in eligible.items():
        if row['state'] != 'descriptor_ready':
            raise ValueError(f'Original row not admitted {key}: {row.get("reason")}')
    # Close representative short cash-start windows across each definition
    # before the longer continuous volumes. Selection and identities are fixed.
    return sorted(eligible.values(), key=lambda pair: (pair[1]['cohort'] == 'continuous',
                  pair[1]['cohort'], pair[1]['item_id']))


def _launch_child(candidate, stage, source, label):
    from quant_research_backtest_service.child import _environment

    draft = stage / f'{label}-draft.json'
    write(draft, candidate)
    env = _environment(candidate['execution'].get('process_environment', {'PYTHONHASHSEED': '0'}), False, source)
    log = stage / f'{label}-child.stderr.log'
    with log.open('xb') as errors:
        process = subprocess.run([sys.executable, '-s', '-B', str(SCRIPT), '--child', str(draft), str(stage)],
            env=env, cwd=stage, stdout=subprocess.PIPE, stderr=errors,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)
    if process.returncode:
        return None, log
    return json.loads(process.stdout), log


def run_one(root, original, row, source, store, cache, verified_lookups):
    from quant_research.continuity.contracts import environment_identity
    from quant_research_backtest_service.historical_replay_catalog import freeze_historical_catalog, observe_operator_lookups

    slug = f'{row["item_id"]}-{row["cohort"]}-equity-source-v2'
    output = root / 'execution-ready-v2' / row['lane']
    output.mkdir(parents=True, exist_ok=True)
    destination = output / (slug + '.json')
    if destination.is_file():
        saved = json.loads(destination.read_bytes())
        if saved['supersedes_descriptor_group'] != original or saved['comparison_id'] != row['comparison_id']:
            raise ValueError('Existing child identity evidence belongs to another comparison')
        proof_ref = saved['catalog_preflight_ref']
        proof_file = Path(proof_ref['path'])
        proof = json.loads(proof_file.read_bytes())
        catalog = saved['execution']['archive_catalog_ref']
        if (reference(proof_file) != proof_ref or reference(Path(catalog['path'])) != catalog
                or proof['catalog_ref'] != catalog or proof.get('credential_free') is not True
                or proof.get('home_free') is not True or proof['funded_replays'] != 0
                or proof['logical_roles'] != saved['matched_original_identities']):
            raise ValueError('Existing child preflight or source catalogue differs')
        verified_lookups[original['sha256']].update(proof['observed_digests'])
        return {'descriptor_ref': reference(destination), 'catalog_preflight_ref': proof_ref, 'resumed': True}
    stage = root / 'modern-equity-preflight-v2' / slug / uuid4().hex
    stage.mkdir(parents=True)
    started, tick = datetime.now(timezone.utc).isoformat(), perf_counter()
    execution = {key: value for key, value in row['execution'].items() if key != 'archive_catalog_ref'}
    execution['workspace'] = str(stage)
    old_root = Path(execution['original_account_root'])
    c5_restored = 'c5_inputs_ref' in execution and old_root.is_absolute() and not old_root.exists()
    if (row['environment'] and row['environment'] != environment_identity()
            or not (is_nas(old_root) or c5_restored)):
        raise ValueError('Operator source root or original interpreter context differs')
    candidate = {**row, 'execution': execution, 'supersedes_descriptor_group': original}
    final_path = stage / 'read-only-catalog.json'

    def bind(path, digests):
        return freeze_historical_catalog(execution, row['account_inventory'], path, store=store,
                                         source_graph=False, register_only=True, observed_digests=digests)

    child, provisional = None, None
    prior = verified_lookups[original['sha256']]
    if row['item_id'].startswith('FSTA1') and prior:
        # A provisional catalog shares only the already-verified CAS source reads
        # from this original descriptor group. Every account is still prepared.
        provisional = bind(stage / 'previously-observed-catalog.json', prior)
        execution['archive_catalog_ref'] = provisional
        child, errors = _launch_child(candidate, stage, source, 'existing-closure')
        if child is None and 'historical object is absent from the admitted read-only catalog' not in errors.read_text(
                encoding='utf-8', errors='replace'):
            raise ValueError(f'Credential-free child failed: {errors}')
        if child is not None:
            reads = set(child['child_observed_digests'])
            catalog = bind(final_path, reads)
            seen = json.loads(Path(provisional['path']).read_bytes())['objects']
            admitted = json.loads(final_path.read_bytes())['objects']
            if any(seen[digest] != admitted.get(digest) for digest in reads):
                raise ValueError('Published archive authority differs from the exact child reads')
            execution['archive_catalog_ref'] = catalog

    if child is None:
        with observe_operator_lookups(store) as reads, checkout_free_reads():
            if row['item_id'].startswith('EMN42'):
                from close_modern_emn_source import freeze_emn_source

                execution['emn_packet_source_ref'] = freeze_emn_source(execution, root, cache)
            operator = checks(execution, stage)
        catalog = bind(final_path, reads)
        execution['archive_catalog_ref'] = catalog
        child, errors = _launch_child(candidate, stage, source, 'cold-closure')
        if child is None:
            raise ValueError(f'Credential-free child failed: {errors}')
        if (child['matched_roles'] != operator['matched_roles'] or child['recovery_audit_views'] != operator['recovery_audit_views']
                or not set(child['child_observed_digests']) <= reads):
            raise ValueError('Operator and child role/account identities or archive reads differ')
    verified_lookups[original['sha256']].update(reads)
    receipt = {**child, 'catalog_ref': catalog, 'provisional_catalog_ref': provisional, 'observed_digests': sorted(reads),
               'started_at': started, 'finished_at': datetime.now(timezone.utc).isoformat(),
               'wall_seconds': perf_counter() - tick}
    receipt_path = stage / 'preflight.json'
    write(receipt_path, receipt)
    candidate.update(state='descriptor_ready', matched_original_identities=child['logical_roles'],
                     original_funded_replays=0, catalog_preflight_ref=reference(receipt_path))
    write(destination, candidate)
    return {'descriptor_ref': reference(destination), 'catalog_preflight_ref': reference(receipt_path),
            'logical_roles': child['logical_roles'], 'observed_digests': len(reads)}


def main():
    if sys.argv[1:2] == ['--child']:
        _child(*map(Path, sys.argv[2:]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('--family', choices=('FSTA', 'FSTA10', 'FSTA11', 'EMN42', 'C5'), required=True)
    parser.add_argument('--item')
    parser.add_argument('--cohort')
    parser.add_argument('--source', type=Path, default=SOURCE)
    args = parser.parse_args()
    root, source = args.inventory.resolve(strict=True), args.source.resolve(strict=True)
    if not is_nas(root) or 'tests' not in root.parts or root.name != 'inventory':
        raise ValueError('Preflight must publish within the independent engineering NAS inventory')
    from quant_research.adapters.central import CentralStore

    from collections import defaultdict
    store, cache, verified_lookups = CentralStore(), {}, defaultdict(set)
    selected = groups(root, args.family, args.item, args.cohort)
    if not selected:
        raise ValueError('No original cells match the selection')
    failures = 0
    for original, row in selected:
        identity = {key: row[key] for key in ('item_id', 'cohort', 'comparison_id')}
        try:
            result = run_one(root, original, row, source, store, cache, verified_lookups)
        except Exception as error:
            failures += 1
            result = {'error': f'{type(error).__name__}: {error}'}
            failed = root / 'modern-equity-preflight-v2' / 'failures'
            failed.mkdir(parents=True, exist_ok=True)
            evidence = failed / f'{row["item_id"]}-{row["cohort"]}-{uuid4().hex}.json'
            write(evidence, {**identity, **result, 'original': original,
                             'observed_at': datetime.now(timezone.utc).isoformat()})
            result['failure_ref'] = reference(evidence)
        print(json.dumps({**identity, **result}, ensure_ascii=True), flush=True)
    return int(failures > 0)


if __name__ == '__main__':
    raise SystemExit(main())
