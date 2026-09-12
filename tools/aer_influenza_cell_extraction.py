"""Bounded local cell extraction for the exact source124 table gaps."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,re,shutil,subprocess,time
import aer_influenza_weekly_fields as previous
from aer_influenza_weekly_fields import ROOT,OUT as SOURCE124,ref
from aer_influenza_large_originals import BUNDLED,POPPLER
from aer_influenza_period_originals_review import Readback
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-cell-extraction-v1';PREP=ROOT/'artifacts/aer-influenza-cell-extraction-preparation-v1';PREFLIGHT=ROOT/'artifacts/aer-influenza-cells-preflight-v1'
TRIAL='AER-INFLUENZA-CELL-EXTRACTION-125';DIRECTION='original-influenza-surveillance-cell-extraction-reopening'
BEFORE='7a225bade73e490dcfc7f0edcdf4badba66dad65987fbb4d2334fd5114d77a6e';SECONDS=3600;CAP=256*1024**2;MAX_CALLS=0
WORKER=ROOT/'tools/aer_influenza_cell_ocr_worker.py';TESS=Path('C:/Program Files/Tesseract-OCR/tesseract.exe')
CODE=[Path(__file__),WORKER,ROOT/'docs/adaptive-etf-influenza-cell-extraction.md',*previous.CODE]
VISUAL=['2021-W24','2021-W27','2021-W52','2022-W01','2022-W25','2022-W26','2023-W05','2025-W04','2025-W05','2025-W13','2025-W28','2025-W47','2026-W21','2026-W27']


def strict_cell(text):
    match=re.fullmatch(r'(\d+)(?:\((\d+(?:\.\d+)?)%\))?',re.sub(r'\s+','',text or '').replace('（','(').replace('）',')'))
    return {'count':int(match[1]),'printed_percent':match[2]} if match else None


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==124 and state['used']['attempts']==old['budget']['attempts']==123
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    rb=Readback(s);source=state['trials']['AER-INFLUENZA-WEEKLY-FIELDS-124']['outcome']['evidence_refs'][0];assert source['sha256']==ref(SOURCE124/'artifact_bundle.json')['sha256']
    diag=read_json(rb.member(SOURCE124,'field-diagnostics.json'));gaps=diag['table_extraction_gaps'];assert len(gaps)==96
    inputs=[]
    for gap in gaps:
        row=read_json(rb.member(SOURCE124,f"periods/{gap['period']}.json"));assert not row['comparison']['complete_tables_both_engines'];inputs.append({'period':gap['period'],'original':row['original'],'source124_period_ref':rb.manifest(SOURCE124)[f"periods/{gap['period']}.json"]})
    pf=read_json(rb.member(SOURCE124,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    import pandas as pd
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222 and market['carriers']==44 and market['tushare_points_ceiling']==8000
    for p in previous.CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    for key in ['history_ref','source123_audit_ref']:s.resolve(pf[key]['sha256'])
    auditref=ref(ROOT/'artifacts/aer-influenza-weekly-fields-review-v1/artifact_bundle.json');s.resolve(auditref['sha256'])
    binding=read_json(PREFLIGHT/'final-worker-binding.json');assert binding['worker_ref']['sha256']==file_hash(WORKER)
    for r in binding['verified_references']:rb.verify(Path(r['path']),r)
    legacy=read_json(rb.member(ROOT/'artifacts/aer-influenza-period-originals-v1','sentinel-review.json'));oracle=next(x for x in legacy['tables'] if x['period']=='2021-W27')['counts']
    sample=read_json(rb.member(SOURCE124,'visual-review.json'));labels=['tested','positive','A','H3','H1','A_untyped','B','B_untyped','Victoria','Yamagata'];expected_image=[oracle[k] for k in labels]
    image=read_json(PREFLIGHT/binding['known_image_directory']/'result.json');text=read_json(PREFLIGHT/binding['known_text_directory']/'result.json');expected_text=sample['manually_transcribed_count_tables']['2023-W10']
    known_checks=[]
    for name,data,expected in [('image',image,expected_image),('text',text,expected_text)]:
        assert data['geometry']['status']=='grid_found' and len(data['cells'])==30
        for cell in data['cells']:
            if cell['parsed'] is not None:assert cell['parsed']['count']==expected[cell['row']][cell['column']]
            if name=='text':assert strict_cell(cell['pdfplumber_text'])==cell['parsed']
        known_checks.append({'sample':name,'matched_count_cells':sum(c['parsed'] is not None for c in data['cells']),'missing_primary_cells':sum(c['parsed'] is None for c in data['cells'])})
    assert known_checks[0]['matched_count_cells']==29 and known_checks[1]['matched_count_cells']==30
    runtime={k:ref(p) for k,p in [('python',BUNDLED),('poppler',POPPLER),('tesseract',TESS),('eng_traineddata',TESS.parent/'tessdata/eng.traineddata')]}
    p=subprocess.run([str(TESS),'--version'],capture_output=True,timeout=10);assert p.returncode==0;(PREFLIGHT/'tesseract-version.txt').write_bytes(p.stdout+p.stderr)
    write_json(PREFLIGHT/'final-validation.json',{'known_checks':known_checks,'runtime_refs':runtime,'binding':binding,'source_refs':rb.references,'worker_ref':ref(WORKER)})
    preflight_bundle=s.freeze_tree(PREFLIGHT);mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source124_ref':source,'source124_audit_ref':auditref,'OCR_preflight_ref':preflight_bundle,'known_checks':known_checks,'inputs':inputs,'runtime_refs':runtime,'actual_NAS_references':rb.references,
        'market':market,'market_ref':pf['market_ref'],'target_ref':pf['target_ref'],'formation_dates':dates,'history_ref':pf['history_ref'],'code_refs':code_refs,'previous_goal_turn':'Progress:264PDF fieldinventory and six visible contradictions, source124 commit011e645a7be8116e45bf3568621dafc7ef96888b.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    preparation=s.freeze_tree(PREP);memory=state['trials']['AER-INFLUENZA-WEEKLY-FIELDS-124']['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
        'expected':'Recover coordinate-bound raw numeric-cell evidence for all96 known text extraction gaps, retaining OCR and original-content failures.',
        'falsifier':'Ambiguous grid, OCR/text disagreement, malformed printed cells or unresolved source semantics prevents qualification.',
        'diagnostic_question':'Can original grid geometry and local OCR expose the missing cells without inferring them from arithmetic or later data?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,auditref,preflight_bundle,preparation,pf['history_ref'],mandate['requirements_ref']],
        'source_contract':{'code_refs':code_refs,'inputs':inputs,'network_calls':0,'physical_page':4,'render_long_edge':2100,'worker_timeout':120,'fixed_visual_periods':VISUAL,
            'extra_visual_pages':[{'period':'2023-W10','page':4,'role':'known_control'},{'period':'2025-W52','page':5,'role':'prior_date_anomaly'}],'reuse_known_image_period':'2021-W27',
            'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Add1engineeringplan/attempt for96 exact original cell-extraction gaps using installed OCR; other ceilings and all old science unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source, coordinate and OCR evidence for exact table gaps.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read only the96 known gap tables and preserve raw cell evidence.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-influenza-cell-extraction',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(PREFLIGHT,OUT/'provenance/OCR-preflight')
    print(json.dumps({'trial':TRIAL,'tables':96,'network_calls':0}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'cell-inventory.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    pf=read_json(PREP/'preflight.json')
    for obj in pf['runtime_refs'].values():assert file_hash(obj['path'])==obj['sha256']
    rb=Readback(s);rows=[];begun=time.perf_counter();last=begun
    for item in plan['source_contract']['inputs']:
        period=item['period'];original=item['original'];root=Path(original['source_root']);pdf=rb.member(root,original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes']
        destination=OUT/'periods'/period;destination.mkdir(parents=True);prefix=destination/'page4';row={'period':period,'original':original,'source124_period_ref':item['source124_period_ref'],'candidate_designed':False,'source_ready_for_development':False}
        if period=='2021-W27':
            shutil.copyfile(PREFLIGHT/'2021-W27-page4.png',prefix.with_suffix('.png'));shutil.copytree(PREFLIGHT/'known-two-modes',destination/'cells');row.update(status='read',reused_preflight=True,worker_returncode=0)
        else:
            try:
                args=[str(POPPLER),'-f','4','-l','4','-singlefile','-scale-to','2100','-png',str(pdf),str(prefix)];p=subprocess.run(args,capture_output=True,timeout=60);(destination/'render-stderr.txt').write_bytes(p.stderr);row['render_returncode']=p.returncode;assert p.returncode==0
                args=[str(BUNDLED),'-B',str(WORKER),str(prefix.with_suffix('.png')),str(destination/'cells'),'--pdf',str(pdf)]
                p=subprocess.run(args,capture_output=True,timeout=120);(destination/'worker-stdout.txt').write_bytes(p.stdout);(destination/'worker-stderr.txt').write_bytes(p.stderr);row.update(worker_returncode=p.returncode,worker_command=args,reused_preflight=False);assert p.returncode==0;row['status']='read'
            except Exception as e:row.update(status='failed',error_type=type(e).__name__,error=str(e)[:1000])
        result_path=destination/'cells/result.json'
        if result_path.exists():
            result=read_json(result_path);row['result_ref']=ref(result_path);row['grid_status']=result['geometry']['status'];cells=result['cells']
            row.update(cells=len(cells),primary_parsed=sum(c['parsed'] is not None for c in cells),fallback_parsed=sum(c.get('fallback_psm13',{}).get('parsed') is not None for c in cells if c.get('fallback_psm13')),
                geometric_text_parsed=sum(strict_cell(c.get('pdfplumber_text')) is not None for c in cells),OCR_text_equal=sum(c['parsed'] is not None and c['parsed']==strict_cell(c.get('pdfplumber_text')) for c in cells))
        if prefix.with_suffix('.png').exists():row['page_ref']=ref(prefix.with_suffix('.png'))
        write_json(destination/'receipt.json',row);rows.append(row);write_json(OUT/'cell-inventory-progress.json',{'records':rows,'complete':False})
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
        if len(rows)%10==0:print(json.dumps({'tables_processed':len(rows),'seconds':time.perf_counter()-begun}),flush=True)
    metrics={'tables':len(rows),'network_calls':0,'grid_status':dict(Counter(r.get('grid_status','failed') for r in rows)),'worker_failures':sum(r['status']=='failed' for r in rows),
        **{k:sum(r.get(k,0) for r in rows) for k in ['cells','primary_parsed','fallback_parsed','geometric_text_parsed','OCR_text_equal']},'reused_preflight_tables':sum(r.get('reused_preflight',False) for r in rows)}
    write_json(OUT/'cell-inventory.json',{'records':rows,'metrics':metrics,'complete':True,'candidate_designed':False,'source_ready_for_development':False});write_json(OUT/'NAS-readback.json',{'references':rb.references,'objects':rb.verified});print(json.dumps(metrics),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed'] and read_json(OUT/'cell-inventory.json')['complete']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-influenza-cell-extraction.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
