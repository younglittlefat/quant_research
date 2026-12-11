"""Run one isolated targeted pytest selection and retain the exact output."""
from datetime import datetime,timezone
from pathlib import Path
import json
import subprocess
import sys
ROOT=Path.cwd().resolve();RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import write_json
base=ART/'qa'/'pytest-aer236-20260930-2219'
assert not base.exists(), 'never reuse a pytest basetemp'
tests=['tests/test_aer_development_gate.py','tests/test_round_delivery_aer.py',
       'tests/test_aer_actual.py','tests/test_aer_required_sleeve.py']
cmd=[sys.executable,'-B','-m','pytest','-q','--basetemp='+str(base),*tests]
start=datetime.now(timezone.utc)
run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
end=datetime.now(timezone.utc)
out=ART/'qa'/'pytest-targeted.txt'
out.write_text(run.stdout+run.stderr,encoding='utf-8',newline='\n')
receipt={'started_at_utc':start.isoformat(),'ended_at_utc':end.isoformat(),
         'launcher':'D:/miniconda3/Scripts/conda.exe run -n mxd_yolo3 '+str(Path(__file__).relative_to(ROOT)),
         'argv':cmd,'basetemp':str(base),'output_path':str(out),
         'exit_code':run.returncode,'output_tail':(run.stdout+run.stderr)[-5000:]}
write_json(ART/'qa'/'pytest-targeted.json',receipt)
print(json.dumps({'exit_code':run.returncode,'tail':receipt['output_tail']},ensure_ascii=False))
sys.exit(run.returncode)