"""Preserve the actually observed pre-freeze draft and target probe bytes."""
from pathlib import Path
from hashlib import sha256
import json,shutil

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3171e3edafa4ca8afc1e0bb8ebac48b'
OUT=ROOT/'artifacts/research-sessions'/RUN
DEST=OUT/'prefreeze-after-target-observation'
assert not DEST.exists(),DEST
DEST.mkdir(parents=True)
paths=[
    OUT/'target-probe.json',OUT/'source-probe.json',OUT/'action-probe.json',OUT/'scope.json',
    ROOT/'reports'/RUN/'plan.md',ROOT/'reports'/RUN/'action-probe-errata.md',
    ROOT/'tools/research'/RUN/'study.py',ROOT/'tools/research'/RUN/'target_probe.py',
    ROOT/'tools/research'/RUN/'action_probe.py',ROOT/'tools/research'/RUN/'probe.py',
]
rows=[]
for source in paths:
    assert source.is_file(),source
    dst=DEST/source.name
    if dst.exists():dst=DEST/(source.parent.name+'-'+source.name)
    shutil.copy2(source,dst)
    digest=sha256(dst.read_bytes()).hexdigest()
    assert digest==sha256(source.read_bytes()).hexdigest()
    rows.append({'original':str(source),'preserved':str(dst),'sha256':digest})
manifest={'run_id':RUN,'status':'pre-freeze target inspection already occurred, no accounts or returns yet',
          'earlier_target_probe_overwritten':'original bytes unavailable; do not reconstruct',
          'files':rows}
(DEST/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'manifest':str(DEST/'manifest.json'),'sha256':sha256((DEST/'manifest.json').read_bytes()).hexdigest(),
                  'target_probe_sha256':next(x['sha256'] for x in rows if x['original'].endswith('target-probe.json'))},ensure_ascii=False))
