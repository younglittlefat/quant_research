"""Source121: complete observed PDF files and explicit original-version boundaries."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import re
import shutil
import subprocess
import time

import pandas as pd
from aer_influenza_announcements import OUT as SOURCE120, SOURCE119, ROOT, HISTORY, TARGET, CURL, announcement
from aer_influenza_originals import parse_headers
from aer_influenza_source import allowed
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-period-originals-v1';PREP=ROOT/'artifacts/aer-influenza-period-originals-preparation-v1';TEST=ROOT/'artifacts/aer-influenza-period-originals-tests-v1'
TRIAL='AER-INFLUENZA-PERIOD-ORIGINALS-121';DIRECTION='original-influenza-surveillance-period-originals-reopening'
BEFORE='a0590b5efe86b777eeea94222cc7edd2630b60a0a7b42c2ed5d3581351b796c6'
CAP=3*1024**3;SECONDS=14400;MAX_CALLS=263;PDF_CAP=8*1024**2;HTML_CAP=256*1024
BUNDLED=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe')
POPPLER=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')
SENTINELS=['2021-W27','2025-W21','2024-W01','2024-W37']
CODE=[Path(__file__),ROOT/'tools/aer_influenza_period_originals_read.py',ROOT/'docs/adaptive-etf-influenza-period-originals.md',ROOT/'tests/test_influenza_period_originals.py',
    ROOT/'tools/aer_influenza_announcements.py',ROOT/'tools/aer_influenza_catalog.py',ROOT/'tools/aer_influenza_catalog_inspect.py',
    ROOT/'tools/aer_influenza_originals.py',ROOT/'tools/aer_influenza_transport.py',ROOT/'tools/aer_influenza_source.py',ROOT/'tools/aer_semiconductor_source.py']


def complete_transfer(body,headers):
    fields=headers['fields'];length=fields.get('content-length',[])
    return bool(body.startswith(b'%PDF-') and b'%%EOF' in body[-2048:] and len(length)==1 and length[0].isdigit()
        and int(length[0])==len(body) and fields.get('content-encoding',['identity'])==['identity'])


def notice_attachment(url,raw,expected):
    parsed=announcement(url,raw,expected)
    if not(parsed['title_matches_catalog'] and parsed['unique_PDF_URL'] and parsed['unique_publication_date']):return None,parsed
    link=parsed['PDF_links'][0]
    if link['anchor_periods']!=[expected]:return None,parsed
    return link,parsed


def transport_gate(rows):
    return len(rows)==4 and sum(r['status']=='received' for r in rows)>=3


def heartbeat():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);e=read_json(OUT/'execution.json');r=l.heartbeat(e['token'],lease_seconds=3600)
    p=OUT/'lease-heartbeats.json';rows=read_json(p) if p.exists() else []
    rows.append({'at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});write_json(p,rows)
    return r


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=deepcopy(l.mandate(state));h=l.handoff(compact=True)
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==120 and state['used']['attempts']==old['budget']['attempts']==119
    assert old['plan_allocation']=={'engineering':100,'research':20} and not OUT.exists() and not PREP.exists()
    assert h['budget_remaining']['data_calls']==0 and shutil.disk_usage(ROOT).free>CAP
    source=state['trials']['AER-INFLUENZA-ANNOUNCEMENTS-120']['outcome']['evidence_refs'][0];manifest=read_json(s.resolve(source['sha256']))['files']
    inventory=read_json(s.resolve(manifest['attachment-inventory.json']['sha256']));content=read_json(s.resolve(manifest['content-review.json']['sha256']))
    assert (SOURCE120/'attachment-inventory.json').read_bytes()==s.resolve(manifest['attachment-inventory.json']['sha256']).read_bytes()
    entries=inventory['records'];assert len(entries)==265
    maps={SOURCE120.name:manifest};selected=[];pdfs=[];notices=[];complete=[];clocks={r['period']:r for r in content['clock_rows']}
    for e in entries:
        if e['complete_original']:
            o=e['complete_original'];root=Path(o['source_root']);m=read_json(s.resolve(ref(root/'artifact_bundle.json')['sha256']))['files'];raw=s.resolve(m[o['file']]['sha256']).read_bytes()
            assert raw==(root/o['file']).read_bytes() and file_hash(root/o['file'])==o['sha256'];complete.append(e);continue
        if e['PDF_URL'] is None:notices.append({'kind':'notice','period':e['period'],'url':e['notice_url']});continue
        root=Path(e['notice_source_root'])
        if root.name not in maps:maps[root.name]=read_json(s.resolve(ref(root/'artifact_bundle.json')['sha256']))['files']
        obj=maps[root.name][e['notice_file']];raw=s.resolve(obj['sha256']).read_bytes();assert raw==(root/e['notice_file']).read_bytes() and obj['sha256']==e['notice_sha256']
        link,parsed=notice_attachment(e['notice_url'],raw,e['period']);assert link and link['url']==e['PDF_URL']
        parent={'url':e['notice_url'],'source_root':str(root),'file':e['notice_file'],'sha256':obj['sha256']};selected.append({'period':e['period'],'parent':parent,'object_ref':obj})
        pdfs.append({'kind':'pdf','period':e['period'],'url':e['PDF_URL'],'parent':parent,'anchor':e['PDF_anchor'],
            'date_token_group':clocks[e['period']]['PDF_URL_date_token']=='2026-01-23'})
    assert len(pdfs)==259 and len(notices)==2 and len(complete)==4 and len({r['url'] for r in pdfs})==259
    assert all(allowed(r['url']) for r in pdfs+notices) and set(SENTINELS)<={r['period'] for r in pdfs}
    pdfs.sort(key=lambda r:(0 if r['period'] in SENTINELS else 1 if r['date_token_group'] else 2,r['period']))
    sr114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0];m114=read_json(s.resolve(sr114['sha256']))['files']
    market=read_json(s.resolve(m114['market-input-check.json']['sha256']));dates=pd.read_parquet(s.resolve(m114[TARGET]['sha256']))['formation_date'].astype(str).tolist()
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    assert len(dates)==1222 and dates[0]=='2021-07-01' and dates[-1]=='2026-07-16'
    history=ref(HISTORY/'artifact_bundle.json');mh=read_json(s.resolve(history['sha256']))['files'];application=read_json(s.resolve(mh['history-application.json']['sha256']))
    test=read_json(TEST/'receipt.json');assert test['returncode']==0 and test['passed']==4
    for name,sha in test['code_hashes'].items():assert file_hash(ROOT/name)==sha
    runtime=read_json(TEST/'runtime.json');assert runtime['pypdf_pages']==runtime['pdfplumber_pages']==21 and runtime['old_PDF_sha256']=='b663d224425a498c3905828faa27a061ec47e1d84014d3afbdec6a5f16f0f284'
    assert BUNDLED.is_file() and POPPLER.is_file() and file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    code_refs={p.name:ref(p) for p in CODE};mandate=deepcopy(old)
    for k,v in {'trials':1,'attempts':1,'seconds':SECONDS,'data_calls':MAX_CALLS,'storage_bytes':CAP}.items():mandate['budget'][k]+=v
    mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2]);PREP.mkdir()
    write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'test':test,'runtime':runtime,'runtime_refs':{'python':ref(BUNDLED),'poppler':ref(POPPLER)},
        'source120':source,'inventory_ref':manifest['attachment-inventory.json'],'selected_actual_notice_refs':selected,'complete_originals':complete,
        'source114':sr114,'market_ref':m114['market-input-check.json'],'market':market,'target_ref':m114[TARGET],'formation_dates':dates,
        'history_ref':history,'history_application':application,'previous_goal_turn':'progress: source120 recovered258notices/263identities and259missingPDFlinks, retained2failures and106late-date-token routes; commitef8ef3a',
        'dependencies_checked_before_revision':True,'disk_free':shutil.disk_usage(ROOT).free})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'test-evidence');preparation=s.freeze_tree(PREP)
    memory=state['trials']['AER-INFLUENZA-ANNOUNCEMENTS-120']['memory_application']+' Allsource120versions andcutoff discrepancies stand. FullPDFbytes arenot weeklyfield/first-vintage/economicqualification.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},'expected':'Obtain theexact missingoriginals andtheiractualmetadata/text tocheck periodidentities, overviewerrors andlatefilename tokens beforefulldailyinput design.',
        'falsifier':'Failed transfer/parse, missingidentity, incompatibleversions, unresolvedpublicclocks orfieldcoverage blocksfullsourcequalification.',
        'diagnostic_question':'Which completeoriginals andactualpublication/production evidence support the265report inventory?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,sr114,history,preparation,mandate['requirements_ref']],
        'source_contract':{'pdf_seeds':pdfs,'notice_seeds':notices,'complete_originals':complete,'sentinel_periods':SENTINELS,'min_sentinel_successes':3,
            'code_refs':code_refs,'max_calls':MAX_CALLS,'workers':4,'PDF_timeout':90,'PDF_process_timeout':95,'HTML_timeout':30,
            'PDF_cap':PDF_CAP,'HTML_cap':HTML_CAP,'parse_process_timeout':65,'retries':0,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source120 provides259exactmissingPDFURLs and2failednotices. Add1engineeringplan/attempt,263requests,14400seconds and3GiB for bounded fullperiodoriginals/text andversion evidence. Olddebits/exposure/science unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Explicit same-source fullperiod original-file reopening, no independent economicdirection.',first_falsifier=plan['falsifier'],
        priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Source120 actualnotice contents establishPDF URLs, twooverview discrepancies and106late-date-token files.','evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read2failednoticeURLs once,check4sentineloriginals,thenbounded remainingexactPDFs andmetadata.'})
    l.plan(plan);token=l.claim(TRIAL,owner='primary-agent-influenza-period-originals',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'known_PDFs':259,'notice_calls':2,'max_calls':MAX_CALLS,'lease_seconds':3600}),flush=True)


def capture():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists() and file_hash(__file__)==plan['diagnostic_code_ref']['sha256']
    rows={};last_heartbeat=time.monotonic();notices=[]
    def fetch(pair):
        i,item=pair;directory=OUT/'raw'/f'{i:03}';directory.mkdir(parents=True);body=directory/'response.body';started=time.perf_counter();ispdf=item['kind']=='pdf'
        row={**item,'ordinal':i,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time',str(90 if ispdf else 30),'--max-redirs','0',
            '--max-filesize',str(PDF_CAP if ispdf else HTML_CAP),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity','--dump-header',str(directory/'headers.txt'),
            '--output',str(body),'--write-out','%{json}',item['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=95 if ispdf else 35);(directory/'curl-stdout.json').write_bytes(p.stdout);(directory/'curl-stderr.txt').write_bytes(p.stderr)
            m=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=m['http_code'],redirects=m['num_redirects'],curl_error=m.get('errormsg'))
            if (directory/'headers.txt').exists() and (directory/'headers.txt').stat().st_size:row['headers']=parse_headers((directory/'headers.txt').read_bytes())
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0;raw=body.read_bytes()
            assert len(raw)<=(PDF_CAP if ispdf else HTML_CAP)
            if ispdf:assert complete_transfer(raw,row['headers'])
            else:assert raw and (b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower())
            row.update(status='received',format='pdf' if ispdf else 'html')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(directory/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(directory/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        row['seconds']=time.perf_counter()-started;return row
    def batch(items,phase):
        nonlocal last_heartbeat
        offset=len(rows);assert offset+len(items)<=MAX_CALLS
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures=[pool.submit(fetch,(offset+i,item)) for i,item in enumerate(items)]
            for future in as_completed(futures):
                row=future.result();rows[row['ordinal']]=row;ordered=[rows[i] for i in sorted(rows)]
                write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':False,'phase':phase})
                if time.monotonic()-last_heartbeat>300:heartbeat();last_heartbeat=time.monotonic()
                if len(rows)%10==0 or phase!='remaining' or row['status']!='received':print(json.dumps({'phase':phase,'finished':len(rows),'period':row['period'],'status':row['status'],'bytes':row.get('bytes'),'failed':sum(r['status']!='received' for r in ordered)}),flush=True)
        return [rows[i] for i in range(offset,offset+len(items))]
    extra=[];noticerows=batch(plan['source_contract']['notice_seeds'],'notices')
    for row in noticerows:
        entry={'source':row,'attachment':None}
        if row['status']=='received':
            link,parsed=notice_attachment(row['url'],(OUT/row['file']).read_bytes(),row['period']);entry.update(parsed=parsed,attachment=link)
            if link:extra.append({'kind':'pdf','period':row['period'],'url':link['url'],'anchor':link['text'],'date_token_group':'P020260123' in link['url'],
                'parent':{'url':row['url'],'source_root':str(OUT),'file':row['file'],'sha256':row['sha256']}})
        notices.append(entry)
    write_json(OUT/'notice-read.json',{'records':notices})
    pdfs=plan['source_contract']['pdf_seeds']+extra;assert len({r['url'] for r in pdfs})==len(pdfs)
    complete_urls={r['PDF_URL'] for r in plan['source_contract']['complete_originals']};assert not complete_urls.intersection(r['url'] for r in pdfs)
    sentinels=[next(r for r in pdfs if r['period']==p) for p in SENTINELS];sentinel_rows=batch(sentinels,'sentinels');passed=transport_gate(sentinel_rows)
    remaining=[r for r in pdfs if r['period'] not in SENTINELS];remaining.sort(key=lambda r:(not r['date_token_group'],r['period']))
    if passed:batch(remaining,'remaining')
    ordered=[rows[i] for i in sorted(rows)]
    write_json(OUT/'capture.json',{'sources':ordered,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in ordered),'complete':True,'phase':'terminal',
        'sentinel_gate_passed':passed,'intended_PDF_queue':pdfs,'unrequested_PDFs':[] if passed else remaining,
        'stop_reason':None if passed else 'Fewerthan3of4fixedsentinels transferredcompletely; stopremainingnetworkqueuewithoutretry.'})
    print(json.dumps({'complete':True,'calls':len(rows),'gate_passed':passed,'successful_PDFs':sum(r['kind']=='pdf' and r['status']=='received' for r in ordered),'unrequested':0 if passed else len(remaining)}),flush=True)


def read():
    assert read_json(OUT/'capture.json')['complete'] and not (OUT/'pdf-read.json').exists();heartbeat();last=time.monotonic();results=[]
    rows=[r for r in read_json(OUT/'capture.json')['sources'] if r['kind']=='pdf' and r['status']=='received']
    def worker(row):
        destination=OUT/'text'/f"{row['ordinal']:03}";destination.mkdir(parents=True)
        try:
            p=subprocess.run([str(BUNDLED),'-B',str(CODE[1]),str(OUT/row['file']),str(destination)],capture_output=True,timeout=65)
            (destination/'reader-stdout.txt').write_bytes(p.stdout);(destination/'reader-stderr.txt').write_bytes(p.stderr)
            assert p.returncode==0 and (destination/'result.json').exists();result=read_json(destination/'result.json')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(destination/'reader-stdout.txt').write_bytes(exc.stdout or b'');(destination/'reader-stderr.txt').write_bytes(exc.stderr or b'')
            result={'status':'unread','error_type':type(exc).__name__,'error':str(exc),'source_sha256':row['sha256']};write_json(destination/'result.json',result)
        return {'period':row['period'],'source':row,'result':result,'result_file':(destination/'result.json').relative_to(OUT).as_posix()}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(worker,r) for r in rows]
        for future in as_completed(futures):
            results.append(future.result());write_json(OUT/'pdf-read-progress.json',{'PDFs':results,'complete':False})
            if time.monotonic()-last>300:heartbeat();last=time.monotonic()
            if len(results)%10==0:print(json.dumps({'PDFs_processed':len(results),'unread':sum(r['result']['status']=='unread' for r in results)}),flush=True)
    results.sort(key=lambda r:r['period']);write_json(OUT/'pdf-read.json',{'PDFs':results,'complete':True,'candidate_designed':False})
    print(json.dumps({'PDFs':len(results),'read':sum(r['result']['status']=='read' for r in results),'pages':sum(r['result'].get('pages',0) for r in results)}),flush=True)


def render():
    heartbeat();records=read_json(OUT/'pdf-read.json')['PDFs'];rendered=[]
    for period in SENTINELS:
        matches=[r for r in records if r['period']==period and r['result'].get('pages')]
        if not matches:continue
        r=matches[0];pages=r['result']['pages'];selected=sorted(set(list(range(1,min(4,pages)+1))+[pages]))
        for page in selected:
            dest=OUT/'pages'/f'{period}-{page:02}';dest.parent.mkdir(exist_ok=True)
            p=subprocess.run([str(POPPLER),'-f',str(page),'-l',str(page),'-scale-to','1500','-png','-singlefile',str(OUT/r['source']['file']),str(dest)],capture_output=True,timeout=60)
            (dest.with_suffix('.stdout.txt')).write_bytes(p.stdout);(dest.with_suffix('.stderr.txt')).write_bytes(p.stderr)
            entry={'period':period,'page':page,'source_sha256':r['source']['sha256'],'returncode':p.returncode}
            if dest.with_suffix('.png').exists():entry.update(file=dest.with_suffix('.png').relative_to(OUT).as_posix(),sha256=file_hash(dest.with_suffix('.png')))
            rendered.append(entry);write_json(OUT/'rendered-pages.json',{'pages':rendered,'visual_inspection_completed':False})
    print(json.dumps({'rendered_pages':len(rendered)}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    heartbeat();bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP and usage['data_calls']<=MAX_CALLS
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-period-originals.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','read','render','heartbeat','finish'])
    result={'start':start,'capture':capture,'read':read,'render':render,'heartbeat':heartbeat,'finish':finish}[p.parse_args().action]()
    if p.parse_args().action=='heartbeat':print('Lease renewed for3600seconds',flush=True)
