"""Inventory, copy, verify and retarget the explicitly selected research evidence.

Never deletes sources. The frozen plan is the rollback map for old object URIs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from quant_research.adapters.central import CentralStore, encoded, check
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.adapters.learning import LearningJournal
from quant_research.adapters.central_learning import CentralLearningJournal
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent/'backtesting'
LANES = ['adaptive_etf_rotation','bank_fire_cashflow','trend_following','equity_market_neutral','financial_sector_tactical_allocation']
REPORT = ROOT/'reports/storage-v1'


def locate(uri):
    text = str(uri).replace('\\','/')
    if text.startswith('bt-archive://'):
        return None
    if text.startswith('/mnt/') and len(text)>7 and text[6]=='/':
        text = text[5].upper()+':/'+text[7:]
    path = Path(text)
    return path if path.is_absolute() else OLD/path


def plan(store, out):
    check(not out.exists(),'plan already exists; resume the frozen plan')
    entries = []
    with store.connection() as con, con.cursor() as c:
        for table in ['research_artifact_blob_ref','research_artifact_document']:
            c.execute(f'SELECT b.id,b.run_id,b.logical_name,b.object_uri,b.sha256,b.byte_size FROM {table} b '
                'JOIN research_artifact_run r ON r.run_id=b.run_id WHERE r.strategy_family IN ('+','.join(['%s']*len(LANES))+') AND b.object_uri IS NOT NULL AND b.object_uri<>%s',(*LANES,''))
            for identity,run,name,uri,digest,size in c.fetchall():
                path = locate(uri)
                entries.append({'source_system':'backtesting','table':table,'id':identity,'run_id':run,'logical_name':name,
                    'old_uri':uri,'path':str(path) if path else None,'sha256':digest,'registered_bytes':size,
                    'exists':path.is_file() if path else False})
    for folder in ['legacy','fsta-preparation','review','runs','snapshots','snapshots-v2','snapshots-v3',
                   'snapshots-fsta-v1','snapshots-fsta-v2','snapshots-fsta-v3','snapshots-fsta-v4','optimization-v1','verification']:
        for path in sorted((ROOT/'artifacts'/folder).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                entries.append({'source_system':'quant-research','path':str(path),'relative':path.relative_to(ROOT).as_posix(),
                                'sha256':file_hash(path),'registered_bytes':path.stat().st_size,'exists':True})
    for folder in ['reports','docs']:
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and 'storage-v1' not in path.parts and path.name!='unified-storage-requirement.md':
                entries.append({'source_system':'quant-research','path':str(path),'relative':path.relative_to(ROOT).as_posix(),
                                'sha256':file_hash(path),'registered_bytes':path.stat().st_size,'exists':True})
    for path in sorted((Path('D:/bt_shared_data/quant_research')).glob('*/*.zip')):
        if path.parent.name=='continuity-v1' and path.name!='evidence-final.zip': continue
        entries.append({'source_system':'quant-archive','path':str(path),'sha256':file_hash(path),
                        'registered_bytes':path.stat().st_size,'exists':True})
    result={'schema':1,'created_at':datetime.now(timezone.utc).isoformat(),'lanes':LANES,'entries':entries}
    result['sha256']=canonical_hash(result);write_json(out,result)
    summary={'plan_sha256':result['sha256'],'entries':len(entries),'missing_entries':sum(not e['exists'] for e in entries),
             'unique_known_hashes':len({e['sha256'] for e in entries if e['sha256']}),'source_root':str(ROOT),'plan_path':str(out)}
    write_json(REPORT/'plan.json',summary)
    return summary


def retarget(store, entries, objects):
    changed=0
    with store.connection() as con, con.cursor() as c:
        for e in entries:
            if e['source_system']!='backtesting' or e.get('sha256') not in objects: continue
            obj=objects[e['sha256']];table=e['table']
            check(table in ['research_artifact_blob_ref','research_artifact_document'],'unexpected legacy table')
            c.execute(f'SELECT object_uri,sha256 FROM {table} WHERE id=%s FOR UPDATE',(e['id'],))
            row=c.fetchone()
            check(row and row[1]==e['sha256'] and row[0] in (e['old_uri'],obj['uri']),'legacy reference changed during migration')
            if row[0]!=obj['uri']:
                c.execute(f'UPDATE {table} SET object_uri=%s WHERE id=%s',(obj['uri'],e['id']))
                changed+=1
    return changed


def repair_plan(store, source, out):
    check(not out.exists(),'repaired plan already exists')
    frozen=read_json(source)
    check(canonical_hash({k:v for k,v in frozen.items() if k!='sha256'})==frozen['sha256'],'original plan changed')
    entries=frozen['entries'];available={e['sha256'] for e in entries if e['exists']}
    missing=sorted({e['sha256'] for e in entries if e.get('sha256') and e['sha256'] not in available})
    recovered=[]
    if missing:
        with store.connection() as con,con.cursor() as c:
            c.execute('SELECT DISTINCT sha256,object_uri,byte_size FROM research_artifact_blob_ref WHERE sha256 IN ('+','.join(['%s']*len(missing))+')',missing)
            for digest,uri,size in c.fetchall():
                path=locate(uri)
                if path and path.is_file():
                    recovered.append({'source_system':'registered-recovery','path':str(path),'sha256':digest,
                                      'registered_bytes':size,'exists':True,'registered_uri':uri})
    result={**frozen,'entries':entries+recovered,'supersedes_plan':frozen['sha256']}
    result.pop('sha256');result['sha256']=canonical_hash(result);write_json(out,result)
    summary={'plan_sha256':result['sha256'],'entries':len(result['entries']),'recovery_sources':len(recovered),
             'missing_unique_hashes_before_recovery':len(missing),'plan_path':str(out)}
    write_json(REPORT/'plan.json',summary)
    return summary


def execute(store, path):
    frozen=read_json(path)
    check(canonical_hash({k:v for k,v in frozen.items() if k!='sha256'})==frozen['sha256'],'migration plan changed')
    entries=frozen['entries'];groups={};gaps=[]
    for e in entries:
        if not e['exists'] or not e.get('sha256'):
            gaps.append({**e,'reason':'missing_source_or_unidentified'});continue
        groups.setdefault(e['sha256'],[]).append(e)
    # The original URI rollback map must itself be durable before any retarget.
    frozen_obj=store.stage_object(path);store.register_objects([frozen_obj])
    store.put('migration','storage-v1-plan',frozen_obj)
    log=path.parent/'copy_receipts.jsonl';objects={}
    def copy(group):
        digest,values=group
        errors=[]
        for e in values:
            try:
                obj=store.stage_object(e['path'],digest)
                obj['sources']=[x['source_system']+':'+x.get('relative',x['path']) for x in values]
                return obj,None
            except Exception as exc: errors.append(type(exc).__name__+': '+str(exc))
        return None,{'sha256':digest,'entries':values,'errors':errors}
    with ThreadPoolExecutor(max_workers=6) as pool, log.open('w',encoding='utf-8') as stream:
        pending=[]
        for n,(obj,error) in enumerate(pool.map(copy,groups.items()),1):
            stream.write(encoded({'object':obj,'error':error})+'\n');stream.flush()
            if error:gaps.append(error)
            else:objects[obj['sha256']]=obj;pending.append(obj)
            if len(pending)>=100:store.register_objects(pending);pending=[]
            if n%100==0:print(encoded({'copied':n,'total':len(groups),'gaps':len(gaps)}),flush=True)
        if pending:store.register_objects(pending)
    # Record gaps and completed copies before switching any old reference.
    gaps=[e for e in gaps if e.get('sha256') not in objects]
    report={'plan_sha256':frozen['sha256'],'objects':len(objects),'bytes':sum(o['byte_size'] for o in objects.values()),
            'gaps':gaps,'source_files_deleted':0,'objects_by_hash':objects}
    write_json(path.parent/'migration.json',report)
    manifest=store.stage_object(path.parent/'migration.json');store.register_objects([manifest])
    store.put('migration','storage-v1-objects',manifest)
    changed=retarget(store,entries,objects)
    memory=read_json(ROOT/'src/quant_research/data/research_memory.json')
    store.seed('memory','published',memory)
    journal=LearningJournal(ROOT/'reports/optimization-v1/learning',evidence_root=ROOT)
    claims=CentralLearningJournal('optimization-v1',evidence_root=ROOT,store=store).import_events(journal.events())
    summary={k:v for k,v in report.items() if k not in ['gaps','objects_by_hash']}
    summary.update(gap_entries=len(gaps),changed_legacy_references=changed,memory_decisions=len(memory['decisions']),
                   learning_claims=len(claims),manifest=manifest,plan=frozen_obj)
    write_json(REPORT/'migration.json',summary)
    write_json(REPORT/'gaps.json',gaps)
    return summary


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['plan','repair-plan','execute']);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--previous',type=Path)
    args=p.parse_args();store=CentralStore()
    if args.action=='repair-plan':result=repair_plan(store,args.previous,args.plan)
    else:result=plan(store,args.plan) if args.action=='plan' else execute(store,args.plan)
    print(encoded(result),flush=True)
