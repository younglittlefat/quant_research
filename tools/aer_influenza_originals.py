"""Source118: four bounded full requests after observed duplicate-header failure."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import time

from aer_influenza_source import OUT as SOURCE116, HISTORY, CURL, allowed
from aer_influenza_transport import OUT as SOURCE117
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-influenza-originals-v1';PREP=ROOT/'artifacts/aer-influenza-originals-preparation-v1'
TEST=ROOT/'artifacts/aer-influenza-originals-tests-v1'
TRIAL='AER-INFLUENZA-ORIGINALS-118';DIRECTION='original-influenza-surveillance-full-request-reopening'
BEFORE='1350f042ee4d7ad90e97a4b5c0bdeca1a5911b654efe36e85c28b4496884f7e0'
CAP=56*1024**2;RAW_CAP=24*1024**2;RESPONSE_CAP=8*1024**2
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-originals.md',ROOT/'tools/aer_influenza_originals_inspect.py',
      ROOT/'tests/test_influenza_originals.py',ROOT/'tools/aer_influenza_source.py',ROOT/'tools/aer_influenza_transport.py',ROOT/'tools/aer_semiconductor_source.py']


def parse_headers(raw):
    blocks=re.split(r'\r?\n\r?\n',raw.decode('iso-8859-1'))
    lines=[b for b in blocks if b.startswith('HTTP/')][-1].splitlines()
    fields={}
    for line in lines[1:]:
        key,value=line.split(':',1);fields.setdefault(key.lower().strip(),[]).append(value.strip())
    return {'status':int(lines[0].split()[1]),'fields':fields}


def validate_full(h, raw, expected, prefix):
    assert h['status']==200;f=h['fields']
    assert len(f.get('content-length',[]))==len(f.get('content-type',[]))==1
    assert int(f['content-length'][0])==len(raw)==expected
    assert f['content-type'][0].split(';')[0].strip().lower()=='application/pdf'
    assert f.get('content-encoding',['identity'])==['identity']
    for key in ['etag','last-modified']: assert len(f.get(key,[]))<=1
    assert raw.startswith(b'%PDF-') and b'%%EOF' in raw[-2048:] and raw[:len(prefix)]==prefix


def start():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state));h=ledger.handoff(compact=True)
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==117 and state['used']['attempts']==old['budget']['attempts']==116
    assert old['plan_allocation']=={'engineering':97,'research':20}
    for k,v in {'seconds':1800,'data_calls':4,'storage_bytes':CAP}.items():assert h['budget_remaining'][k]>=v
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    verified=[]
    for parent,trial in [(SOURCE116,'AER-INFLUENZA-SOURCE-116'),(SOURCE117,'AER-INFLUENZA-TRANSPORT-117')]:
        bundle=state['trials'][trial]['outcome']['evidence_refs'][0];manifest=read_json(store.resolve(bundle['sha256']))['files']
        for name,obj in manifest.items():assert (parent/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
        verified.append({'bundle':bundle,'members':len(manifest)})
    oldplan=read_json(SOURCE117/'plan.json');seeds=oldplan['source_contract']['seeds'][1:]
    assert len(seeds)==4 and sum(r['total'] for r in seeds)==18238703
    assert [r['url'] for r in seeds]==read_json(SOURCE117/'capture.json')['unattempted_urls']
    assert all(allowed(r['url']) for r in seeds)
    # Check corrected content semantics against both actual117 responses before any mutation.
    full=(SOURCE117/'raw/001/response.body').read_bytes();prefix=(SOURCE116/oldplan['source_contract']['seeds'][0]['file']).read_bytes()
    validate_full(parse_headers((SOURCE117/'raw/001/headers.txt').read_bytes()),full,2072477,prefix)
    assert read_json(SOURCE117/'supplemental/content-review.json')['source_internal_conflict']['table_south_type_A']==1
    test=read_json(TEST/'receipt.json');assert test['returncode']==0 and test['passed']==3
    for name,sha in test['code_hashes'].items():assert file_hash(ROOT/name)==sha
    history=ref(HISTORY/'artifact_bundle.json');hm=read_json(store.resolve(history['sha256']))['files']
    application=read_json(store.resolve(hm['history-application.json']['sha256']))
    source114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0]
    sm=read_json(store.resolve(source114['sha256']))['files'];market=read_json(store.resolve(sm['market-input-check.json']['sha256']))
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    code_refs={p.name:ref(p) for p in CODE};mandate=deepcopy(old)
    mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1
    mandate['requirements_ref']=ref(CODE[1]);PREP.mkdir()
    write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'test':test,'NAS_readback':verified,'source114':source114,'market':market,
        'history_ref':history,'history_application':application,'actual117_full_response_passed':True,
        'previous_goal_turn':'progress: one complete original and source-internal contradiction archived, commitd4ad999',
        'dependencies_checked_before_revision':True,'budget_delta':{'trials':1,'attempts':1},'resource_ceilings_unchanged':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'test-evidence');preparation=store.freeze_tree(PREP)
    memory=state['trials']['AER-INFLUENZA-TRANSPORT-117']['memory_application']+' Source117 non-content duplicate-header failure and southallB758 versus tableA1/B757 remain; source only.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':1800.,'data_calls':4,'storage_bytes':CAP},
        'expected':'Four remaining known original PDFs can complete under fixed80s requests with correct duplicate-header handling, exposing actual definitions and clocks.',
        'falsifier':'Transport or content identity failure prevents acceptance; sample completeness does not establish complete daily source qualification.',
        'diagnostic_question':'Can the four frozen remaining originals be recovered and their original tables and clocks independently read?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),
        'data_refs':[r['bundle'] for r in verified]+[preparation,history,source114,mandate['requirements_ref']],
        'source_contract':{'seeds':seeds,'code_refs':code_refs,'max_calls':4,'timeout':80,'raw_cap':RAW_CAP,'response_cap':RESPONSE_CAP,
            'retries':0,'candidate_designed':False,'source_ready_for_development':False}}
    ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Known source117 complete response and duplicate-header error support one bounded four-original recovery plan/attempt; all resource ceilings, old debit and science unchanged.'})
    after=ledger.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions']['original-influenza-surveillance-source']
    direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Explicit source116/117 recovery, no independent economic mechanism.',
        first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Actual complete117 response proves transfer path; frozen header parser rejected repeated non-content fields. Four known original URLs remain untouched by117.','evidence_refs':[verified[1]['bundle'],preparation]})
    ledger.direction(direction);ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Four fixed80s full requests, then original-page inspection.'})
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-influenza-originals',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP,OUT/'provenance/preparation');print(json.dumps({'trial':TRIAL,'calls_cap':4,'seconds_per_request':80}),flush=True)


def capture():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256'];rows=[];total=0
    for seed in plan['source_contract']['seeds']:
        directory=OUT/'raw'/f'{len(rows):03}';directory.mkdir(parents=True);body=directory/'response.body';began=time.perf_counter()
        cap=min(RESPONSE_CAP,RAW_CAP-total);assert cap>=seed['total']
        row={'url':seed['url'],'parent':seed['parent'],'kind':'pdf','source116_prefix_sha256':seed['sha256'],'expected_bytes':seed['total'],
            'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10',
            '--max-time','80','--max-redirs','0','--max-filesize',str(cap),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity',
            '--dump-header',str(directory/'headers.txt'),'--output',str(body),'--write-out','%{json}',seed['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=85)
            (directory/'curl-stdout.json').write_bytes(p.stdout);(directory/'curl-stderr.txt').write_bytes(p.stderr)
            metrics=json.loads(p.stdout.decode('utf-8'));row.update(returncode=p.returncode,http_status=metrics['http_code'],redirects=metrics['num_redirects'])
            if (directory/'headers.txt').exists():row['headers']=parse_headers((directory/'headers.txt').read_bytes())
            raw=body.read_bytes() if body.exists() else b''
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0
            validate_full(row['headers'],raw,seed['total'],(SOURCE116/seed['file']).read_bytes())
            row.update(status='received',format='pdf',source116_prefix_equal=True)
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):
                (directory/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(directory/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        raw=body.read_bytes() if body.exists() else b'';total+=len(raw)
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=len(raw))
        row['seconds']=time.perf_counter()-began;rows.append(row)
        write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':total,'complete':len(rows)==4})
        print(json.dumps({k:row.get(k) for k in ['status','http_status','bytes','seconds','error_type']}),flush=True)


def finish():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    bundle=store.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=1800 and usage['storage_bytes']<=CAP and usage['data_calls']<=4
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-originals.json';write_json(path,report);obj=store.stage_object(path);store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','finish'])
    {'start':start,'capture':capture,'finish':finish}[p.parse_args().action]()
