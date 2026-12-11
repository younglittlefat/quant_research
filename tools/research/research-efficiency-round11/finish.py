"""Seal the three serial research receipts and the Round11 engineering report."""
from datetime import datetime
from pathlib import Path
import json
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round11'
REPORT = ROOT/'reports'/RUN
ART = ROOT/'artifacts'/RUN
assert not (REPORT/'completion.json').exists()
store = CentralStore()
accepted = []
for lane in ('trend_following','bank_fire_cashflow','adaptive_etf_rotation'):
    a = read_json(REPORT/'receipts'/(lane+'-acceptance.json'))
    evolution = read_json(REPORT/'receipts'/(lane+'-round11-check.json'))
    retirement = read_json(REPORT/'receipts'/(lane+'-retirement.json'))
    body, revision = store.get('research_session',lane+'/'+a['run_id'])
    assert body['status']=='completed' and revision==a['session_revision']==evolution['session_revision']
    assert a['ready'] and a['N']>=5 and a['M']==a['R']>0
    assert retirement['status']=='preserved_and_pruned' and retirement['post_move_NAS_readback']
    ledger = MySQLResearchLedger(lane,workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values())
    preflight = ledger.preflight(); assert preflight['status']=='passed'
    closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
    events = [json.loads(line) for line in store.resolve(closeout['final_clock']['sha256']).read_text(encoding='utf-8').splitlines() if line.strip()]
    finished = max(e['at'] for e in events if e['event']=='task_finished' and e['run_id']==body['run_id'])
    store.resolve_many(r['sha256'] for r in a['checked_refs'])
    accepted.append({'lane':lane,'run_id':body['run_id'],'round_number':body['round_number'],
        'N':a['N'],'M':a['M'],'R':a['R'],'started_at':body['started_at'],'finished_at':finished,
        'previous_completed_run_id':evolution['previous_completed_run_id'],'closeout_ref':body['closeout_ref'],
        'preflight':preflight,'acceptance_ref':reference(REPORT/'receipts'/(lane+'-acceptance.json')),
        'evolution_ref':reference(REPORT/'receipts'/(lane+'-round11-check.json')),
        'retirement_ref':reference(REPORT/'receipts'/(lane+'-retirement.json'))})
for first, second in zip(accepted,accepted[1:]):
    assert datetime.fromisoformat(first['finished_at']) <= datetime.fromisoformat(second['started_at'])
scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
assert file_hash(scheduler)==read_json(REPORT/'receipts/pre-research.json')['production_scheduler_sha256']
verification = {'accepted_research':accepted,'serial_research':True,'runtime_identity':runtime_identity(),
    'production_scheduler_sha256':file_hash(scheduler),
    'main_before_final_receipt':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()}
write_json(REPORT/'receipts/final-parent-verification.json',verification)
payload = ART/'final-payload'
assert not payload.exists()
files = [ROOT/'docs/research-efficiency-round11-requirements.md',ROOT/'docs/README.md',ROOT/'AGENTS.md']
files += [p for folder in (REPORT,ROOT/'tools/research'/RUN) for p in folder.rglob('*')
          if p.is_file() and '__pycache__' not in p.parts]
for source in files:
    target = payload/source.relative_to(ROOT)
    target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,target)
    assert file_hash(source)==file_hash(target)
bundle = store.freeze_tree(payload)
restored = store.restore_tree(bundle['sha256'],Path('D:/bt_shared_data/quant_research')/(RUN+'-parent-readback')/bundle['sha256'][:16])
clock_path = Path('D:/git/quant-research-worktrees/round11-dev')/'artifacts'/RUN/'timing.jsonl'
timer = ResearchTiming(clock_path,run_id=RUN,lane='cross_lane')
timer.finish_stage(read_json(REPORT/'receipts/parent-coordination-clock.json')['span_id']); timer.finish_task()
clock_ref = reference(clock_path); store.archive_evidence([clock_ref],ROOT)
clock_copy = Path(restored['path']).parent/(bundle['sha256'][:16]+'-final-timing.jsonl')
shutil.copyfile(store.resolve(clock_ref['sha256']),clock_copy)
assert file_hash(clock_copy)==clock_ref['sha256']
result = {**verification,'status':'completed','bundle':bundle,'readback':restored,
    'final_clock_ref':clock_ref,'clock_readback':str(clock_copy),
    'clock_note':'Initial setup/reading before the recorded parent clock is unmeasured; early parent work has no stage-level durations; final git and workspace housekeeping are outside the completed research clock.',
    'documents':[{'path':'docs/research-efficiency-round11-requirements.md',
        'sha256':file_hash(ROOT/'docs/research-efficiency-round11-requirements.md'),
        'purpose':'Authorized Round11 engineering, serial research and evidence-based comparison with the previous rounds',
        'status':'historical','lane':'cross_lane','run_id':RUN}]}
revision = store.put('operational_review','cross_lane/'+RUN,result)
assert store.get('operational_review','cross_lane/'+RUN)==(result,revision)
write_json(REPORT/'completion.json',{**result,'mysql_revision':revision,'mysql_readback':True})
store.archive_evidence([reference(REPORT/'completion.json')],ROOT)
print('Completed',sum(r['N'] for r in accepted),'comparisons;',sum(r['R'] for r in accepted),'reviews;',restored['files'],'parent files restored',flush=True)
