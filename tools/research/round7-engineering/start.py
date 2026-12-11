"""Preserve the approved proposal and start the Round7 engineering clock."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, read_json, write_json, file_hash

root = Path(__file__).resolve().parents[3]
art = root / 'artifacts/research-efficiency-round7'
receipt = root / 'reports/research-efficiency-round7/receipts/start.json'
assert not receipt.exists(), 'Do not restart a recorded Round7 execution.'
clock = ResearchTiming(art/'engineering/clock.jsonl', run_id='research-efficiency-round7-engineering-20260920', lane='cross_lane')
clock.start_task()
span = clock.start_stage('implementation_and_acceptance')
write_json(art/'engineering/active-stage.json', {'clock':str(clock.path.resolve()), 'span_id':span})
files = ['AGENTS.md', 'docs/README.md', 'docs/research-efficiency-round7-requirements.md',
         'docs/research-efficiency-usage.md', '.agents/skills/continuous-lane-research/SKILL.md']
payload = art/'approved-inputs'
for name in files:
    target = payload/name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root/name, target)
store = CentralStore()
bundle = store.freeze_tree(payload)
restored = art/'approved-inputs-readback'
readback = store.restore_tree(bundle['sha256'], restored)
assert all(file_hash(root/name) == file_hash(restored/name) for name in files)
body = {'run_id':'research-efficiency-round7-engineering-20260920', 'lane':'cross_lane',
        'status':'authorized_in_progress', 'baseline_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
        'approved_inputs':bundle, 'readback':readback, 'production_changes':0, 'round8_requested':False,
        'scope':'Round7 four actual gaps; FIRE remains one continuing task. Treasury choice pending; other work proceeds.',
        'clock_started_after_initial_reading':True}
revision = store.put('operational_review','cross_lane/round7-start-20260920',body)
assert store.get('operational_review','cross_lane/round7-start-20260920',revision)==(body,revision)
write_json(receipt,{**body,'revision':revision})
obj = store.stage_object(receipt); store.register_objects([obj])
print({'receipt':str(receipt),'bundle':bundle['sha256'],'revision':revision})
