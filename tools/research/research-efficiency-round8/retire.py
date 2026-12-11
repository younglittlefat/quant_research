"""Verify Round8 worktree retirement; the actual move is native PowerShell."""
import argparse
from pathlib import Path

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RECEIPTS = ROOT/'reports/research-efficiency-round8/receipts'


def verify(lane, run_id, short, phase):
    assert short in ('aer', 'trend', 'fire', 'emn', 'fsta')
    source = Path('D:/git')/('quant-research-r8-'+short)
    preserved = Path('D:/quant-research-cleanup/20260921/round8')/source.name
    output = RECEIPTS/(short+'-retirement.json')
    audit = read_json(RECEIPTS/(lane+'-acceptance.json'))
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    body, revision = ledger.store.get('research_session', lane+'/'+run_id)
    assert body['status'] == 'completed' and audit['session_revision'] == revision
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                        for t in state['trials'].values())
    preflight = ledger.preflight()
    assert preflight['status'] == 'passed'
    ledger.store.resolve(body['closeout_ref']['sha256'])
    ledger.store.resolve_many(r['sha256'] for r in audit['checked_refs'])
    if phase == 'before':
        assert source.is_dir() and not preserved.exists() and not output.exists()
        refs = [reference(p) for folder in (source/'reports'/run_id, source/'tools/research'/run_id)
                for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        counts = ledger.store.archive_evidence(refs, ROOT)
        # Local projection of the exact central record; preserve original clock
        # and origin. This never changes a completed session's central head.
        projection = ROOT/'artifacts/research-sessions'/run_id/'session.json'
        write_json(projection, {'record': body, 'revision': revision})
        write_json(ROOT/'artifacts/research-sessions'/('active-'+lane+'.json'),
                   {'path': str(projection.resolve()), 'run_id': run_id})
        receipt = {'lane': lane, 'run_id': run_id, 'original_workspace': str(source),
                   'preserved_workspace': str(preserved), 'closeout_ref': body['closeout_ref'],
                   'session_revision': revision, 'preflight_before': preflight,
                   'valid_report_and_script_refs': refs, 'archive_counts': counts,
                   'parent_normal_accounts_NAS_readback': True,
                   'status': 'verified_before_move'}
    else:
        receipt = read_json(output)
        assert not source.exists() and preserved.is_dir()
        for ref in receipt['valid_report_and_script_refs']:
            moved = preserved/Path(ref['path']).relative_to(source)
            assert file_hash(moved) == ref['sha256']
        ledger.store.resolve_many(r['sha256'] for r in receipt['valid_report_and_script_refs'])
        receipt.update(status='preserved_and_pruned', preflight_after=preflight,
                       post_retirement_NAS_readback=True)
    write_json(output, receipt)
    ledger.store.archive_evidence([reference(output)], ROOT)
    print(short, phase, receipt['status'], 'main preflight and NAS readback passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('lane'); parser.add_argument('run_id')
    parser.add_argument('short'); parser.add_argument('phase', choices=('before', 'after'))
    args = parser.parse_args()
    verify(args.lane, args.run_id, args.short, args.phase)
