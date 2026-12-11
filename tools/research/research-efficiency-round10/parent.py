"""One-off Round10 parent checks; reuse existing account acceptance, never replay."""
import argparse
import importlib.util
from pathlib import Path

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round10'
REPORT = ROOT/'reports'/RUN/'receipts'
LANES = {
    'trend_following': ('quant-research-r10-trend58','research-10e362904ef7407bb915ae3ddf508944'),
    'bank_fire_cashflow': ('quant-research-r10-fire45','research-8041167d364c420ba638b72fd19bf45e'),
    'adaptive_etf_rotation': ('quant-research-r10-aer221','research-64b679907d8e4af49b0eaa4af5e28a16'),
}


def audit(lane, run_id):
    source = ROOT/'tools/research/three-lane-research-20260922/audit.py'
    spec = importlib.util.spec_from_file_location('round10_existing_parent_audit',source)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    module.ROOT, module.REPORT = ROOT, REPORT
    module.audit(lane,run_id)
    ledger = MySQLResearchLedger(lane,workspace=ROOT)
    body, revision = ledger.store.get('research_session',lane+'/'+run_id)
    assert body['completion_contract']['implementation_checks']
    history = read_json(ledger.store.resolve(body['history_ref']['sha256']))
    previous = history['previous_completed_task']
    assert previous['run_id'] == LANES[lane][1] and previous['deliveries']
    rows = []
    for comparison in body['comparisons']:
        candidate_roles = comparison.get('candidate_accounts',
            [r for r in comparison['accounts'] if r.startswith(comparison['candidate_role']+':')])
        for role in candidate_roles:
            row = comparison['accounts'][role]
            identity = row['identity']
            assert identity.get('implementation_check')
            account_store = RunStore(comparison['account_root'])
            account = account_store.load_account(row['account_id'],identity)
            if account is None:
                rows.append({'comparison_id':comparison['comparison_id'],'role':role,'status':'not_executed'})
                continue
            tables, manifest = account
            actual = inspect_participation(tables,identity['implementation_check'],identity['delay'])
            assert actual == manifest['audit']['implementation']
            rows.append({'comparison_id':comparison['comparison_id'],'role':role,'account_id':row['account_id'],
                         'actual_implementation':actual})
    destination = REPORT/(lane+'-evolution-check.json')
    assert not destination.exists()
    write_json(destination,{'lane':lane,'run_id':run_id,'session_revision':revision,
        'previous_completed_run_id':previous['run_id'],'previous_delivery_count':len(previous['deliveries']),
        'history_ref':body['history_ref'],'implementation_receipts_rebuilt':rows,
        'scope':'Raw native account evidence and inherited original references; economic interpretation is reviewed separately.'})
    ledger.store.archive_evidence([reference(destination)],ROOT)
    print(lane,'predecessor and implementation account checks passed',len(rows),flush=True)


def retire(lane,run_id,phase):
    name = LANES[lane][0]
    source = Path('D:/git')/name
    preserved = Path('D:/quant-research-cleanup/20260923')/RUN/name
    output = REPORT/(lane+'-retirement.json')
    accepted = read_json(REPORT/(lane+'-acceptance.json'))
    ledger = MySQLResearchLedger(lane,workspace=ROOT)
    body, revision = ledger.store.get('research_session',lane+'/'+run_id)
    assert body['status']=='completed' and revision==accepted['session_revision']
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values())
    preflight = ledger.preflight(); assert preflight['status']=='passed'
    ledger.store.resolve(body['closeout_ref']['sha256'])
    ledger.store.resolve_many(r['sha256'] for r in accepted['checked_refs'])
    if phase=='before':
        assert source.is_dir() and not preserved.exists() and not output.exists()
        refs = [reference(p) for folder in (source/'reports'/run_id,source/'tools/research'/run_id)
                for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        assert refs
        counts = ledger.store.archive_evidence(refs,ROOT)
        projection = ROOT/'artifacts/research-sessions'/run_id/'session.json'
        write_json(projection,{'record':body,'revision':revision})
        write_json(ROOT/'artifacts/research-sessions'/('active-'+lane+'.json'),
                   {'path':str(projection.resolve()),'run_id':run_id})
        receipt = {'lane':lane,'run_id':run_id,'original_workspace':str(source),'preserved_workspace':str(preserved),
                   'closeout_ref':body['closeout_ref'],'session_revision':revision,'preflight_before':preflight,
                   'valid_report_and_script_refs':refs,'archive_counts':counts,'status':'verified_before_move'}
    else:
        receipt = read_json(output)
        assert not source.exists() and preserved.is_dir()
        for ref in receipt['valid_report_and_script_refs']:
            assert file_hash(preserved/Path(ref['path']).relative_to(source))==ref['sha256']
        ledger.store.resolve_many(r['sha256'] for r in receipt['valid_report_and_script_refs'])
        receipt.update(status='preserved_and_pruned',preflight_after=preflight,post_retirement_NAS_readback=True)
    write_json(output,receipt)
    ledger.store.archive_evidence([reference(output)],ROOT)
    print(lane,phase,receipt['status'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('audit','retire'))
    parser.add_argument('--lane',required=True,choices=LANES)
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--phase',choices=('before','after'))
    args=parser.parse_args()
    if args.action=='audit': audit(args.lane,args.run_id)
    else: retire(args.lane,args.run_id,args.phase)
