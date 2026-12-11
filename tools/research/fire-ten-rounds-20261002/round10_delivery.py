"""Verify FIRE78 final independent readbacks and seal the last ended metadata logs."""
import argparse
from pathlib import Path
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
FOLDER = CHILD / 'reports' / RUN
DESTINATION = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-10/final-delivery-check.json'


def main(commit):
    assert not DESTINATION.exists()
    assert subprocess.check_output(['git', '-C', str(CHILD), 'rev-parse', 'HEAD'], text=True).strip() == commit
    assert not subprocess.check_output(['git', '-C', str(CHILD), 'status', '--porcelain'], text=True).strip()
    store = CentralStore()
    accepted = read_json(DESTINATION.parent / 'bank_fire_cashflow-acceptance.json')
    body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    assert body['status'] == 'completed' and revision == accepted['session_revision']
    completion = read_json(FOLDER / 'completion.json')
    assert completion['ready'] and (completion['N'], completion['M'], completion['R']) == (5, 5, 5)
    assert completion['closeout_ref'] == body['closeout_ref']
    assert all(Path(p).is_relative_to(CHILD) and Path(p).is_dir() for p in completion['local_delivery_roots'])
    refs = [reference(Path(__file__)), reference(FOLDER / 'completion.json'), body['closeout_ref']]
    checks = []
    for name, readback_key in [('archive', 'readbacks'), ('stable-completion-archive', 'independent_readbacks')]:
        path = FOLDER / 'receipts' / (name + '.json')
        receipt = read_json(path)
        assert receipt['status'] == 'completed'
        refs.append(reference(path))
        for group, bundle in receipt['bundles'].items():
            manifest = read_json(store.resolve(bundle['sha256']))
            info = receipt[readback_key][group]
            destination = Path(info['path'])
            assert destination.is_relative_to(CHILD) and len(manifest['files']) == info['files']
            assert all(file_hash(destination / key) == value['sha256'] for key, value in manifest['files'].items())
            checks.append({'phase': name, 'group': group, 'bundle': bundle, 'independent_readback': info})
    ended_path = FOLDER / 'receipts/ended-delivery-stdout-archive.json'
    ended = read_json(ended_path)
    refs.append(reference(ended_path))
    for row in ended['ended_logs']:
        assert file_hash(Path(row['ref']['path'])) == row['ref']['sha256']
        refs.append(row['ref'])
    final_streams = [reference(Path(p)) for p in ended['excluded_current_registration_streams']]
    assert len(final_streams) == 2
    refs += final_streams
    clock = read_json(FOLDER / 'receipts/final-timing.json')
    assert clock['closeout_ref'] == body['closeout_ref']
    row = next(row for row in clock['overview'] if row['run_id'] == RUN)
    assert row['task_clock_valid'] and row['status'] == 'completed' and row['uncovered_seconds'] >= 0
    refs += [reference(FOLDER / 'receipts/final-timing.json'), clock['full_clock_ref']]
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(DESTINATION, {'status': 'passed', 'run_id': RUN, 'child_commit': commit,
                             'session_revision': revision, 'independent_readback_checks': checks,
                             'independent_readback_file_hashes': sum(row['independent_readback']['files'] for row in checks),
                             'last_ended_registration_streams': final_streams,
                             'timing': row, 'local_delivery_roots': completion['local_delivery_roots'],
                             'archive': archive, 'refs': refs, 'NAS_readback': True, 'parent_backtests': 0,
                             'scope': 'After child returned clean commit and stopped all writers, parent rechecked immutable independent readbacks and registered the two previously active, now ended metadata streams.'})
    store.archive_evidence([reference(DESTINATION)], ROOT)
    store.resolve(reference(DESTINATION)['sha256'])
    print('FIRE78 final readback file hashes and ended metadata stdout verified; clean child commit and central revision bound.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('commit')
    main(parser.parse_args().commit)
