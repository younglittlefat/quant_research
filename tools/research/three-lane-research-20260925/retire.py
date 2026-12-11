"""Check archives before/after a separately performed, preserving worktree move."""
import argparse
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/'reports/three-lane-research-20260925/receipts'

def main(lane,run_id,source,destination,phase):
    source=Path(source).resolve();destination=Path(destination).resolve()
    assert source.is_relative_to(Path('D:/git/quant-research-worktrees').resolve())
    assert destination.is_relative_to(Path('D:/quant-research-cleanup').resolve())
    store=CentralStore();ledger=MySQLResearchLedger(lane,workspace=ROOT)
    body,revision=store.get('research_session',lane+'/'+run_id)
    accepted=read_json(REPORT/(lane+'-acceptance.json'))
    assert body['status']=='completed' and revision==accepted['session_revision']
    state=ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned','running','retryable') for t in state['trials'].values())
    check=ledger.preflight();assert check['status']=='passed'
    store.resolve(body['closeout_ref']['sha256'])
    store.resolve_many(r['sha256'] for r in accepted['checked_refs'])
    target=REPORT/(lane+'-retirement.json')
    if phase=='before':
        assert source.is_dir() and not destination.exists() and not target.exists()
        refs=[reference(p) for folder in (source/'reports'/run_id,source/'tools/research'/run_id)
            for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        assert refs;counts=store.archive_evidence(refs,ROOT);store.resolve_many(r['sha256'] for r in refs)
        projection=ROOT/'artifacts/research-sessions'/run_id/'session.json'
        write_json(projection,{'record':body,'revision':revision})
        write_json(ROOT/'artifacts/research-sessions'/('active-'+lane+'.json'),{'path':str(projection),'run_id':run_id})
        result={'lane':lane,'run_id':run_id,'source':str(source),'preserved_destination':str(destination),
                'session_revision':revision,'closeout_ref':body['closeout_ref'],'refs':refs,
                'archive':counts,'preflight_before':check,'status':'verified_for_preserving_move'}
    else:
        result=read_json(target);assert not source.exists() and destination.is_dir()
        for ref in result['refs']:
            assert file_hash(destination/Path(ref['path']).relative_to(source))==ref['sha256']
        store.resolve_many(r['sha256'] for r in result['refs'])
        result.update(status='preserved_and_pruned',preflight_after=check,post_move_NAS_readback=True)
    write_json(target,result);store.archive_evidence([reference(target)],ROOT)
    print(lane,phase,result['status'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--lane',required=True);p.add_argument('--run-id',required=True)
    p.add_argument('--source',required=True);p.add_argument('--destination',required=True);p.add_argument('--phase',choices=['before','after'],required=True)
    a=p.parse_args();main(a.lane,a.run_id,a.source,a.destination,a.phase)