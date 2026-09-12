"""Source127: retained original clocks, full actual-market dates and explicit gaps."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,csv,json,shutil,time
import numpy as np
import pandas as pd
import aer_influenza_core_fields as previous
from aer_influenza_core_fields import ROOT,OUT as SOURCE126,ref
from aer_influenza_clock_fields import clock_record,daily_diagnostics
from aer_influenza_period_originals_review import Readback
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual

OUT=ROOT/'artifacts/aer-influenza-clock-replay-v1';PREP=ROOT/'artifacts/aer-influenza-clock-preparation-v1'
SOURCE123=ROOT/'artifacts/aer-influenza-final-gaps-v1';SOURCE120=ROOT/'artifacts/aer-influenza-announcements-v1';MARKET=ROOT/'artifacts/aer-semiconductor-daily-input-v1'
TRIAL='AER-INFLUENZA-CLOCK-REPLAY-127';DIRECTION='original-influenza-surveillance-clock-reopening'
BEFORE='14f6dc45889375e5be21e441d5f5309a4c71f982c30febfa5f6cff28669c3eef';SECONDS=2400;CAP=256*1024**2
CODE=list(dict.fromkeys([Path(__file__),ROOT/'tools/aer_influenza_clock_fields.py',ROOT/'docs/adaptive-etf-influenza-clock-replay.md',ROOT/'tools/aer_semiconductor_daily_fields.py',*previous.CODE]))


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==126 and state['used']['attempts']==old['budget']['attempts']==125
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    rb=Readback(s);source=state['trials'][previous.TRIAL]['outcome']['evidence_refs'][0];assert source['sha256']==ref(SOURCE126/'artifact_bundle.json')['sha256']
    core=read_json(rb.member(SOURCE126,'core-inventory.json'));inventory=read_json(rb.member(SOURCE123,'attachment-inventory.json'));notices=read_json(rb.member(SOURCE120,'announcements.json'))
    assert len(core['records'])==len(inventory['records'])==len(notices['records'])==265 and core['metrics']['originals']==264
    pf=read_json(rb.member(SOURCE126,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222 and market['carriers']==44 and market['tushare_points_ceiling']==8000
    for p in previous.CODE:assert file_hash(p)==pf['code_refs'][p.name]['sha256']
    s.resolve(pf['history_ref']['sha256']);auditref=ref(ROOT/'artifacts/aer-influenza-core-fields-review-v1/artifact_bundle.json');s.resolve(auditref['sha256'])
    manifest=rb.manifest(MARKET);selection={k:v for k,v in manifest.items() if k.startswith('market110/')};assert len(selection)==565
    targets=[k for k,v in selection.items() if v['sha256']==pf['target_ref']['sha256']];assert len(targets)==1
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source126_ref':source,'source126_audit_ref':auditref,'source123_ref':ref(SOURCE123/'artifact_bundle.json'),'source120_ref':ref(SOURCE120/'artifact_bundle.json'),
      'core_inventory':core,'attachment_inventory':inventory,'announcement_inventory':notices,'actual_NAS_references':rb.references,'market':market,'market_ref':pf['market_ref'],'target_ref':pf['target_ref'],
      'market_bundle_ref':ref(MARKET/'artifact_bundle.json'),'market_selection':selection,'market_target_file':targets[0],'formation_dates':dates,'history_ref':pf['history_ref'],'code_refs':code_refs,
      'previous_goal_turn':'Progress:126extracted264core originals and confirmed2025W33sum error;1514NASrefs verified,commit1dd90454d35d25e8e319f63363523d0ab9adc062.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    preparation=s.freeze_tree(PREP);memory=state['trials'][previous.TRIAL]['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':0,'storage_bytes':CAP},
      'expected':'Measure actual1222day current-announced versus retained-version coverage, preserving missing originals, source errors and revision clocks; verify full44carrier market inputs.',
      'falsifier':'Any current-announced report lacking original, valid core counts or an elapsed recorded clock envelope prevents complete current-week historical input. Neither envelope proves historical first vintage.',
      'diagnostic_question':'Can current retained weekly inputs represent the latest announced information across every actualBaseformationdate without silently using older or later versions?',
      'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,auditref,preparation,pf['history_ref'],mandate['requirements_ref']],
      'source_contract':{'code_refs':code_refs,'network_calls':0,'new_OCR_calls':0,'notices':265,'originals':264,'formation_dates':dates,'formation_cutoff':'23:59 Asia/Shanghai',
       'date_only_bound':'next00:00 Asia/Shanghai','clock_policy':'max declared publication boundary,explicit PDF metadata,PDF and noticeURL date boundaries,and PDFHTTP Last-Modified; add current noticeHTTP clock separately when recorded.',
       'selection_policy':'Latest announced week and latest eligible retained week separately; current fields absent on any current-report failure. No silent forward-fill.',
       'shared_market_source':ref(MARKET/'artifact_bundle.json'),'shared_market_members':565,'copy_shared_market_to_run':True,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Add1engineeringplan/attempt for full-day retained-source clock diagnostic and actual44carrier market verification; other ceilings and science unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source, explicit current-versus-retained clock coverage over actualBase dates.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Audit recorded clocks and full-day coverage without candidate design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-influenza-clock-replay',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'notices':265,'originals':264,'formation_dates':1222,'network_calls':0}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'clock-inventory.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    pf=read_json(PREP/'preflight.json');rb=Readback(s);last=time.perf_counter()
    def heartbeat():
        nonlocal last
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
    for name,obj in pf['market_selection'].items():
        source=rb.verify(MARKET/name,obj);destination=OUT/'market114'/Path(name).relative_to('market110');destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination);assert file_hash(destination)==obj['sha256'];heartbeat()
    oldroot=str(MARKET/'market110');newroot=str(OUT/'market114')
    def relocate(v):
        if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
        if isinstance(v,list):return [relocate(x) for x in v]
        if isinstance(v,str) and v.startswith(oldroot):return newroot+v[len(oldroot):]
        return v
    state=l.status()['state'];mandate=l.mandate(state);config=relocate(pf['market']['actual_relocated_config']);prepared=aer_actual.prepare({'config':config,'workspace':str(ROOT),'execution':mandate['execution'],'constraints':mandate['constraints'],'window':plan['window']})
    dates=prepared['sessions'];targets=prepared['targets'];codes=list(targets.columns);assert len(dates)==1222 and len(codes)==44 and prepared['source_preflight']['execution_inputs_ready']
    assert dates.strftime('%Y-%m-%d').tolist()==pf['formation_dates'];expected=pd.read_parquet(OUT/'market114'/Path(pf['market_target_file']).relative_to('market110')).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1),expected.sort_index(axis=1),check_names=False,check_exact=True)
    library=pd.read_parquet(OUT/'market114/return-library44.parquet').set_index('trade_date');observed=pd.read_parquet(OUT/'market114/observed-components44.parquet').set_index('trade_date');library.index=pd.to_datetime(library.index);observed.index=pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library)==set(observed)==set(codes) and np.isfinite(library.iloc[1:].to_numpy()).all()
    quote_checks=[]
    for field,frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame)==set(codes) and np.isfinite(frame.to_numpy()).all();assert (frame.to_numpy()>=0).all() if field=='volume' else (frame.to_numpy()>0).all()
        quote_checks.append({'field':field,'shape':list(frame.shape),'finite_cells':int(frame.size),'zero_cells':int((frame==0).to_numpy().sum())})
    reconstructed=prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0)&library.reindex(columns=codes).notna();pd.testing.assert_frame_equal(reconstructed,observed.reindex(columns=codes),check_names=False,check_exact=True)
    permissions=config['permission_receipts'];assert len(permissions)==9 and all(r['status']=='verified' and r['points']<=8000 for r in permissions)
    write_json(OUT/'market-validation.json',{'carriers':44,'formation_dates':1222,'actual_relocated_config':config,'snapshot_identity':prepared['adapter'].snapshot.identity,'source_preflight':prepared['source_preflight'],'permission_receipts':permissions,
      'base_target_cells_equal':1222*44,'all_nonzero_base_targets_preserved':True,'component_mask_cells_equal':1222*44,'raw_quote_checks':quote_checks,'shared_market_files_verified_and_copied':565,'new_accounts':0,'first_vintage_or_opening_depth_certified':False})
    write_json(OUT/'market-relocation.json',{'source_root':oldroot,'destination_root':newroot,'target_file':pf['market_target_file']});heartbeat()
    notice_map={r['period']:r for r in pf['announcement_inventory']['records']};core_map={r['period']:r for r in pf['core_inventory']['records']};inputs=[]
    def header_input(root,filename):
        names=[n for n in rb.manifest(root) if Path(n).parent==Path(filename).parent and Path(n).name=='headers.txt'];assert len(names)<=1
        if not names:return None,None
        p=rb.member(root,names[0]);return p.read_text(encoding='latin-1'),ref(p)
    for attachment in pf['attachment_inventory']['records']:
        period=attachment['period'];nr=Path(attachment['notice_source_root']);notice=rb.member(nr,attachment['notice_file']);assert file_hash(notice)==attachment['notice_sha256'];nh,nhref=header_input(nr,attachment['notice_file'])
        item={'period':period,'notice_url':attachment['notice_url'],'PDF_URL':attachment['PDF_URL'],'notice_body':notice.read_text(encoding='utf-8-sig'),'notice_ref':ref(notice),'notice_headers':nh,'notice_header_ref':nhref,
          'catalog_date':notice_map[period]['catalog_date'],'original':attachment['complete_original'],'core':core_map[period]}
        if item['original'] is not None:
            original=item['original'];pr=Path(original['source_root']);pdf=rb.member(pr,original['file']);assert file_hash(pdf)==original['sha256'] and pdf.stat().st_size==original['bytes'] and original==core_map[period]['original']
            ph,phref=header_input(pr,original['file']);item.update(metadata=core_map[period]['metadata'],PDF_headers=ph,PDF_header_ref=phref)
        inputs.append(item);heartbeat()
    write_json(OUT/'clock-inputs.json',{'records':inputs,'complete':True,'new_requests':0});records=[clock_record(item) for item in inputs];write_json(OUT/'clock-inventory.json',{'records':records,'complete':True,'source_ready_for_development':False})
    rows,vector,boundaries=daily_diagnostics(records,dates);write_json(OUT/'daily-clock-coverage.json',{'records':rows,'complete':True,'source_ready_for_development':False});write_json(OUT/'independent-vector-selection.json',vector);write_json(OUT/'actual-clock-boundaries.json',{'records':boundaries,'queries':len(boundaries),'all_loop_vector_choices_equal':True})
    flat=[{k:(json.dumps(v,ensure_ascii=False,sort_keys=True) if isinstance(v,(dict,list)) else v) for k,v in r.items()} for r in rows]
    with (OUT/'daily-clock-coverage.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
    metrics={'periods':len(records),'originals':sum(r['original'] is not None for r in records),'announcement_clocks':sum(r['announcement_at'] is not None for r in records),'PDF_clock_bounds':sum(r['pdf_clock_bound'] is not None for r in records),
      'notice_version_clock_bounds':sum(r['notice_version_clock_bound'] is not None for r in records),'clock_error_records':sum(bool(r['clock_errors']) for r in records),'formation_days':len(rows),'current_status':dict(Counter(r['current_status'] for r in rows)),
      'current_report_readable_days':sum(r['current_report_readable_under_clock_envelope'] for r in rows),'nearest_retained_present_days':sum(r['nearest_retained_period'] is not None for r in rows),'nearest_is_latest_days':sum(r['nearest_is_latest_announced'] for r in rows),
      'current_notice_version_within_cutoff_days':sum(r['current_notice_version_within_cutoff'] for r in rows),'maximum_retained_age_days':max((r['nearest_retained_age_days'] for r in rows if r['nearest_retained_age_days'] is not None),default=None),
      'actual_clock_boundary_queries':len(boundaries),'network_calls':0,'new_OCR_calls':0,'new_accounts':0}
    write_json(OUT/'clock-diagnostics.json',{'metrics':metrics,'clock_errors':[{'period':r['period'],'errors':r['clock_errors']} for r in records if r['clock_errors']],
      'boundary':'Observed-clock envelopes and exact missing current-report inputs; no automatic old-week substitution, source qualification, historical-first-vintage proof or candidate design.'});write_json(OUT/'NAS-readback.json',{'references':rb.references,'objects':rb.verified});print(json.dumps(metrics),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed'] and read_json(OUT/'daily-clock-coverage.json')['complete']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-influenza-clock-replay.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
