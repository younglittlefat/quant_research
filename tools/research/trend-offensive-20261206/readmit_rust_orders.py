"""Readmit the original formed orders of a failed trend round to its repaired daily service."""
import argparse
from pathlib import Path

from prepare_rust_orders import (COHORT_ORDER, CentralStore, _archive_files, admit, daily_release,
                                 file_hash, keep, read, reference, transport_manifest)


def readmit(study):
    original = read(study / 'service-transport-v1.json')
    old = Path(read(study / 'release-path.json')['path'])
    release = daily_release()
    settings = read(release / 'installation.json')
    if (file_hash(old / 'qr-backtest.exe') != original['build_sha256']
            or file_hash(release / 'qr-backtest.exe') != settings['build_sha256']
            or settings['build_sha256'] == original['build_sha256']
            or any(settings[k] != original[k] for k in ('archive_root', 'store_prefix', 'environment'))):
        raise ValueError('Readmission requires a new build in the same engineering queue')
    root = study / 'service-repair' / settings['build_sha256']
    plans = {}
    for cohort in COHORT_ORDER:
        old_ref = original['plan_refs'][cohort]
        path = Path(old_ref['path'])
        if reference(path) != old_ref:
            raise ValueError(f'Original registered plan changed for {cohort}')
        plan = read(path)
        directory = root / cohort
        directory.mkdir(exist_ok=True, parents=True)
        formed = study / 'order-formation' / cohort / 'formed-study.json'
        new = admit(directory, formed, release, plan['trial_id'], source_release=old)
        plans[cohort] = reference(new)
        print(f'{cohort} {plans[cohort]["sha256"]}', flush=True)
    transport = keep(root / 'service-transport.json',
                     transport_manifest(original['task_id'], settings, read(study / 'provider.json'),
                                        plans, prior=original))
    _archive_files(CentralStore(), [transport, *(Path(ref['path']) for ref in plans.values())])
    return transport


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    print(readmit(parser.parse_args().study.resolve()))
