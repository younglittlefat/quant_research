"""Archive the Round8 parent report after all five research tasks are closed."""
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash, ResearchTiming
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, flow_identity

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round8'
REPORT = ROOT/'reports'/RUN
ART = ROOT/'artifacts'/RUN
TASKS = {
    'adaptive_etf_rotation': ('aer', 'research-7ec7c15ba1d446e998a0b04316d757be'),
    'trend_following': ('trend', 'research-b76c3de5d36341a5af23b060435b9749'),
    'bank_fire_cashflow': ('fire', 'research-719e6baea4d447dbbbfcebf603489589'),
    'equity_market_neutral': ('emn', 'research-3eb15588c5a74c969b83dd79908c5d3d'),
    'financial_sector_tactical_allocation': ('fsta', 'research-da4585f7dd864c5c93b0c113bb91b053'),
}


def main():
    dest = REPORT/'completion.json'
    assert not dest.exists()
    store = CentralStore()
    tests = list(ET.parse(ART/'final-tests.xml').iter('testcase'))
    assert tests and all(not any(c.tag in ('failure', 'error', 'skipped') for c in t) for t in tests)
    lanes = []
    for lane, (short, run_id) in TASKS.items():
        body, revision = store.get('research_session', lane+'/'+run_id)
        assert body['status'] == 'completed'
        representative = read_json(store.resolve(body['validation_ref']['sha256']))
        store.resolve_many(ref['sha256'] for step in representative['steps'].values()
                           for ref in step['evidence_refs'])
        original = read_json(store.resolve(body['closeout_ref']['sha256']))
        frozen = read_json(store.resolve(original['result_ref']['sha256']))
        p = frozen['delivery_progress']
        assert p['ready'] and p['N'] == p['M'] == p['R'] == 5
        acceptance = read_json(REPORT/'receipts'/(lane+'-acceptance.json'))
        retired = read_json(REPORT/'receipts'/(short+'-retirement.json'))
        assert acceptance['session_revision'] == revision
        assert retired['status'] == 'preserved_and_pruned' and retired['post_retirement_NAS_readback']
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        state = ledger.status()['state']
        assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                            for t in state['trials'].values())
        preflight = ledger.preflight()
        assert preflight['status'] == 'passed'
        lanes.append({'lane': lane, 'run_id': run_id, 'session_revision': revision,
                      'N': p['N'], 'M': p['M'], 'R': p['R'], 'ready': p['ready'],
                      'reference_matrix': p['reference_matrix'], 'preflight': preflight,
                      'closeout_ref': body['closeout_ref'], 'retirement_ref': reference(REPORT/'receipts'/(short+'-retirement.json'))})
    scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
    expected_scheduler = '61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71'
    assert file_hash(scheduler) == expected_scheduler
    verification = {'lanes': lanes, 'tests_passed': len(tests), 'flow_identity': flow_identity(),
                    'production_scheduler_sha256': expected_scheduler, 'formal_replacements': 0}
    write_json(REPORT/'receipts/final-parent-verification.json', verification)
    payload = ART/'final-payload'
    assert not payload.exists()
    # Research accounts have their own closeout bundles. This bundle retains
    # parent documentation, exact tested implementation and acceptance receipts.
    files = [ROOT/'AGENTS.md', ROOT/'docs/README.md', ROOT/'docs/research-efficiency-usage.md',
             ROOT/'docs/research-efficiency-round8-requirements.md',
             ROOT/'.agents/skills/continuous-lane-research/SKILL.md']
    for folder in (REPORT, ROOT/'tools/research'/RUN, ART/'failures'):
        files += [p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [ROOT/'src/quant_research'/p for p in flow_identity()]
    files += list(ART.glob('*.xml'))
    files += [ROOT/'tests'/name for name in (
        'test_central_storage.py', 'test_reference_delivery.py', 'test_research_session.py',
        'test_round_delivery.py', 'test_round8_storage.py', 'test_campaign_delivery.py', 'test_campaign_resume.py')]
    for path in sorted(set(files)):
        target = payload/path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        assert file_hash(path) == file_hash(target)
    bundle = store.freeze_tree(payload)
    restored = store.restore_tree(bundle['sha256'], Path('D:/bt_shared_data/quant_research/round8-parent-readback')/bundle['sha256'][:16])
    timer = ResearchTiming(ART/'timing.jsonl', run_id=RUN, lane='cross_lane')
    timer.finish_stage('6a9480779faf4452b10d7b2c8fbe7d28', status='completed', candidates=25, reviews=25)
    timer.finish_task()
    clock = reference(ART/'timing.jsonl')
    store.archive_evidence([clock], ROOT)
    clock_copy = Path(restored['path']).parent/(bundle['sha256'][:16]+'-final-timing.jsonl')
    shutil.copyfile(store.resolve(clock['sha256']), clock_copy)
    assert file_hash(clock_copy) == clock['sha256']
    body = {**verification, 'status': 'completed', 'bundle': bundle, 'readback': restored,
            'final_clock_ref': clock, 'clock_readback': str(clock_copy),
            'documents': [{'path': 'docs/research-efficiency-round8-requirements.md',
                           'sha256': file_hash(ROOT/'docs/research-efficiency-round8-requirements.md'),
                           'purpose': 'Round8 approved requirements, implementation and all-five-lane acceptance',
                           'status': 'current', 'lane': 'cross_lane', 'run_id': RUN}]}
    revision = store.put('operational_review', 'cross_lane/'+RUN, body)
    assert store.get('operational_review', 'cross_lane/'+RUN) == (body, revision)
    write_json(dest, {**body, 'mysql_revision': revision, 'mysql_readback': True})
    store.archive_evidence([reference(dest)], ROOT)
    store.resolve(file_hash(dest))
    print('Round8 completed: five lanes, 25/25 candidates and reviews;', len(tests), 'tests passed;',
          restored['files'], 'parent files restored;', revision, flush=True)


if __name__ == '__main__':
    main()
