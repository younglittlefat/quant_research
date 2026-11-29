"""Rebind admitted FIRE reserve plans to a new trusted release and original CAS inputs."""

import argparse
from pathlib import Path
import sys

from admit import publish


def original_cas(store, execution):
    from quant_research_backtest_service.historical_replay import _load, _read_original_manifest
    from quant_research_backtest_service.historical_replay_catalog import _registered_objects, historical_catalog_scope

    digests = {execution[key]['sha256'] for key in ('plan_ref', 'workload_ref', 'result_ref', 'economic_review_ref')}
    with historical_catalog_scope(execution):
        workspace, _, _, _, _, gold, _, account_root, _ = _load(execution)
        for original in {value['account_id']: value for value in gold.values()}.values():
            _, manifest = _read_original_manifest(account_root, original, workspace)
            digests.add(original['manifest_sha256'])
            digests.update(entry['sha256'] for entry in manifest['tables'].values())
    objects = {digest: {**record, 'sha256': digest} for digest, record in
               _registered_objects(store, digests, required=False).items()}
    return objects, sorted(digests - objects.keys())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('release', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    old, new = args.previous.resolve(strict=True), args.release.resolve(strict=True)
    sys.path.insert(0, str(new / 'src'))
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity.contracts import require
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.historical_fire_reserve import LANE, PREFIX, is_source_plan
    from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, plan_filename

    previous, release = [read_json(folder / 'installation.json') for folder in (old, new)]
    require(previous['environment'] == release['environment'] == 'engineering'
            and previous['store_prefix'] == release['store_prefix'] == PREFIX
            and previous['archive_root'] == release['archive_root'] and previous['key_id'] == release['key_id']
            and previous['build_sha256'] != release['build_sha256'], 'FIRE reserve release transition differs')
    store = CentralStore()
    entries = {}
    copied = set()
    for source in (*sorted((new / 'plans').glob('*.json')), *sorted((old / 'plans').glob('*.json'))):
        before = read_json(source)
        plan = {**before, 'build_sha256': release['build_sha256']}
        trial = plan['trial_id']
        if trial in copied:
            continue
        require(plan['lane'] == LANE and (is_source_plan(plan) or plan['runner'] == 'fire_reserve_reconstruction'),
                'Original approval is outside the FIRE reserve scope')
        # Already admitted documents in this release keep their exact frozen
        # bytes. Newly carried exact contracts receive their original CAS reads.
        execution = dict(plan['execution'])
        missing = []
        if source.parent == old / 'plans' and plan['runner'] == 'historical':
            objects, missing = original_cas(store, execution)
            execution['restored_source_refs'] = {**execution.get('restored_source_refs', {}), **objects}
            plan['execution'] = execution
        PlanRegistry([plan])
        name = plan_filename(trial, plan['definition_sha256'])
        publish(new / 'plans', name, canonical_bytes(plan))
        entries[trial] = {'original_approval_sha256': canonical_hash(before), 'current_approval_sha256': canonical_hash(plan),
                          'path': str(new / 'plans' / name), 'missing_original_archive_objects': missing,
                          'restored_original_objects': len(execution.get('restored_source_refs', {}))}
        copied.add(trial)
        print(trial, len(missing), flush=True)
    write_json(args.evidence, {'from_build': previous['build_sha256'], 'to_build': release['build_sha256'],
                               'plans': entries})


if __name__ == '__main__':
    main()
