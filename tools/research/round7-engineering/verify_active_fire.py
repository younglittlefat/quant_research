"""Read the actual Round7 delivery from main before/after worktree retirement."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.delivery import progress
from quant_research.continuity.execution import prepare
from quant_research.continuity.workflow import reflection_pending


def main(phase):
    root = Path(__file__).resolve().parents[3]
    if phase == 'after':
        assert not Path('D:/git/quant-research-r7-fire').exists()
    out = root / f'reports/research-efficiency-round7/receipts/fire-{phase}-retirement.json'
    assert not out.exists(), 'Preserve earlier verification receipts.'
    handoff = read_json(root / 'reports/round7-fire/receipts/clock-handoff.json')
    assert handoff, 'The sole lane writer must finish and hand back the task first.'
    store = CentralStore()
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
    run = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
    previous, revision = store.get('research_session', 'bank_fire_cashflow/' + run)
    assert previous['status'] == 'active' and not previous.get('closeout_ref')
    clock = Path(previous['timing_path'])
    assert clock.is_relative_to(root)
    original_clock = clock.read_bytes()
    before = ledger.status()
    # Call only after explicit handback; no competing writer may resume this lane.
    if phase == 'before':
        session.prepare_session(ledger, resume=True, run_id=run)
    current, _, actual_revision = session.load_session(ledger)
    assert current['started_at'] == previous['started_at']
    assert current['timing_path'] == previous['timing_path']
    assert Path(current['runtime_location']['workspace']).resolve() == root
    detail = progress(current, before['state'], root, store=store)
    assert (detail['N'], detail['M'], detail['R']) == (5, 5, 5)
    assert detail['research_ready'] and detail['economic_review_rate'] == 1.0
    matrix = detail['reference_matrix']
    assert matrix['planned'] == 1872 and matrix['completed'] == matrix['reviewed'] == 1812
    assert len(matrix['missing_cells']) == 60 and not matrix['errors']
    assert not detail['ready'] and not detail['reference_matrix_ready']
    state = before['state']
    assert not state['lease'] and not any(
        t['status'] in ('planned', 'running', 'retryable') or reflection_pending(t)
        for t in state['trials'].values())
    mandate = ledger.mandate(state)
    prepared = prepare(mandate['benchmarks'][mandate['target']], {
        'lane': 'bank_fire_cashflow', 'mandate': mandate, 'execution': mandate['execution'],
        'constraints': mandate['constraints'], 'window': mandate['constraints']['window']}, root)
    assert clock.read_bytes() == original_clock
    assert ledger.status()['sha256'] == before['sha256']
    refs = {r['sha256'] for r in detail['evidence_refs']}
    # progress(store=store) already resolves the full reference matrix from CAS;
    # the older research accounts also resolve their retired paths by SHA.
    output = {'phase': phase, 'run_id': run, 'status': current['status'],
        'session_revision_before': revision, 'session_revision_after': actual_revision,
        'started_at': current['started_at'], 'timing_path': str(clock),
        'clock_sha256': file_hash(clock), 'clock_unchanged': True,
        'progress': {k: v for k, v in detail.items() if k != 'evidence_refs'},
        'evidence_objects_verified': len(refs), 'new_accounts': 0,
        'base_prepare': {'targets': len(prepared['targets']), 'sessions': len(prepared['sessions']),
            'initial_cash': prepared['adapter'].initial_cash, 'sources': prepared['adapter'].sources},
        'economic_state_unchanged': True, 'closeout_attempted': False,
        'remaining': 'Treasury benchmark choice pending; 60 original capacity failures retained.',
        'observed_at_utc': datetime.now(timezone.utc).isoformat()}
    write_json(out, output)
    obj = store.stage_object(out); store.register_objects([obj])
    assert file_hash(store.resolve(obj['sha256'])) == obj['sha256']
    print({'phase': phase, 'reference_completed': matrix['completed'],
           'reference_missing': len(matrix['missing_cells']), 'receipt_sha256': obj['sha256']})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['before', 'after'])
    main(parser.parse_args().phase)
