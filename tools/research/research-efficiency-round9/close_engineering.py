"""Close the parent Round9 task after serial lane audits and retirement."""
from pathlib import Path
from datetime import datetime
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash, ResearchTiming
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, flow_identity
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round9'
REPORT = ROOT/'reports'/RUN
ART = ROOT/'artifacts'/RUN


def main():
    assert not (REPORT/'completion.json').exists(), 'Do not replace a completed receipt'
    store = CentralStore()
    tests = read_json(REPORT/'receipts/final-engineering-tests.json')
    assert tests['failed'] == tests['skipped'] == 0 and tests['passed'] >= 101
    assert tests['flow_identity'] == flow_identity(), 'Final implementation differs from tested code'
    accepted = []
    for lane, short in (('trend_following', 'trend'), ('bank_fire_cashflow', 'fire')):
        audit = read_json(REPORT/'receipts'/(lane+'-acceptance.json'))
        number = read_json(REPORT/'receipts'/(lane+'-round-numbering.json'))
        retirement = read_json(REPORT/'receipts'/(short+'-retirement.json'))
        body, revision = store.get('research_session', lane+'/'+audit['run_id'])
        assert body['status'] == 'completed' and revision == audit['session_revision']
        assert audit['ready'] and audit['N'] >= 5 and audit['M'] == audit['R']
        assert retirement['status'] == 'preserved_and_pruned'
        assert retirement['post_retirement_NAS_readback']
        assert number['round_number'] == body['round_number']
        closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
        events = [json.loads(line) for line in store.resolve(closeout['final_clock']['sha256']).read_text(encoding='utf-8').splitlines() if line.strip()]
        finished_at = max(e['at'] for e in events if e['event'] == 'task_finished' and e['run_id'] == body['run_id'])
        store.resolve_many(r['sha256'] for r in audit['checked_refs'])
        accepted.append({'lane': lane, 'run_id': body['run_id'], 'round_number': body['round_number'],
                         'N': audit['N'], 'M': audit['M'], 'R': audit['R'],
                         'started_at': body['started_at'], 'finished_at': finished_at,
                         'closeout_ref': body['closeout_ref'], 'acceptance_ref': reference(REPORT/'receipts'/(lane+'-acceptance.json')),
                         'retirement_ref': reference(REPORT/'receipts'/(short+'-retirement.json'))})
    assert datetime.fromisoformat(accepted[0]['finished_at']) <= datetime.fromisoformat(accepted[1]['started_at']), 'Research tasks were not serial'
    lanes = []
    for lane in REGISTRY:
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        state = ledger.status()['state']
        assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values())
        preflight = ledger.preflight()
        assert preflight['status'] == 'passed', lane+' final preflight did not pass'
        lanes.append({'lane': lane, 'last_round': state['last_round'], 'next_round': ledger.handoff(compact=True)['next_round'],
                      'preflight': preflight, 'scope': 'Live contract/numbering check; full new research only for the two accepted lanes.'})
    scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
    assert file_hash(scheduler) == '61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71'
    verification = {'accepted_research': accepted, 'all_lane_checks': lanes, 'tests_passed': tests['passed'],
                    'flow_identity': flow_identity(), 'production_scheduler_sha256': file_hash(scheduler)}
    write_json(REPORT/'receipts/final-parent-verification.json', verification)
    payload = ART/'final-payload'
    assert not payload.exists()
    files = [ROOT/'AGENTS.md', ROOT/'docs/README.md', ROOT/'docs/research-efficiency-usage.md',
             ROOT/'docs/research-efficiency-round9-requirements.md', ROOT/'.agents/skills/continuous-lane-research/SKILL.md']
    files += [ROOT/'src/quant_research'/name for name in flow_identity()]
    files += [ROOT/'tests/test_round9_numbering.py']
    files += [p for folder in (REPORT, ROOT/'tools/research'/RUN) for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += list(ART.glob('*.xml'))+list(ART.glob('*.log'))
    for source in sorted(set(files)):
        target = payload/source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        assert file_hash(source) == file_hash(target)
    bundle = store.freeze_tree(payload)
    restored = store.restore_tree(bundle['sha256'], Path('D:/bt_shared_data/quant_research/round9-parent-readback')/bundle['sha256'][:16])
    start = read_json(REPORT/'receipts/start.json')
    timer = ResearchTiming(ART/'timing.jsonl', run_id=RUN, lane='cross_lane')
    timer.finish_stage(start['span_id'], status='completed'); timer.finish_task()
    clock = reference(ART/'timing.jsonl'); store.archive_evidence([clock], ROOT)
    clock_copy = Path(restored['path']).parent/(bundle['sha256'][:16]+'-final-timing.jsonl')
    shutil.copyfile(store.resolve(clock['sha256']), clock_copy)
    assert file_hash(clock_copy) == clock['sha256']
    result = {**verification, 'status': 'completed', 'bundle': bundle, 'readback': restored,
              'final_clock_ref': clock, 'clock_readback': str(clock_copy),
              'documents': [{'path': 'docs/research-efficiency-round9-requirements.md',
                             'sha256': file_hash(ROOT/'docs/research-efficiency-round9-requirements.md'),
                             'purpose': 'Round9 requirements, implementation and serial live acceptance',
                             'status': 'current', 'lane': 'cross_lane', 'run_id': RUN}]}
    revision = store.put('operational_review', 'cross_lane/'+RUN, result)
    assert store.get('operational_review', 'cross_lane/'+RUN) == (result, revision)
    write_json(REPORT/'completion.json', {**result, 'mysql_revision': revision, 'mysql_readback': True})
    store.archive_evidence([reference(REPORT/'completion.json')], ROOT)
    print('Round9 completed:', sum(r['N'] for r in accepted), 'candidates;', restored['files'], 'parent files restored;', revision)


if __name__ == '__main__':
    main()
