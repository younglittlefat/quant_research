"""Source117: bounded byte-range recovery of five frozen incomplete PDFs."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import time

from aer_influenza_source import OUT as OLD, HISTORY, CURL, allowed
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-influenza-transport-v1'
PREP=ROOT/'artifacts/aer-influenza-transport-preparation-v1'
TEST=ROOT/'artifacts/aer-influenza-transport-tests-v1'
TRIAL='AER-INFLUENZA-TRANSPORT-117'; DIRECTION='original-influenza-surveillance-transport-reopening'
CAP=72*1024**2; RAW_CAP=24*1024**2; CHUNK=1024**2; OVERLAP=16384; MAX_CALLS=24
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-transport.md',ROOT/'tests/test_influenza_transport.py',
      ROOT/'tools/aer_influenza_inspect.py',ROOT/'tools/aer_influenza_source.py',ROOT/'tools/aer_semiconductor_source.py']
BEFORE='34818b2acf27a08abd5e485744954b56b2750632afde62ed3f3ffc436b22b4f4'


def headers(raw):
    blocks=re.split(r'\r?\n\r?\n',raw.decode('iso-8859-1'))
    block=[b for b in blocks if b.startswith('HTTP/')][-1]
    lines=block.splitlines(); result={':status':int(lines[0].split()[1])}
    for line in lines[1:]:
        key, value=line.split(':',1); key=key.lower().strip()
        assert key not in result, ('duplicate header',key)
        result[key]=value.strip()
    return result


def validate_range(h, raw, start, end, total, previous=None):
    assert h[':status']==206
    assert h.get('content-range')==f'bytes {start}-{end}/{total}'
    assert int(h.get('content-length','-1'))==len(raw)==end-start+1
    assert h.get('content-encoding','identity')=='identity'
    etag=h.get('etag',''); assert etag.startswith('"') and etag.endswith('"') and len(etag)>2
    identity={k:h.get(k) for k in ['etag','last-modified']}
    if previous is not None: assert identity==previous
    return identity


def start():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state)); h=ledger.handoff(compact=True)
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==116 and state['used']['attempts']==old['budget']['attempts']==115
    assert old['plan_allocation']=={'engineering':96,'research':20}
    for k,v in {'seconds':1800,'data_calls':MAX_CALLS,'storage_bytes':CAP}.items(): assert h['budget_remaining'][k]>=v
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    prior=state['trials']['AER-INFLUENZA-SOURCE-116']; source=prior['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(source['sha256']))['files']
    for name,obj in manifest.items(): assert (OLD/name).read_bytes()==store.resolve(obj['sha256']).read_bytes()
    capture=read_json(OLD/'capture.json'); seeds=[]
    for r in capture['sources']:
        if r['kind']!='pdf': continue
        raw=(OLD/r['file']).read_bytes(); assert len(raw)==2048000 and file_hash(OLD/r['file'])==r['sha256']
        metrics=read_json((OLD/r['file']).parent/'curl-stdout.json')
        total=int(re.search(r'out of (\d+) bytes',metrics['errormsg']).group(1))
        assert allowed(r['url']) and total>len(raw)
        seeds.append({**r,'total':total})
    assert len(seeds)==5 and sum(r['total'] for r in seeds)==20311180
    test=read_json(TEST/'receipt.json'); assert test['returncode']==0 and test['passed']==3
    for name,sha in test['code_hashes'].items(): assert file_hash(ROOT/name)==sha
    history=ref(HISTORY/'artifact_bundle.json'); hm=read_json(store.resolve(history['sha256']))['files']
    application=read_json(store.resolve(hm['history-application.json']['sha256']))
    source114=state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0]
    sm=read_json(store.resolve(source114['sha256']))['files']; market=read_json(store.resolve(sm['market-input-check.json']['sha256']))
    assert market['carriers']==44 and market['tushare_points_ceiling']==8000 and market['base_target_cells_equal']==53768
    code_refs={p.name:ref(p) for p in CODE}
    mandate=deepcopy(old); mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1
    mandate['plan_allocation']['engineering']+=1; mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'mandate.json',mandate)
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'test':test,'source116':source,'source116_members_readback':len(manifest),
        'history_ref':history,'history_application':application,'source114':source114,'market':market,
        'dependencies_checked_before_revision':True,'previous_goal_turn':'progress: completed source116, archived partials and committed176c581',
        'budget_delta':{'trials':1,'attempts':1},'resource_ceilings_unchanged':True})
    for p in CODE: shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'test-evidence'); preparation=store.freeze_tree(PREP)
    memory=prior['memory_application']+' Preserve source116 five equal2048000byte failures; only new bounded responseheaders/range recovery, no economic formula.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':1800.,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Exact ranged response identities and overlapping bytes recover complete originals or localize concrete transport failure.',
        'falsifier':'Ignored/wrong ranges, changed validators, length/prefix/overlap mismatch or timeout stops the affected file; no fabricated byte completion.',
        'diagnostic_question':'Does validated bounded Range transport recover the five source116 partial PDFs?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),
        'data_refs':[source,preparation,history,source114,mandate['requirements_ref']],
        'source_contract':{'seeds':seeds,'code_refs':code_refs,'max_calls':MAX_CALLS,'raw_cap':RAW_CAP,
            'chunk_bytes':CHUNK,'overlap_bytes':OVERLAP,'range_timeout':20,'first_probe_failure_full_control_timeout':80,
            'full_control_only_after_first_range_failure':True,'retries':0,'candidate_designed':False,'source_ready_for_development':False}}
    ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source116 provides five frozen incomplete PDFs with identical cutoff; reopen one bounded engineering transport plan and attempt only. Existing time/request/storage ceilings suffice. Preserve old failures, usage and all science.'})
    after=ledger.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']: assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    original=state['directions'][prior['direction_id']]
    direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Explicit reopening of source116 transmission; not a new independent economic mechanism.',
        first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],
        reopening={'reason':'Five known PDF bodies truncated at same offset; actual response headers and byte-range identity were not tested in116.', 'evidence_refs':[source,preparation]})
    ledger.direction(direction); ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Execute frozen segmented transport checks and inspect only complete originals.'})
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-influenza-transport',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json',plan); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'seeds':len(seeds),'max_calls':MAX_CALLS,'resource_ceilings_unchanged':True}),flush=True)


def capture():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256']
    requests=[]; results=[]; raw_total=0
    def fetch(seed,start=None,end=None,identity=None):
        nonlocal raw_total
        assert len(requests)<MAX_CALLS
        directory=OUT/'raw'/f'{len(requests):03}'; directory.mkdir(parents=True); body=directory/'response.body'
        cap=CHUNK if start is not None else 8*1024**2
        assert raw_total+cap<=RAW_CAP
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0',
            '--connect-timeout','10','--max-time',str(20 if start is not None else 80),'--max-redirs','0',
            '--max-filesize',str(cap),'--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity',
            '--dump-header',str(directory/'headers.txt'),'--output',str(body),'--write-out','%{json}']
        if start is not None: args.extend(['--range',f'{start}-{end}'])
        if identity: args.extend(['--header','If-Range: '+identity['etag']])
        args.append(seed['url']); began=time.perf_counter()
        row={'url':seed['url'],'range':[start,end] if start is not None else None,
             'if_range':identity,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        try:
            process=subprocess.run(args,capture_output=True,timeout=85 if start is None else 25)
            (directory/'curl-stdout.json').write_bytes(process.stdout); (directory/'curl-stderr.txt').write_bytes(process.stderr)
            metrics=json.loads(process.stdout.decode('utf-8')); row.update(returncode=process.returncode,http_status=metrics['http_code'],
                redirects=metrics['num_redirects'],metrics_file=(directory/'curl-stdout.json').relative_to(OUT).as_posix())
            if (directory/'headers.txt').exists(): row['headers']=headers((directory/'headers.txt').read_bytes())
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):
                (directory/'curl-stdout-partial.txt').write_bytes(exc.stdout or b''); (directory/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(error_type=type(exc).__name__,error=str(exc)[:500])
        raw=body.read_bytes() if body.exists() else b''; raw_total+=len(raw)
        row.update(seconds=time.perf_counter()-began,bytes=len(raw))
        if body.exists(): row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body))
        requests.append(row); write_json(OUT/'requests.json',{'requests':requests,'received_bytes':raw_total})
        print(json.dumps({'request':len(requests),'range':row['range'],'http':row.get('http_status'),'returncode':row.get('returncode'),'bytes':len(raw)}),flush=True)
        assert len(raw)<=cap
        return row,raw
    for number,seed in enumerate(plan['source_contract']['seeds']):
        result={'url':seed['url'],'kind':'pdf','parent':seed['parent'],'source116_prefix_sha256':seed['sha256'],'total':seed['total'],'status':'unavailable','segments':[]}
        assembled=b''; identity=None; first_failure=False
        while len(assembled)<seed['total']:
            start=max(0,len(assembled)-OVERLAP) if assembled else 0; end=min(start+CHUNK,seed['total'])-1
            row,raw=fetch(seed,start,end,identity); result['segments'].append(len(requests)-1)
            try:
                assert row.get('returncode')==0 and row.get('redirects')==0
                identity=validate_range(row['headers'],raw,start,end,seed['total'],identity)
                overlap=len(assembled)-start; assert raw[:overlap]==assembled[start:]
                assembled+=raw[overlap:]
            except Exception as exc:
                result.update(error_type=type(exc).__name__,error=str(exc)[:500],failed_range=[start,end])
                first_failure=number==0 and len(requests)==1
                break
        if first_failure:
            row,raw=fetch(seed)
            result['full_control_request']=len(requests)-1
            try:
                assert row.get('returncode')==0 and row.get('http_status')==200 and row.get('redirects')==0
                assert int(row['headers']['content-length'])==len(raw)==seed['total']
                assert row['headers'].get('content-encoding','identity')=='identity'
                assembled=raw; result['method']='bounded80second_full_control'
            except Exception as exc:
                result['full_control_error']={'type':type(exc).__name__,'error':str(exc)[:500]}
        if len(assembled)==seed['total']:
            try:
                prefix=(OLD/seed['file']).read_bytes(); assert assembled[:len(prefix)]==prefix
                assert assembled.startswith(b'%PDF-') and b'%%EOF' in assembled[-2048:]
                dest=OUT/'complete'/f'{number:03}'/'response.pdf'; dest.parent.mkdir(parents=True); dest.write_bytes(assembled)
                result.update(status='received',format='pdf',file=dest.relative_to(OUT).as_posix(),sha256=file_hash(dest),
                    bytes=len(assembled),identity=identity,source116_prefix_equal=True,method=result.get('method','validated_overlapping_ranges'))
            except Exception as exc: result.update(error_type=type(exc).__name__,error=str(exc)[:500])
        results.append(result)
        write_json(OUT/'capture.json',{'sources':results,'calls':len(requests),'received_bytes':raw_total,
            'requests':requests,'unattempted_urls':[r['url'] for r in plan['source_contract']['seeds'][number+1:]],'complete':number==4})
        if first_failure: break


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    plan=read_json(OUT/'plan.json'); review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE: assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    bundle=store.freeze_tree(OUT)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'data_calls':read_json(OUT/'capture.json')['calls']}
    assert usage['seconds']<=1800 and usage['storage_bytes']<=CAP and usage['data_calls']<=MAX_CALLS
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-transport.json'; write_json(path,report); obj=store.stage_object(path);store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','finish'])
    {'start':start,'capture':capture,'finish':finish}[p.parse_args().action]()
