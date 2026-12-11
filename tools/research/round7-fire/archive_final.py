"""Archive final immutable accounts, publish reference delivery and hand off clocks."""
from pathlib import Path
from datetime import datetime,timezone
import argparse
import json
import shutil
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from publish import ROOT,OUT,REPORT,restore


def artifacts():
    rows=read_json(OUT/'top10-matrix/results.json');assert len(rows)==1560 and all(r['status']=='completed' for r in rows)
    frozen=OUT/'frozen-runtime';store=CentralStore()
    for folder in (ROOT/'src/quant_research',ROOT/'tools/research/round7-fire'):
        for p in sorted(folder.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py','.json') and p.name!='artifact_bundle.json':
                target=frozen/p.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists():assert file_hash(target)==file_hash(p)
                else:shutil.copyfile(p,target)
    seen=set();legacy=[]
    for group in ('early-target-recovery','late-target-recovery'):
        for ref in read_json(OUT/group/'code-refs.json'):
            key=(ref['path'],ref['sha256'])
            if key in seen:continue
            seen.add(key);original=Path(ref['path'])
            source=original if original.exists() and file_hash(original)==ref['sha256'] else store.resolve(ref['sha256'])
            obj=store.stage_object(source,expected=ref['sha256']);legacy.append(obj)
            relative=original.relative_to('D:/git/backtesting') if original.is_relative_to('D:/git/backtesting') else Path(ref['sha256'])/original.name
            target=frozen/'legacy-target-code'/relative;target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():assert file_hash(target)==ref['sha256']
            else:shutil.copyfile(source,target)
    store.register_objects(legacy)
    bundle=store.freeze_tree(OUT);back=restore(store,bundle,'final-artifacts');dest=Path(back['path'])
    checked={};unique_ids=set()
    for kind,result in [('screen',read_json(dest/'screen/results-resumed.json')),('top10-matrix',read_json(dest/'top10-matrix/results.json'))]:
        count=0;accounts=RunStore(dest/kind)
        for row in result:
            if row['status']=='completed':
                aid=row.get('account_id') or row['account']['account_id'];accounts.load_account(aid,required=True);count+=1;unique_ids.add(aid)
        checked[kind]=count
    assert sum(checked.values())==1609 and len(unique_ids)==1599
    receipt={'bundle':bundle,'readback':back,'account_full_schema_hash_readback':checked,'account_references_checked':1609,'distinct_account_identities_checked':1599,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    write_json(REPORT/'receipts/final-artifacts-archive.json',receipt);print(json.dumps(receipt),flush=True)


def publish():
    store=CentralStore();ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT,store=store)
    files=[p for p in REPORT.rglob('*') if p.is_file() and p.name!='artifact_bundle.json']
    store.register_objects([store.stage_object(p) for p in files])
    ref=session.reference(OUT/'reference-matrix/result.json')
    session.record_delivery(ledger,item_id='reference-matrix:round7-top10-original-treasury',classification='inherited',status='blocked',result_ref=ref)
    progress=session.task_progress(ledger)
    assert progress['N']==progress['M']==progress['R']==5 and progress['research_ready'] and not progress['ready']
    matrix=progress['reference_matrix'];assert matrix['planned']==1872 and matrix['completed']==matrix['reviewed']==1812 and len(matrix['missing_cells'])==60 and not matrix['errors'],matrix
    ledger.decide({'mode':'waiting_data','reason':'Round7历史Top10已完成1560/1560并100%经济复盘；旧Base156和旧国债96复用。研究5/5/5，但完整参考1812/1872，余60原国债容量冲突，整体门拒绝成功结案。',
        'next_action':'用户明确国债基准理论期初买持或遵守容量分批后，保留原失败，更新该基准合同并补完整156格；当前所有历史策略账户及复盘同身份复用。',
        'resume_condition':'原task继续、单一lane写入者；用户先确定国债口径，不放宽实际策略容量，不重置旧失败、确认或时钟。'})
    write_json(REPORT/'receipts/task-progress-final.json',progress)
    body,path,_=session.load_session(ledger);state=ledger.status()['state'];logs=[];missing_logs=[]
    for name in session.task_logs(body,path):
        p=Path(name)
        if p.is_file():
            obj=store.stage_object(p);store.register_objects([obj]);assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
            main=Path('D:/git/quant-research')/p.relative_to(ROOT) if p.is_relative_to(ROOT) else p
            logs.append({'original_path':str(p),'sha256':obj['sha256'],'bytes':p.stat().st_size,'main_path':str(main),'mapping_needed':main!=p})
        else:missing_logs.append(str(p))
    write_json(REPORT/'receipts/clock-handoff.json',{'run_id':body['run_id'],'started_at':body['started_at'],'timing_path':body['timing_path'],'logs':logs,'missing_logs':missing_logs,
        'instruction':'Preserve original timing-links bytes in CAS and main timing clock. Copy mapped logs bySHA; main writable links merge valid main plus relocated R7 paths, deduplicated by(run_id,path). Never retain old and relocated paths for the same worker log together. Do not reset or invent missing stage time.',
        'known_interruption':'Initial screen8worker interruption left original history span open; termination time unknown. Preserve unknown timing, actual resumed worker logs retained.'})
    write_json(REPORT/'receipts/final-state.json',{'run_id':body['run_id'],'session_status':body['status'],'lane_mode':state['mode'],'active_version':state['active_version'],
        'lease':state['lease'],'pending':[k for k,t in state['trials'].items() if t['status'] in ('planned','running','retryable')],
        'runtime_location':body['runtime_location'],'started_at':body['started_at'],'timing_path':body['timing_path'],
        'research_ready':True,'whole_reference_goal_complete':False,'reference_completed':1812,'reference_planned':1872,'closeout_called':False})
    print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R'],'ready':progress['ready'],'matrix':{k:v for k,v in matrix.items() if k!='missing_cells'}}),flush=True)


def reports():
    store=CentralStore();artifacts=read_json(REPORT/'receipts/final-artifacts-archive.json');summary=read_json(REPORT/'receipts/top10-summary.json')
    code_object=store.stage_object(Path(__file__));store.register_objects([code_object]);code_ref=session.reference(Path(__file__))
    bundle=store.freeze_tree(REPORT);back=restore(store,bundle,'final-reports')
    documents=[]
    for p in sorted(REPORT.rglob('*')):
        if p.is_file() and p.name not in ('artifact_bundle.json','final-archive.json'):
            documents.append({'path':p.relative_to(ROOT).as_posix(),'sha256':file_hash(p),'lane':'bank_fire_cashflow','run_id':'round7-fire',
                'status':'top10_reference_complete_treasury_choice_pending','purpose':'Round7历史49筛选全复盘；固定Top10每个26cohort×6；完整参考1812/1872，原国债60缺格保留。'})
    for row in read_json(OUT/'top10-matrix/results.json'):
        p=OUT/'top10-matrix/cells'/row['strategy_id']/row['cohort_id']/(row['scenario']+'.json')
        documents.append({'path':p.relative_to(ROOT).as_posix(),'sha256':file_hash(p),'lane':'bank_fire_cashflow','run_id':'round7-fire',
            'strategy':row['strategy_id'],'cohort':row['cohort_id'],'scenario':row['scenario'],'capital_cny':1_000_000,'status':'completed',
            'purpose':'原生100万元参考账户；同cohort风险收益/费用/提款，非新五候选'})
    body={'schema':'round7_fire_delivery_v1','run_id':'round7-fire','lane':'bank_fire_cashflow','task_id':'research-45483c7bfbbf429a84db1d2fe63ee8b1',
        'status':'top10_complete_original_treasury_incomplete','screen':{'frozen_pool':68,'completed':49,'reviewed':49,'source_blocked':19},
        'top10':summary,'original_task':{'N':5,'M':5,'R':5,'active':True,'closeout_called':False},
        'artifact_bundle':artifacts['bundle'],'artifact_readback':artifacts['readback'],'report_bundle':bundle,'report_readback':back,
        'reference_plan_ref':session.reference(OUT/'reference-matrix/plan.json'),'reference_result_ref':session.reference(OUT/'reference-matrix/result.json'),
        'documents':documents,'final_archive_script_ref':code_ref,'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    rev=store.put('operational_review','round7-fire',body);saved,actual=store.get('operational_review','round7-fire');assert saved==body and rev==actual
    receipt={'artifact_bundle':artifacts['bundle'],'artifact_readback':artifacts['readback'],'account_readback':artifacts['account_full_schema_hash_readback'],
        'report_bundle':bundle,'report_readback':back,'mysql_kind':'operational_review','mysql_key':'round7-fire','mysql_revision':rev,'mysql_readback_passed':True,
        'documents':len(documents),'research_closeout_called':False,'whole_reference_goal_complete':False,'reference_completed':1812,'reference_planned':1872,
        'reference_plan_ref':body['reference_plan_ref'],'reference_result_ref':body['reference_result_ref'],'final_archive_script_ref':code_ref}
    p=REPORT/'receipts/final-archive.json';write_json(p,receipt);obj=store.stage_object(p);store.register_objects([obj]);assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
    print(json.dumps({**receipt,'receipt_sha256':obj['sha256']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['artifacts','publish','reports']);args=parser.parse_args();globals()[args.phase]()
