"""Source122: an observed file-size envelope, precise failed URLs, unchanged PDF reader."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,time

import aer_influenza_period_originals as previous
from aer_influenza_period_originals import ROOT,OUT as SOURCE121,HISTORY,BUNDLED,POPPLER,CURL,complete_transfer,notice_attachment,parse_headers,allowed,ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-large-originals-v1';PREP=ROOT/'artifacts/aer-influenza-large-originals-preparation-v1'
RECOVERY=ROOT/'artifacts/aer-influenza-large-originals-preflight-recovery-v1'
TRIAL='AER-INFLUENZA-LARGE-ORIGINALS-122';DIRECTION='original-influenza-surveillance-size-envelope-reopening'
BEFORE='fb7e41bdcec71a6e7e56f60fc875dc8a02ba861a4ae4aee585f6c6a1eaafb9d0'
CAP=1024**3;SECONDS=5400;MAX_CALLS=47;PDF_CAP=12*1024**2;HTML_CAP=256*1024
SAMPLES=['2022-W27','2023-W10','2024-W04']
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-large-originals.md',*previous.CODE]


def bind_reader():
    previous.OUT=OUT
    # read/heartbeat use the explicitly rebound run directory, frozen CODE[1] and same lane.
    return previous


def heartbeat():return bind_reader().heartbeat()


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==121 and state['used']['attempts']==old['budget']['attempts']==120
    assert old['plan_allocation']=={'engineering':101,'research':20} and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP and shutil.disk_usage(ROOT).free>CAP
    source=state['trials']['AER-INFLUENZA-PERIOD-ORIGINALS-121']['outcome']['evidence_refs'][0]
    assert source['sha256']==ref(SOURCE121/'artifact_bundle.json')['sha256'];manifest=read_json(s.resolve(source['sha256']))['files'];maps={str(SOURCE121):manifest};verified=[]
    def member(root,name):
        if str(root) not in maps:maps[str(root)]=read_json(s.resolve(ref(root/'artifact_bundle.json')['sha256']))['files']
        obj=maps[str(root)][name];nas=s.resolve(obj['sha256']);assert file_hash(root/name)==obj['sha256'] and nas.stat().st_size==(root/name).stat().st_size
        verified.append({'root':str(root),'file':name,'object_ref':obj});return root/name
    inventory=read_json(member(SOURCE121,'attachment-inventory.json'))['records'];content=read_json(member(SOURCE121,'period-content-review.json'));old_capture=read_json(member(SOURCE121,'capture.json'))
    assert len(inventory)==265 and content['metrics']['complete_PDFs_in_inventory']==219
    catalog_root=ROOT/'artifacts/aer-influenza-catalog-v1';catalog=read_json(member(catalog_root,'report-inventory.json'))['reports']
    assert [r['period'] for r in catalog]==[r['period'] for r in inventory]
    issues={r['period']:653+i for i,r in enumerate(catalog)}
    assert all(r.get('expected_issue',issues[r['period']])==issues[r['period']] for r in inventory)
    projection_gaps=[{'period':r['period'],'prior_notice_status':r['notice_status'],'expected_issue_absent':'expected_issue' not in r,
        'expected_issue_from_source119_position':issues[r['period']],'current_notice_sha256':r['notice_sha256']} for r in inventory if 'expected_issue' not in r]
    seeds=[];notice=None;preserved=[]
    for entry in inventory:
        original=entry['complete_original']
        if original:
            path=member(Path(original['source_root']),original['file']);assert file_hash(path)==original['sha256'];preserved.append(entry['period'])
            if len(preserved)%50==0:print(json.dumps({'old_originals_NAS_verified':len(preserved)}),flush=True)
            continue
        parent={'url':entry['notice_url'],'source_root':entry['notice_source_root'],'file':entry['notice_file'],'sha256':entry['notice_sha256']}
        raw=member(Path(parent['source_root']),parent['file']).read_bytes();link,parsed=notice_attachment(parent['url'],raw,entry['period'])
        assert link and link['url']==entry['PDF_URL'] and link['issue_numbers']==[issues[entry['period']]]
        failure=entry['source121_failure'];row=next(r for r in old_capture['sources'] if r['period']==entry['period'] and r['kind']=='pdf');assert row['url']==failure['url']==link['url']
        member(SOURCE121,f"raw/{row['ordinal']:03}/curl-stdout.json");member(SOURCE121,f"raw/{row['ordinal']:03}/headers.txt");member(SOURCE121,f"raw/{row['ordinal']:03}/curl-stderr.txt")
        if failure['returncode']==63:assert previous.PDF_CAP<int(failure['declared_content_lengths'][0])<PDF_CAP
        elif failure['returncode']==56:assert failure['http_status']==0
        else:
            assert entry['period']=='2021-W50' and failure['http_status']==404;member(SOURCE121,row['file'])
            notice={'kind':'notice','period':entry['period'],'url':parent['url'],'prior_PDF_URL':link['url'],'expected_issue':679,'prior_parent':parent};continue
        seeds.append({'kind':'pdf','period':entry['period'],'url':link['url'],'anchor':link['text'],'expected_issue':issues[entry['period']],'parent':parent,'source121_failure':failure})
    assert len(preserved)==219 and len(seeds)==45 and notice is not None and sum(r['source121_failure']['returncode']==63 for r in seeds)==38
    seeds.sort(key=lambda r:r['period']);assert len({r['url'] for r in seeds})==45 and all(allowed(r['url']) for r in seeds+[notice])
    pf=read_json(member(SOURCE121,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    assert market==pf['market'] and market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    import pandas as pd
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222
    history=ref(HISTORY/'artifact_bundle.json');mh=read_json(s.resolve(history['sha256']))['files'];application=read_json(s.resolve(mh['history-application.json']['sha256']))
    for key,path in [('python',BUNDLED),('poppler',POPPLER)]:assert file_hash(path)==pf['runtime_refs'][key]['sha256']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    for path in previous.CODE:assert file_hash(path)==pf['code_refs'][path.name]['sha256']
    recovery=ref(RECOVERY/'artifact_bundle.json');mr=read_json(s.resolve(recovery['sha256']))['files']
    for name,obj in mr.items():assert (RECOVERY/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    code_refs={p.name:ref(p) for p in CODE};mandate=deepcopy(old)
    for k,v in {'trials':1,'attempts':1,'data_calls':MAX_CALLS}.items():mandate['budget'][k]+=v
    mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1]);PREP.mkdir()
    write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'actual_NAS_member_refs':verified,'source121_ref':source,'source121_inventory_ref':manifest['attachment-inventory.json'],
        'preserved_original_periods':preserved,'history_ref':history,'history_application':application,'source121_preflight_ref':manifest['provenance/preparation/preflight.json'],
        'market':market,'market_ref':pf['market_ref'],'target_ref':pf['target_ref'],'formation_dates':dates,'runtime_refs':pf['runtime_refs'],'code_refs':code_refs,
        'source121_tests':pf['test'],'preflight_recovery_ref':recovery,'source119_issue_expectations':issues,'legacy_projection_gaps':projection_gaps,
        'previous_goal_turn':'Progress: source121 recovered215completePDFs andidentified38actualsizecapfailures,7TLSfailures and1real404; commit8bdf1dc, no qualification or return claim.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(RECOVERY,PREP/'preflight-recovery')
    preparation=s.freeze_tree(PREP);memory=state['trials']['AER-INFLUENZA-PERIOD-ORIGINALS-121']['memory_application']+' Reopen only exact observed deficits with the actualdeclared size envelope; keep everyoldfailure andsource conflict.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Recover38knownlargeoriginals and7failedconnections usingactualsizeevidence; verifythe404parent withoutguessing orrepeatingitsunchangedattachment.',
        'falsifier':'ExactURLs stillfail, changedfileexceedsnewcap, parsingoridentity fails, orfullperiod/version/fieldqualification remainsunproved.',
        'diagnostic_question':'Which remainingoriginals can be recovered within the observed12MiB envelope, and does the404parent now supply a different authentic attachment?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,history,preparation,recovery,pf['market_ref'],pf['target_ref'],mandate['requirements_ref']],
        'source_contract':{'pdf_seeds':seeds,'notice_seed':notice,'preserved_original_periods':preserved,'code_refs':code_refs,'max_calls':MAX_CALLS,'workers':4,
            'PDF_cap':PDF_CAP,'PDF_timeout':150,'PDF_process_timeout':155,'HTML_cap':HTML_CAP,'HTML_timeout':30,'parse_process_timeout':65,
            'retries':0,'redirects':0,'fixed_samples':SAMPLES,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Actual38HTTPheaders require9.04..11.02MB; source1218MiB gate retained. Add1engineeringplan/attempt and47calls for45exactPDFs plus404parent andonlyachangeduniqueattachment; reuseexistingtime/storage. Science andolddebits unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same-source observedsize-envelope reopening, no neweconomicmechanism.',first_falsifier=plan['falsifier'],
        priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Fetch45exactremainingPDFs and404parent underfrozenbounds; preserve allfailures.'})
    l.plan(plan);token=l.claim(TRIAL,owner='primary-agent-influenza-large-originals',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'PDF_seeds':45,'max_calls':MAX_CALLS,'lease_seconds':3600}),flush=True)


def capture():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256'];rows={};last=time.monotonic()
    def fetch(pair):
        i,item=pair;dest=OUT/'raw'/f'{i:03}';dest.mkdir(parents=True);body=dest/'response.body';ispdf=item['kind']=='pdf';begun=time.perf_counter()
        row={**item,'ordinal':i,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time',str(150 if ispdf else 30),
            '--max-redirs','0','--max-filesize',str(PDF_CAP if ispdf else HTML_CAP),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity',
            '--dump-header',str(dest/'headers.txt'),'--output',str(body),'--write-out','%{json}',item['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=155 if ispdf else 35);(dest/'curl-stdout.json').write_bytes(p.stdout);(dest/'curl-stderr.txt').write_bytes(p.stderr)
            metrics=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=metrics['http_code'],redirects=metrics['num_redirects'],curl_error=metrics.get('errormsg'))
            if (dest/'headers.txt').stat().st_size:row['headers']=parse_headers((dest/'headers.txt').read_bytes())
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0;raw=body.read_bytes();assert len(raw)<=(PDF_CAP if ispdf else HTML_CAP)
            if ispdf:assert complete_transfer(raw,row['headers'])
            else:assert raw and (b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower())
            row.update(status='received',format='pdf' if ispdf else 'html')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(dest/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(dest/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        row['seconds']=time.perf_counter()-begun;return row
    def batch(items):
        nonlocal last
        offset=len(rows);assert offset+len(items)<=MAX_CALLS
        with ThreadPoolExecutor(max_workers=4) as pool:
            for future in as_completed([pool.submit(fetch,(offset+i,item)) for i,item in enumerate(items)]):
                row=future.result();rows[row['ordinal']]=row;ordered=[rows[i] for i in sorted(rows)]
                write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':False})
                if time.monotonic()-last>300:heartbeat();last=time.monotonic()
                if len(rows)%5==0 or row['status']!='received' or row['kind']=='notice':print(json.dumps({'finished':len(rows),'period':row['period'],'status':row['status'],'bytes':row.get('bytes'),'failed':sum(r['status']!='received' for r in ordered)}),flush=True)
        return [rows[i] for i in range(offset,offset+len(items))]
    seed=plan['source_contract']['notice_seed'];notice=batch([seed])[0];extra=[];notice_result={'source':notice,'attachment':None,'followed':False}
    if notice['status']=='received':
        link,parsed=notice_attachment(notice['url'],(OUT/notice['file']).read_bytes(),notice['period']);notice_result.update(attachment=link,parsed=parsed)
        if link and link['issue_numbers']==[679] and link['url']!=seed['prior_PDF_URL']:
            extra=[{'kind':'pdf','period':notice['period'],'url':link['url'],'anchor':link['text'],'parent':{'url':notice['url'],'source_root':str(OUT),'file':notice['file'],'sha256':notice['sha256']}}];notice_result['followed']=True
    write_json(OUT/'notice-read.json',notice_result);batch(plan['source_contract']['pdf_seeds']+extra)
    ordered=[rows[i] for i in sorted(rows)];write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':True,
        'unchanged_404_attachment_not_retried':not bool(extra),'candidate_designed':False})
    print(json.dumps({'complete':True,'calls':len(rows),'successful_PDFs':sum(r['kind']=='pdf' and r['status']=='received' for r in ordered),'followed_new_attachment':bool(extra)}),flush=True)


def read():bind_reader().read()


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    assert read_json(OUT/'capture.json')['complete'] and read_json(OUT/'pdf-read.json')['complete']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    heartbeat();bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP and usage['data_calls']<=MAX_CALLS
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-large-originals.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','read','heartbeat','finish']);action=p.parse_args().action
    {'start':start,'capture':capture,'read':read,'heartbeat':heartbeat,'finish':finish}[action]()
    if action=='heartbeat':print('Lease renewed for3600seconds',flush=True)
