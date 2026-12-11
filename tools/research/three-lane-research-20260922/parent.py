"""One-off parent audit/retirement; reuse the verified existing lane checks."""
import argparse
import importlib.util
from pathlib import Path
from datetime import datetime
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RUN = 'three-lane-research-20260922'
REPORT = ROOT/'reports'/RUN


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start():
    output = REPORT/'receipts/start.json'
    assert not output.exists()
    timer = ResearchTiming(ROOT/'artifacts'/RUN/'timing.jsonl', run_id=RUN, lane='cross_lane')
    timer.start_task()
    span = timer.start_stage('serial_research_coordination')
    write_json(output, {'run_id': RUN, 'span_id': span,
                        'authorization': 'User requests three fresh subagents, one new round each; prior serial-only constraint retained.',
                        'clock_note': 'Parent reading/setup before this timer is unmeasured; lane clocks are independent central task clocks.',
                        'source_commit': 'ae879e7', 'sequence': ['trend_following', 'bank_fire_cashflow', 'adaptive_etf_rotation']})


def audit(lane, run_id):
    module = load('current_account_audit', Path(__file__).with_name('audit.py'))
    module.audit(lane, run_id)


def retire(lane, run_id, phase):
    """Only verify/archive here; native PowerShell performs the checked move."""
    name = {'trend_following': 'quant-research-trend57',
            'bank_fire_cashflow': 'quant-research-fire44',
            'adaptive_etf_rotation': 'quant-research-aer220'}[lane]
    source = Path('D:/git')/name
    preserved = Path('D:/quant-research-cleanup/20260922')/RUN/name
    output = REPORT/'receipts'/(lane+'-retirement.json')
    checked = read_json(REPORT/'receipts'/(lane+'-acceptance.json'))
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    body, revision = ledger.store.get('research_session', lane+'/'+run_id)
    assert body['status'] == 'completed' and checked['session_revision'] == revision
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                        for t in state['trials'].values())
    preflight = ledger.preflight()
    assert preflight['status'] == 'passed'
    ledger.store.resolve(body['closeout_ref']['sha256'])
    ledger.store.resolve_many(r['sha256'] for r in checked['checked_refs'])
    if phase == 'before':
        assert source.is_dir() and not preserved.exists() and not output.exists()
        refs = [reference(p) for folder in (source/'reports'/run_id, source/'tools/research'/run_id)
                for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        counts = ledger.store.archive_evidence(refs, ROOT)
        # Project the exact completed central record, preserving its clock/head.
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
    print(lane, phase, receipt['status'], flush=True)


def finish():
    assert not (REPORT/'completion.json').exists()
    store = CentralStore()
    accepted = []
    for lane in ('trend_following', 'bank_fire_cashflow', 'adaptive_etf_rotation'):
        a = read_json(REPORT/'receipts'/(lane+'-acceptance.json'))
        number = read_json(REPORT/'receipts'/(lane+'-round-numbering.json'))
        retirement = read_json(REPORT/'receipts'/(lane+'-retirement.json'))
        body, revision = store.get('research_session', lane+'/'+a['run_id'])
        assert body['status'] == 'completed' and revision == a['session_revision']
        assert a['ready'] and a['N'] >= 5 and a['M'] == a['R'] > 0
        assert retirement['status'] == 'preserved_and_pruned' and retirement['post_retirement_NAS_readback']
        assert number['round_number'] == body['round_number']
        mechanism_count = a['N']
        mechanism_ref = None
        if lane == 'adaptive_etf_rotation':
            mechanism_path = REPORT/'receipts/adaptive_etf_rotation-economic-mechanisms.json'
            mechanism = read_json(mechanism_path)
            assert mechanism['status'] == 'passed' and mechanism['run_id'] == body['run_id']
            assert mechanism['session_revision'] == revision
            accepted_ids = set(mechanism['accepted_item_ids'])
            excluded_ids = set(mechanism['excluded_item_ids'])
            assert len(accepted_ids) >= 5 and not accepted_ids.intersection(excluded_ids)
            assert mechanism['actual_candidate_period_holdings_checked']
            mechanism_count = len(accepted_ids)
            mechanism_ref = reference(mechanism_path)
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        state = ledger.status()['state']
        if lane == 'adaptive_etf_rotation':
            actual_ids = {state['trials'][s['trial_id']]['experiment']['item_id']
                          for s in body['comparisons'] if s.get('trial_id')}
            assert accepted_ids | excluded_ids == actual_ids
            store.resolve_many(r['sha256'] for r in mechanism['evidence_refs'])
        assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values())
        preflight = ledger.preflight()
        assert preflight['status'] == 'passed'
        closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
        events = [json.loads(line) for line in store.resolve(closeout['final_clock']['sha256']).read_text(encoding='utf-8').splitlines() if line.strip()]
        ended = max(e['at'] for e in events if e['event'] == 'task_finished' and e['run_id'] == body['run_id'])
        store.resolve_many(r['sha256'] for r in a['checked_refs'])
        accepted.append({'lane': lane, 'run_id': body['run_id'], 'round_number': body['round_number'],
                         'N': a['N'], 'M': a['M'], 'R': a['R'], 'started_at': body['started_at'],
                         'economic_mechanism_candidates': mechanism_count,
                         'economic_mechanism_acceptance_ref': mechanism_ref,
                         'finished_at': ended, 'closeout_ref': body['closeout_ref'], 'preflight': preflight,
                         'acceptance_ref': reference(REPORT/'receipts'/(lane+'-acceptance.json')),
                         'retirement_ref': reference(REPORT/'receipts'/(lane+'-retirement.json'))})
    for previous, following in zip(accepted, accepted[1:]):
        assert datetime.fromisoformat(previous['finished_at']) <= datetime.fromisoformat(following['started_at'])
    scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
    assert file_hash(scheduler) == '61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71'
    verification = {'accepted_research': accepted, 'serial_research': True,
                    'production_scheduler_sha256': file_hash(scheduler)}
    write_json(REPORT/'receipts/final-parent-verification.json', verification)
    art = ROOT/'artifacts'/RUN
    payload = art/'final-payload'
    assert not payload.exists()
    for folder in (REPORT, ROOT/'tools/research'/RUN):
        for source in folder.rglob('*'):
            if not source.is_file() or '__pycache__' in source.parts: continue
            target = payload/source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            assert file_hash(source) == file_hash(target)
    bundle = store.freeze_tree(payload)
    restored = store.restore_tree(bundle['sha256'], Path('D:/bt_shared_data/quant_research')/(RUN+'-parent-readback')/bundle['sha256'][:16])
    timer = ResearchTiming(art/'timing.jsonl', run_id=RUN, lane='cross_lane')
    timer.finish_stage(read_json(REPORT/'receipts/start.json')['span_id']); timer.finish_task()
    clock = reference(art/'timing.jsonl'); store.archive_evidence([clock], ROOT)
    clock_copy = Path(restored['path']).parent/(bundle['sha256'][:16]+'-final-timing.jsonl')
    shutil.copyfile(store.resolve(clock['sha256']), clock_copy)
    assert file_hash(clock_copy) == clock['sha256']
    result = {**verification, 'status': 'completed', 'bundle': bundle, 'readback': restored,
              'final_clock_ref': clock, 'clock_readback': str(clock_copy),
              'documents': [{'path': 'reports/'+RUN+'/README.md', 'sha256': file_hash(REPORT/'README.md'),
                             'purpose': 'Three newly delegated serial research rounds, results and parent verification',
                             'status': 'historical', 'lane': 'cross_lane', 'run_id': RUN}]}
    revision = store.put('operational_review', 'cross_lane/'+RUN, result)
    assert store.get('operational_review', 'cross_lane/'+RUN) == (result, revision)
    write_json(REPORT/'completion.json', {**result, 'mysql_revision': revision, 'mysql_readback': True})
    store.archive_evidence([reference(REPORT/'completion.json')], ROOT)
    print('Completed', sum(r['N'] for r in accepted), 'descriptive comparisons;',
          sum(r['economic_mechanism_candidates'] for r in accepted), 'accepted economic mechanisms;',
          restored['files'], 'parent files restored', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('start', 'audit', 'retire', 'finish'))
    parser.add_argument('--lane'); parser.add_argument('--run-id')
    parser.add_argument('--phase', choices=('before', 'after'))
    args = parser.parse_args()
    if args.action == 'start': start()
    elif args.action == 'audit': audit(args.lane, args.run_id)
    elif args.action == 'finish': finish()
    else: retire(args.lane, args.run_id, args.phase)
