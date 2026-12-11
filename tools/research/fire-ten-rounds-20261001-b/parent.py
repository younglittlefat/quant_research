"""Parent receipts for ten serial FIRE rounds; uses existing native-account verification."""
import argparse
import importlib.util
import subprocess
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.delivery import inspect_accounts, verify_review
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
NAME = 'fire-ten-rounds-20261001-b'
REPORT = ROOT / 'reports' / NAME
LANE = 'bank_fire_cashflow'


def setup():
    target = REPORT / 'receipts/setup.json'
    assert not target.exists()
    timer = ResearchTiming(ROOT / 'artifacts' / NAME / 'timing.jsonl', run_id=NAME, lane=LANE)
    timer.start_task()
    span = timer.start_stage('serial_coordination_and_acceptance')
    store = CentralStore()
    body, revision = store.latest_completed_session(LANE)
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    state = ledger.status()['state']
    store.resolve(body['closeout_ref']['sha256'])
    result = {'requested_rounds': 10, 'minimum_candidates_per_round': 5,
              'agent_model': 'gpt-6-sol', 'reasoning_effort': 'xhigh',
              'previous_completed_run_id': body['run_id'], 'previous_revision': revision,
              'baseline_handoff': ledger.handoff(compact=True),
              'initial_cash': ledger.mandate(state)['execution']['initial_cash'],
              'main_start': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip(),
              'production_scheduler_sha256': file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')),
              'span_id': span,
              'clock_note': 'Parent setup/read time before this clock is unknown; child task clocks remain separate.'}
    write_json(target, result)
    store.archive_evidence([reference(target)], ROOT)
    print('setup archived', body['run_id'], flush=True)


def accept(sequence, run_id, previous):
    report = REPORT / 'receipts' / ('round-%02d' % sequence)
    script = ROOT / 'tools/research/three-lane-research-20260922/audit.py'
    spec = importlib.util.spec_from_file_location('fire_ten_parent_existing_audit', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT, module.REPORT = ROOT, report
    if not (report / (LANE + '-acceptance.json')).exists():
        module.audit(LANE, run_id)
    store = CentralStore()
    body, revision = store.get('research_session', LANE + '/' + run_id)
    assert body['status'] == 'completed'
    history = read_json(store.resolve(body['history_ref']['sha256']))
    assert history['previous_completed_task']['run_id'] == previous
    rows, refs = [], []
    for comp in body['comparisons']:
        observed = inspect_accounts(comp)
        if not observed['backtested']:
            continue
        reviews = [d['economic_review_ref'] for d in body['deliveries'] if d.get('economic_review_ref') and
                   ((comp.get('trial_id') and d.get('trial_id') == comp['trial_id']) or
                    d.get('comparison_id') == comp.get('comparison_id'))]
        assert reviews
        review = read_json(store.resolve(reviews[-1]['sha256']))
        assert review['summary_version'] == 2
        refs.extend(verify_review(reviews[-1], comp, observed, ROOT))
        rows.append({'comparison_id': comp['comparison_id'], 'review_ref': reviews[-1],
                     'complete': observed['complete'], 'missing_roles': observed['missing_roles'],
                     'errors': observed['errors'], 'native_summary_roles': len(observed['account_summary']['roles'])})
    store.resolve_many(r['sha256'] for r in refs)
    target = report / 'current-check.json'
    assert not target.exists()
    write_json(target, {'sequence': sequence, 'run_id': run_id, 'round_number': body['round_number'],
                        'session_revision': revision, 'previous_completed_run_id': previous,
                        'checks': rows, 'review_refs_read_back': True})
    store.archive_evidence([reference(target)], ROOT)
    print('accepted', sequence, run_id, len(rows), 'comparisons', flush=True)


def retire(sequence, run_id, source, destination, phase):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    assert source.parent == Path('D:/git').resolve()
    assert source.name == 'quant-research-fire-ten-20261001-b-%02d' % sequence
    cleanup_root = Path('D:/quant-research-cleanup/20261001/fire-ten-rounds-b').resolve()
    assert cleanup_root in destination.parents and destination.name == source.name
    report = REPORT / 'receipts' / ('round-%02d' % sequence)
    accepted = read_json(report / (LANE + '-acceptance.json'))
    store = CentralStore()
    body, revision = store.get('research_session', LANE + '/' + run_id)
    assert body['status'] == 'completed' and revision == accepted['session_revision']
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    check = ledger.preflight()
    assert check['status'] == 'passed'
    store.resolve(body['closeout_ref']['sha256'])
    store.resolve_many(r['sha256'] for r in accepted['checked_refs'])
    target = report / 'retirement.json'
    if phase == 'before':
        assert source.is_dir() and not destination.exists() and not target.exists()
        refs = [reference(p) for folder in (source / 'reports' / run_id, source / 'tools/research' / run_id)
                for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        assert refs
        counts = store.archive_evidence(refs, ROOT)
        store.resolve_many(r['sha256'] for r in refs)
        projection = ROOT / 'artifacts/research-sessions' / run_id / 'session.json'
        write_json(projection, {'record': body, 'revision': revision})
        write_json(ROOT / 'artifacts/research-sessions' / ('active-' + LANE + '.json'),
                   {'path': str(projection), 'run_id': run_id})
        result = {'sequence': sequence, 'run_id': run_id, 'source': str(source),
                  'preserved_destination': str(destination), 'session_revision': revision,
                  'closeout_ref': body['closeout_ref'], 'refs': refs, 'archive': counts,
                  'preflight_before': check, 'status': 'verified_for_preserving_move'}
    else:
        result = read_json(target)
        assert not source.exists() and destination.is_dir()
        for ref in result['refs']:
            assert file_hash(destination / Path(ref['path']).relative_to(source)) == ref['sha256']
        store.resolve_many(r['sha256'] for r in result['refs'])
        result.update(status='preserved_and_pruned', preflight_after=check, post_move_NAS_readback=True)
    write_json(target, result)
    store.archive_evidence([reference(target)], ROOT)
    print(sequence, phase, result['status'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['setup', 'accept', 'retire'])
    parser.add_argument('--sequence', type=int)
    parser.add_argument('--run-id')
    parser.add_argument('--previous')
    parser.add_argument('--source')
    parser.add_argument('--destination')
    parser.add_argument('--phase', choices=['before', 'after'])
    args = parser.parse_args()
    if args.action == 'setup':
        setup()
    elif args.action == 'accept':
        accept(args.sequence, args.run_id, args.previous)
    else:
        retire(args.sequence, args.run_id, args.source, args.destination, args.phase)
