"""Refresh shared runtime after main merge, preserving every economic contract."""
from copy import deepcopy
from pathlib import Path
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'reports/research-efficiency-round10/receipts/lane-preparation.json'


def main():
    assert not OUT.exists(), 'Preserve original preparation receipt'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip() == 'main'
    store = CentralStore()
    authorization = reference(ROOT/'docs/research-efficiency-round10-requirements.md')
    store.archive_evidence([authorization],ROOT)
    rows = []
    for lane in REGISTRY:
        ledger = MySQLResearchLedger(lane,workspace=ROOT)
        before = ledger.status()['state']; old = before['versions'][before['active_version']]
        assert not before['lease'] and not any(t['status'] in ('planned','retryable','running') for t in before['trials'].values())
        if old['runtime'] != runtime_identity():
            ledger.revise({'mandate':deepcopy(old['mandate']),
                'reason':'Round10 shared implementation checks and completed-task recall; economic mandate unchanged.',
                'authorization_ref':authorization})
        after = ledger.status()['state']
        assert ledger.mandate(after) == old['mandate']
        for key in ('last_round','used','exposures','confirmations','legacy_decisions','trials','external_trials','rounds'):
            assert after[key] == before[key], key
        preflight = ledger.preflight()
        rows.append({'lane':lane,'previous_version':before['active_version'],'current_version':after['active_version'],
                     'same_economic_mandate_sha256':old['sha256'],'next_new_task_round':ledger.handoff(compact=True)['next_round'],
                     'preflight':preflight,'lease':after['lease'],'pending':[], 'economic_state_preserved':True})
        print(lane,'next',rows[-1]['next_new_task_round'],'preflight',preflight.get('status'),flush=True)
    scheduler = Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')
    scheduler_hash = file_hash(scheduler)
    assert scheduler_hash == '61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71'
    write_json(OUT,{'lanes':rows,'authorization_ref':authorization,'scheduler_sha256':scheduler_hash,
        'entry_correction':'The initial inventory used financial_sector_tailwind; actual registered FSTA is financial_sector_tactical_allocation, inspected here.',
        'scope':'Only shared runtime revisions; no account replay, new research task or production modification.'})
    store.archive_evidence([reference(OUT)],ROOT)


if __name__ == '__main__':
    main()
