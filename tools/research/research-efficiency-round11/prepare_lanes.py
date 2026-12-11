"""Round11 runtime handoff and explicitly versioned AER event contract; no account replay."""
from copy import deepcopy
from pathlib import Path
import argparse
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT=Path(__file__).resolve().parents[3]

def main(output):
    dest=ROOT/'reports/research-efficiency-round11/receipts'/output
    assert not dest.exists()
    store=CentralStore(); auth=reference(ROOT/'docs/research-efficiency-round11-requirements.md')
    store.archive_evidence([auth],ROOT); rows=[]
    for lane in REGISTRY:
        ledger=MySQLResearchLedger(lane,workspace=ROOT)
        before=ledger.status()['state']; old=before['versions'][before['active_version']]
        assert not before['lease'] and not any(t['status'] in ('planned','running','retryable') for t in before['trials'].values())
        mandate=deepcopy(old['mandate'])
        if lane=='adaptive_etf_rotation': mandate['criteria']['activity_definition']='event_blocks_v2'
        if old['runtime']!=runtime_identity() or mandate!=old['mandate']:
            ledger.revise({'mandate':mandate,'reason':'Authorized Round11 native account summaries and versioned participation; AER new tasks use event_blocks_v2 with unchanged thresholds, >=20-session separation and original power calculation. Old trials remain frozen.',
                'authorization_ref':auth})
        after=ledger.status()['state']
        for key in ('last_round','used','exposures','confirmations','legacy_decisions','trials','external_trials','rounds'):
            assert before[key]==after[key],key
        assert ledger.mandate(after)==mandate
        expected=deepcopy(old['mandate'])
        if lane=='adaptive_etf_rotation': expected['criteria']['activity_definition']='event_blocks_v2'
        assert mandate==expected
        check=ledger.preflight();assert check['status']=='passed'
        rows.append({'lane':lane,'before_version':before['active_version'],'after_version':after['active_version'],
            'preflight':check,'next_round':ledger.handoff(compact=True)['next_round'],
            'initial_cash':mandate['execution']['initial_cash'],'history_preserved':True,
            'activity_definition':mandate['criteria'].get('activity_definition','checkpoints_v1')})
        print(lane,'preflight passed; next round',rows[-1]['next_round'],flush=True)
    write_json(dest,{'authorization_ref':auth,'lanes':rows,'runtime':runtime_identity(),
        'production_scheduler_sha256':file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml'))})
    store.archive_evidence([reference(dest)],ROOT)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);main(p.parse_args().output)