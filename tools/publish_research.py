"""Publish a completed lane and refresh the package's admission memory together."""
import argparse
import json
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.core.knowledge import annotate

ROOT=Path(__file__).resolve().parents[1]


def lane_registrations(root,registration):
    result=dict(registration.get('lane_releases',{}))
    legacy=root/'reports'/registration['release']/'research_summary.json'
    for lane in read_json(legacy)['lanes']:
        result.setdefault(lane,{'release':registration['release'],'effective_run':registration['effective_run']})
    return result


def build_memory(root,registration,*,registry_sha256=None):
    decisions=[];sources={}
    for lane,ref in lane_registrations(root,registration).items():
        path=root/'reports'/ref['release']/'decision_index.json'
        actual=file_hash(path)
        if ref.get('decision_sha256',actual)!=actual:raise ValueError('Published decision index changed: '+lane)
        selected=[d for d in read_json(path)['decisions'] if d['lane']==lane]
        if not selected:raise ValueError('No published decisions: '+lane)
        decisions.extend(selected);sources[path.relative_to(root).as_posix()]=actual
    if len({d['item_id'] for d in decisions})!=len(decisions):raise ValueError('Duplicate item identities across published lanes')
    if registry_sha256 is None:
        registry_path=root/'reports/latest.json'
        if read_json(registry_path)!=registration:raise ValueError('Unpublished registration requires its actual pending-file hash')
        registry_sha256=file_hash(registry_path)
    return {'source':'reports/latest.json','source_sha256':registry_sha256,
            'decision_sources':sources,'decisions':decisions,
            'knowledge':{d['item_id']:annotate(d) for d in decisions},'knowledge_schema':1}


def refresh_memory(root=ROOT):
    registration=read_json(root/'reports/latest.json')
    memory=build_memory(root,registration)
    write_json(root/'src/quant_research/data/research_memory.json',memory)
    return memory


def publish(lane,release,*,root=ROOT):
    directory=(root/'reports'/release).resolve()
    if not directory.is_relative_to((root/'reports').resolve()):raise ValueError('Release leaves reports root')
    summary=read_json(directory/'research_summary.json')
    if lane not in summary['lanes']:raise ValueError('Release does not own the requested lane')
    rows=[r for r in summary['results'] if r['lane']==lane]
    if (not rows or summary['lanes'][lane]['completed']!=len(rows)
        or summary['lanes'][lane].get('planned')!=len(rows)
        or len({r['item_id'] for r in rows})!=len(rows)
        or not all(r.get('deep_review_completed') for r in rows)):
        raise ValueError('Incomplete lane closeout')
    index=read_json(directory/'decision_index.json')['decisions']
    if {r['item_id'] for r in rows}!={d['item_id'] for d in index if d['lane']==lane}:
        raise ValueError('Decisions do not cover completed research items')
    for decision in index:
        if decision['lane']!=lane:continue
        if not (root/decision['evidence']).is_file():raise ValueError('Missing decision evidence')
    registration=read_json(root/'reports/latest.json')
    lane_refs=lane_registrations(root,registration)
    lane_refs[lane]={'release':release,'effective_run':summary['effective_run'],
                     'decision_sha256':file_hash(directory/'decision_index.json'),
                     'summary_sha256':file_hash(directory/'research_summary.json')}
    registration['lane_releases']=lane_refs
    # The registry rename is the publication point. Restore the prior package
    # projection if that final rename fails; no new run can miss a new negative
    # during the intervening conservative (memory-first) write.
    memory_path=root/'src/quant_research/data/research_memory.json'
    prior=memory_path.read_bytes() if memory_path.exists() else None
    pending=root/'reports/latest.pending.json'
    write_json(pending,registration)
    memory=build_memory(root,registration,registry_sha256=file_hash(pending))
    try:
        write_json(memory_path,memory)
        pending.replace(root/'reports/latest.json')
    except Exception:
        if prior is not None:memory_path.write_bytes(prior)
        raise
    return {'status':'published','lane':lane,'release':release,'memory_decisions':len(memory['decisions']),
            'decision_sources':memory['decision_sources'],'registry_sha256':file_hash(root/'reports/latest.json')}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lane',required=True);p.add_argument('--release',required=True)
    args=p.parse_args();print(json.dumps(publish(args.lane,args.release),indent=2))
