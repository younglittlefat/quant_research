"""Bind the actual relevant test results to the implemented source snapshot."""
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT/'artifacts/research-efficiency-round10'
OUT = ROOT/'reports/research-efficiency-round10/receipts/engineering.json'
assert not OUT.exists()
latest = {}
for name in ('final-regression.xml','aer-fixture-correction.xml'):
    for case in ET.parse(ART/name).iter('testcase'):
        latest[(case.attrib['classname'],case.attrib['name'])] = not any(case.find(k) is not None for k in ('failure','error','skipped'))
assert len(latest) == 122 and all(latest.values())
paths = set(subprocess.check_output(['git','diff','--name-only'],cwd=ROOT,text=True).splitlines())
paths.update(subprocess.check_output(['git','ls-files','--others','--exclude-standard'],cwd=ROOT,text=True).splitlines())
refs = [reference(ROOT/p) for p in sorted(paths) if (ROOT/p).is_file()]
refs.extend(reference(p) for p in sorted(ART.glob('*.xml')))
store = CentralStore()
counts = store.archive_evidence(refs,ROOT)
store.resolve_many(r['sha256'] for r in refs)
write_json(OUT,{'status':'passed','distinct_related_tests':len(latest),'runtime_identity':runtime_identity(),
               'verified_refs':refs,'archive_counts':counts,'NAS_readback':True,
               'test_note':'Final suite 117 passed/5 failed; only old AER fixture signatures fixed, then all 15 AER tests passed. Source code unchanged between these runs. Earlier failures remain archived.'})
store.archive_evidence([reference(OUT)],ROOT)
print('122 distinct tests passed; source, docs and all XML archived/read back',flush=True)
