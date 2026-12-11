"""Seal the last accepted serial FIRE round after full worktree preservation."""
import argparse
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
REPORT = ROOT / 'reports' / BATCH
RECEIPTS = REPORT / 'receipts/round-10'
LOGS = ROOT / 'artifacts' / BATCH / 'logs'


def archive(child_commit, merge_commit):
    store = CentralStore()
    target = RECEIPTS / 'parent-final-archive.json'
    assert not target.exists()
    retired = read_json(RECEIPTS / 'retirement.json')
    participation = read_json(RECEIPTS / 'control-participation-check.json')
    human = read_json(RECEIPTS / 'human-interpretation-check.json')
    assert retired['status'] == 'preserved_and_pruned'
    assert participation['non_base_roles_checked'] == 110 and participation['NAS_readback']
    assert human['status'] == 'passed' and human['native_roles'] == 135 and human['NAS_readback']
    merge_path = RECEIPTS / 'merge.json'
    assert not merge_path.exists()
    write_json(merge_path, {'sequence': 10, 'run_id': RUN, 'agent_name': '/root/fire_c_round_10',
                            'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
                            'child_commit': child_commit, 'parent_merge_commit': merge_commit,
                            'status': 'accepted_merged_preserved',
                            'retirement_ref': reference(RECEIPTS / 'retirement.json'),
                            'control_participation_ref': reference(RECEIPTS / 'control-participation-check.json'),
                            'human_interpretation_ref': reference(RECEIPTS / 'human-interpretation-check.json')})
    files = [p for p in RECEIPTS.glob('*') if p.is_file()]
    files += list(REPORT.glob('round-10-*.md')) + [REPORT / 'allocation-semantics-note.md']
    files += list((ROOT / 'tools/research' / BATCH).glob('round10_*.py'))
    files += [p for p in LOGS.glob('round10-*') if p.is_file() and p.name != 'round10-parent-final-archive.stdout.txt']
    child = ROOT / 'reports' / RUN
    assert child.is_dir()
    files += [p for p in child.rglob('*') if p.is_file()]
    refs = [reference(p) for p in sorted(set(files))]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'sequence': 10, 'run_id': RUN, 'refs': refs, 'archive': archived,
                        'NAS_readback': True,
                        'scope': 'Final FIRE78 parent evidence and all child report receipts after acceptance and preserved worktree. Ended stdout registered separately.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE78 parent final evidence archived', len(refs), flush=True)


def stdout():
    store = CentralStore()
    target = RECEIPTS / 'final-ended-stdout.json'
    assert not target.exists() and read_json(RECEIPTS / 'parent-final-archive.json')['NAS_readback']
    refs = [reference(LOGS / 'round10-parent-final-archive.stdout.txt')]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'sequence': 10, 'run_id': RUN, 'refs': refs, 'archive': archived,
                        'NAS_readback': True, 'scope': 'Already ended parent final-archive stdout.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE78 parent ended stdout archived.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['archive', 'stdout'])
    parser.add_argument('--child-commit')
    parser.add_argument('--merge-commit')
    args = parser.parse_args()
    if args.mode == 'archive':
        assert args.child_commit and args.merge_commit
        archive(args.child_commit, args.merge_commit)
    else:
        stdout()
