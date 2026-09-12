"""Source116: bounded original influenza surveillance inspection, no strategy."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import argparse
import json
import re
import shutil
import subprocess
import time

from aer_semiconductor_source import Links
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
HISTORY=ROOT/'artifacts/aer-history-v45'
PREP=ROOT/'artifacts/aer-influenza-source-preparation-v1'
OUT=ROOT/'artifacts/aer-influenza-source-v1'
TRIAL='AER-INFLUENZA-SOURCE-116'; DIRECTION='original-influenza-surveillance-source'
CURL=Path('C:/Windows/System32/curl.exe')
PREFIX='https://ivdc.chinacdc.cn/cnic/zyzx/lgzb/'
CAP=160*1024**2; MAX_CALLS=16; RAW_CAP=24*1024**2; RESPONSE_CAP=8*1024**2
CODE=[Path(__file__),ROOT/'tools/aer_influenza_inspect.py',ROOT/'docs/adaptive-etf-influenza-source.md',
      ROOT/'tests/test_influenza_source.py',ROOT/'tools/aer_semiconductor_source.py']


def allowed(url):
    p=urlsplit(url)
    return (p.scheme=='https' and p.hostname=='ivdc.chinacdc.cn' and p.port in [None,443]
        and not p.username and not p.password and p.path.startswith('/cnic/zyzx/lgzb/') and not p.fragment)


def select_links(url, raw, kind):
    parser=Links(); parser.feed(raw.decode('utf-8-sig'))
    links=[{**r,'url':urljoin(url,r['href'])} for r in parser.links if r['tag']=='a']; selected=[]
    for r in links:
        target=r['url']; path=urlsplit(target).path.lower()
        if not allowed(target): continue
        if kind=='catalog':
            match=re.fullmatch(r'\s*(20\d{2})\s*第\s*(\d{1,2})\s*周\s*',r['text'])
            if match and path.endswith(('.htm','.html')):
                period=tuple(map(int,match.groups()))
                if (2021,1)<=period<=(2026,28):
                    selected.append({'url':target,'kind':'report','period':list(period),'anchor_text':r['text']})
        elif kind=='report' and path.endswith('.pdf'):
            selected.append({'url':target,'kind':'pdf','anchor_text':r['text']})
    if kind=='catalog': selected=sorted(selected,key=lambda r:(r['period'],r['url']))[:1]
    # Original report may contain more than one PDF; keep observed alternatives within global cap.
    unique={r['url']:r for r in selected}
    return links,list(unique.values())


def start():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state)); handoff=ledger.handoff(compact=True)
    assert before==read_json(HISTORY/'source-before-state.json')
    assert state['lease'] is None and not handoff['pending_trials'] and handoff['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==115 and state['used']['attempts']==old['budget']['attempts']==114
    assert old['plan_allocation']=={'engineering':95,'research':20}
    assert handoff['budget_remaining']['seconds']>=2400 and handoff['budget_remaining']['data_calls']>=MAX_CALLS
    assert handoff['budget_remaining']['storage_bytes']+128*1024**2>=CAP
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    history=ref(HISTORY/'artifact_bundle.json'); hm=read_json(store.resolve(history['sha256']))['files']
    for name,obj in hm.items(): assert (HISTORY/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    application=read_json(HISTORY/'history-application.json'); discovery=read_json(HISTORY/'web-discovery.json')
    seeds=[{**r,'parent':None} for r in discovery['pages']]
    assert len(seeds)==6 and all(allowed(r['url']) for r in seeds)
    testdir=ROOT/'artifacts/aer-influenza-source-tests-v1'; test=read_json(testdir/'receipt.json')
    assert test['returncode']==0 and test['passed']==2
    for name,sha in test['code_hashes'].items(): assert file_hash(ROOT/name)==sha
    code_refs={p.name:ref(p) for p in CODE}
    source114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0]
    sm=read_json(store.resolve(source114['sha256']))['files']; market=read_json(store.resolve(sm['market-input-check.json']['sha256']))
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')==read_json(HISTORY/'code-before.json')['evaluator_sha256']
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1
    mandate['budget']['storage_bytes']+=128*1024**2; mandate['plan_allocation']['engineering']+=1
    mandate['requirements_ref']=ref(CODE[2])
    a=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: a[key]=old[key]
    assert a==old and mandate['budget']['seconds']==old['budget']['seconds'] and mandate['budget']['data_calls']==old['budget']['data_calls']
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'source114-market-readback.json',{'bundle':source114,'member':sm['market-input-check.json'],'market':market})
    write_json(PREP/'preflight.json',{'all_dependencies_read_before_revision':True,'code_refs':code_refs,'test':test,
        'curl_sha256':file_hash(CURL),'budget_delta':{'trials':1,'attempts':1,'storage_bytes':128*1024**2}})
    for path in CODE: shutil.copyfile(path,PREP/path.name)
    shutil.copytree(testdir,PREP/'test-evidence'); preparation=store.freeze_tree(PREP)
    memory=application['memory_application']+' '+application['current_counterevidence']+' '+' '.join(application['limits'])
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'A bounded set of real influenza originals clarifies denominators, source clocks, version shifts and full-history routes before any economicformula.',
        'falsifier':'Failed transport, absent originals, ambiguous denominators/clocks or incomplete history prevents readiness; no clinicalrate-to-revenue assumption.',
        'resources':{'seconds':2400.,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'diagnostic_question':'Which original weekly influenza surveillance fields and dated complete-history routes actually exist?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[history,preparation,mandate['requirements_ref'],source114],
        'source_contract':{'seeds':seeds,'max_calls':MAX_CALLS,'response_bytes':RESPONSE_CAP,'total_raw_bytes':RAW_CAP,
            'follow_rules':'Six observed seeds; eachcatalog oldest2021w1..2026w28report; report directlylinked samehost/PREFIXpdf; no guessedpaths, retries orredirects.',
            'candidate_designed':False,'source_ready_for_development':False,'code_refs':code_refs}}
    ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'After history-v45 exactoldPMI/forecastdefinitions and observedofficialfluarchive, add one engineeringplan/attempt and128MiB for measured74.7MBhistory pluspreparation/originals under160MiB cap. No time/requestceilings raised; alloldfailure/usage/exposure/science preserved.'})
    after=ledger.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']: assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'国家流感监测原周报字段、分母、时点与完整历史来源检查',
        'difference':'Aggregate sentinel surveillance source, distinct from oldcompanyforecast explanations or PMI defensive allocations; no economiccandidate.',
        'scope':{'assets':['512010.SH','512170.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],
        'memory_query':'influenza','memory_application':memory,'history_refs':plan['data_refs']})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Bounded source-only clinical aggregate original/clock review before A211.',
        'next_action':'Capture six observed seeds and only predefined direct links, then read original PDF text/metadata/pages.'})
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-influenza-source',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json',plan); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    shutil.copytree(HISTORY,OUT/'provenance/history'); shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'max_calls':MAX_CALLS,'source_only':True}),flush=True)


def capture():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256']
    queue=deepcopy(plan['source_contract']['seeds']); seen=set(); rows=[]; total=0
    while queue and len(rows)<MAX_CALLS and total<RAW_CAP:
        item=queue.pop(0); url=item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); directory=OUT/'raw'/f'{len(rows):03}'; directory.mkdir(parents=True)
        body=directory/'response.body'; cap=min(RESPONSE_CAP,RAW_CAP-total); started=time.perf_counter()
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10',
            '--max-time','20','--max-redirs','0','--max-filesize',str(cap),'--user-agent','Mozilla/5.0','--output',str(body),'--write-out','%{json}',url]
        try:
            process=subprocess.run(args,capture_output=True,timeout=25)
            (directory/'curl-stdout.json').write_bytes(process.stdout); (directory/'curl-stderr.txt').write_bytes(process.stderr)
            metrics=json.loads(process.stdout.decode('utf-8'))
            row.update(returncode=process.returncode,http_status=metrics.get('http_code'),redirects=metrics.get('num_redirects'),
                redirect_url=metrics.get('redirect_url'),content_type=metrics.get('content_type'),normal_TLS_verification=True)
            raw=body.read_bytes() if body.exists() else b''; total+=len(raw)
            if body.exists(): row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=len(raw))
            assert process.returncode==0 and row['redirects']==0 and row['http_status']==200 and 0<len(raw)<=cap
            if raw.startswith(b'%PDF-'):
                assert b'%%EOF' in raw[-2048:]; row['format']='pdf'
            else:
                assert b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower(); row['format']='html'
                links,selected=select_links(url,raw,item['kind']); write_json(directory/'links.json',{'links':links,'selected':selected})
                queue.extend({**r,'parent':{'url':url,'sha256':row['sha256']}} for r in selected)
            row['status']='received'
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':total,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','status','http_status','bytes','format','error_type']},ensure_ascii=False),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    plan=read_json(OUT/'plan.json'); review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for path in CODE: assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    bundle=store.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=2400 and usage['storage_bytes']<=CAP and usage['data_calls']<=MAX_CALLS
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'history_ref':ref(HISTORY/'artifact_bundle.json'),
        'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-source.json'; write_json(path,report); obj=store.stage_object(path)
    store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'evidence_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['start','capture','finish'])
    {'start':start,'capture':capture,'finish':finish}[p.parse_args().action]()
