"""Source126: exact basic surveillance fields, with independent image-table counts."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,time
import aer_influenza_cell_extraction as previous
from aer_influenza_cell_extraction import ROOT,OUT as SOURCE125,SOURCE124,strict_cell,ref
from aer_influenza_period_originals_review import Readback
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-core-fields-v1';PREP=ROOT/'artifacts/aer-influenza-core-fields-preparation-v1'
TRIAL='AER-INFLUENZA-CORE-FIELDS-126';DIRECTION='original-influenza-surveillance-core-field-reopening'
BEFORE='3822652b815f1fd9b3e13752fc069ccfd557cc7eeef48da29dae1e86c2e93951';SECONDS=2400;CAP=128*1024**2
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-core-fields.md',*previous.CODE]


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==125 and state['used']['attempts']==old['budget']['attempts']==124
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    rb=Readback(s);source=state['trials'][previous.TRIAL]['outcome']['evidence_refs'][0];assert source['sha256']==ref(SOURCE125/'artifact_bundle.json')['sha256']
    inventory=read_json(rb.member(SOURCE124,'field-inventory.json'));diagnostics=read_json(rb.member(SOURCE124,'field-diagnostics.json'));cell_inventory=read_json(rb.member(SOURCE125,'cell-inventory.json'))
    image_periods=[r['period'] for r in diagnostics['table_extraction_gaps'] if all(not x['numeric_text_present'] for engine in r['engines'].values() for x in engine)]
    assert len(image_periods)==53 and len(inventory['records'])==265 and inventory['metrics']['originals']==264
    manual=read_json(rb.member(SOURCE125,'manual-transcript.json'));reused={p:manual['counts_in_physical_row_order'][p][:2] for p in image_periods if p in manual['counts_in_physical_row_order']}
    assert set(reused)=={'2021-W24','2021-W27','2021-W52','2022-W01','2022-W25'}
    pf=read_json(rb.member(SOURCE125,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    import pandas as pd
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222 and market['carriers']==44 and market['tushare_points_ceiling']==8000
    for p in previous.CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    s.resolve(pf['history_ref']['sha256']);auditref=ref(ROOT/'artifacts/aer-influenza-cell-extraction-review-v1/artifact_bundle.json');s.resolve(auditref['sha256'])
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source125_ref':source,'source125_audit_ref':auditref,'source124_ref':ref(SOURCE124/'artifact_bundle.json'),'source124_inventory':inventory,
     'image_periods':image_periods,'new_visual_periods':[p for p in image_periods if p not in reused],'reused_manual_counts':reused,'source125_inventory':cell_inventory,'actual_NAS_references':rb.references,
     'market':market,'market_ref':pf['market_ref'],'target_ref':pf['target_ref'],'formation_dates':dates,'history_ref':pf['history_ref'],'code_refs':code_refs,'previous_goal_turn':'Progress:source125 archived10879references and committedaa441a8e7f4c85c0401d366e73be765f2e434307;4grids/43OCRcells remain.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    preparation=s.freeze_tree(PREP);memory=state['trials'][previous.TRIAL]['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
     'expected':'Establish an exact complete-or-missing inventory of six basic tested/positive counts and regional reportedILI percentages from264 originals, independently checking53 image tables.',
     'falsifier':'Unreadable count, conflicting core readings, core count inconsistency or source timing/definition uncertainty prevents field or daily qualification.',
     'diagnostic_question':'Which basic surveillance fields can be read exactly from every held original without requiring subtype corrections or invented grid lines?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,auditref,preparation,pf['history_ref'],mandate['requirements_ref']],
     'source_contract':{'code_refs':code_refs,'image_periods':image_periods,'new_visual_periods':[p for p in image_periods if p not in reused],'reused_manual_counts':reused,'physical_page':4,
      'count_rows':['tested','positive'],'regions':['south','north','total'],'network_calls':0,'new_OCR_calls':0,'original_count':264,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Add1engineeringplan/attempt for independent53image-table core counts and complete264original field inventory; preserve all old work, other ceilings and science.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source, basic directly reported surveillance-field inventory and independent image counts.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read exact original core counts; preserve separate whole-table and timing failures.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-influenza-core-fields',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'image_tables':53,'new_visual_pages':48,'network_calls':0}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'raw-inventory.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    pf=read_json(PREP/'preflight.json');rb=Readback(s);records=[];images=[];last=time.perf_counter();cells={r['period']:r for r in pf['source125_inventory']['records']}
    for item in pf['source124_inventory']['records']:
        period=item['period']
        if item['status']=='missing_original':assert period=='2021-W50';records.append(item);continue
        row=read_json(rb.member(SOURCE124,item['file']));original=row['original'];pdf=rb.member(Path(original['source_root']),original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes']
        record={'period':period,'original':original,'source124_period_ref':ref(SOURCE124/item['file']),'ILI':row['comparison']['ILI_percent'],'ILI_equal_and_bound':row['comparison']['ILI_equal_and_bound'],
          'metadata':row['metadata'],'engines':{engine:{k:rows for k,rows in data['tables'][0]['rows'].items() if k in ['tested','positive']} for engine,data in row['engines'].items()},
          'source124_whole_table_comparison':row['comparison'],'source_ready_for_development':False,'candidate_designed':False}
        if period in cells:
            path=f'periods/{period}/cells/result.json';record['source125_cells']=read_json(rb.member(SOURCE125,path));record['source125_result_ref']=ref(SOURCE125/path)
        if period in pf['image_periods']:
            name=f'periods/{period}/cells/table.png' if cells[period]['grid_status']=='grid_found' else f'periods/{period}/page4.png';img=rb.member(SOURCE125,name);dest=OUT/'images'/(period+'.png');dest.parent.mkdir(exist_ok=True);shutil.copyfile(img,dest)
            view={'period':period,'physical_page':4,'image_file':dest.relative_to(OUT).as_posix(),'sha256':file_hash(dest),'source125_image_ref':ref(img),'source_sha256':original['sha256'],
              'view_kind':'table_crop' if cells[period]['grid_status']=='grid_found' else 'full_page','review_mode':'prior125_counts' if period in pf['reused_manual_counts'] else 'new_manual'}
            images.append(view);record['image']=view
        records.append(record)
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
    write_json(OUT/'raw-inventory.json',{'records':records,'complete':True,'network_calls':0,'new_OCR_calls':0});write_json(OUT/'image-inventory.json',{'images':images,'new_visual_periods':pf['new_visual_periods'],'reused_manual_counts':pf['reused_manual_counts']});write_json(OUT/'NAS-readback.json',{'references':rb.references,'objects':rb.verified})
    print(json.dumps({'periods':len(records),'originals':264,'images':len(images),'references':len(rb.references)}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed'] and read_json(OUT/'core-inventory.json')['complete']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-influenza-core-fields.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
