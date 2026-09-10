"""An actual fresh runner call must reject a relabeled published negative."""
from dataclasses import replace
from pathlib import Path
from quant_research.adapters.storage import write_json
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.lanes.fsta_definitions import LANE
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[1]
adapter=REGISTRY[LANE](LANE,Context(ROOT/'artifacts/snapshots-fsta-v4',initial_cash=100000000))
adapter.specs=[replace(adapter.specs[0],item_id='FSTA03-renamed-probe',formula_key='renamed-probe')]
adapter.keys=adapter.keys[:1]
probe=ROOT/'artifacts/verification/fsta-admission-probe'
try:
    run_campaign(adapter,probe)
except EvidenceError as error:
    assert 'research_memory' in str(error)
    assert not list(probe.rglob('manifest.json')) and not list(probe.rglob('result.json'))
    write_json(ROOT/'reports/fsta-round02/admission_verification.json',{'status':'passed','actual_runner_call':True,
        'same_formula_new_item_and_key':'blocked','produced_accounts':0,'error':str(error)})
    print('Published negative blocked a renamed new campaign before accounts')
else:raise AssertionError('Published negative was replayed without new evidence')
