"""Source123: precise remaining files and explicit observed legacy-domain route hypotheses."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urljoin,urlunsplit
import argparse,json,re,shutil,subprocess,time
import aer_influenza_large_originals as previous
from aer_influenza_large_originals import ROOT,OUT as SOURCE122,HISTORY,CURL,BUNDLED,complete_transfer,parse_headers,ref
from aer_influenza_announcements import Header,period
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-influenza-final-gaps-v1';PREP=ROOT/'artifacts/aer-influenza-final-gaps-preparation-v1'
TEST=ROOT/'artifacts/aer-influenza-final-gaps-tests-v1'
TRIAL='AER-INFLUENZA-FINAL-GAPS-123';DIRECTION='original-influenza-surveillance-final-gaps-reopening'
BEFORE='c23736afd04307fd4fb6ab7728f27b3e3c0e3ecaef84bf5b3f99af73a0ccea46'
CAP=128*1024**2;SECONDS=1800;MAX_CALLS=5;PDF_CAP=12*1024**2;HTML_CAP=256*1024
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-influenza-final-gaps.md',ROOT/'tests/test_influenza_final_gaps.py',*previous.CODE]


def configure():
    for key in ['OUT','PREP','TRIAL','DIRECTION','CAP','SECONDS','MAX_CALLS','CODE']:setattr(previous,key,globals()[key])
    return previous


def attachment(url,raw):
    parser=Header();parser.feed(raw.decode('utf-8-sig'));titles=[{'text':v,'period':period(v)} for v in parser.headers['h3']]
    dates=re.findall(r'发布时间\s*[：:]\s*(\d{4}-\d{2}-\d{2})','\n'.join(parser.headers['h5']));links=[]
    for anchor in parser.links:
        target=urljoin(url,anchor['href']);u=urlsplit(target)
        if not u.path.lower().endswith('.pdf'):continue
        periods=[f'{int(y)}-W{int(w):02}' for y,w in re.findall(r'(20\d{2})\s*年?\s*第\s*(\d+)\s*周',anchor['text'])];issues=[int(x) for x in re.findall(r'第\s*(\d+)\s*期',anchor['text'])]
        eligible=u.scheme=='https' and u.hostname in ['ivdc.chinacdc.cn','www.chinaivdc.cn'] and u.port in [None,443] and not u.username and not u.password and not u.fragment and u.path.startswith('/cnic/zyzx/lgzb/')
        links.append({**anchor,'url':target,'periods':periods,'issues':issues,'eligible_transport':eligible})
    valid=len(titles)==1 and titles[0]['period']=='2021-W50' and len(dates)==1 and len(links)==1
    selected=links[0] if valid and links[0]['eligible_transport'] and links[0]['periods']==['2021-W50'] and links[0]['issues']==[679] else None
    return {'titles':titles,'publication_dates':dates,'links':links,'selected':selected,'source_ready_for_development':False}


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==old['budget']['trials']==122 and state['used']['attempts']==old['budget']['attempts']==121 and old['plan_allocation']=={'engineering':102,'research':20}
    assert h['budget_remaining']['data_calls']==1 and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    source=state['trials']['AER-INFLUENZA-LARGE-ORIGINALS-122']['outcome']['evidence_refs'][0];maps={};verified=[]
    def member(root,name):
        if str(root) not in maps:maps[str(root)]=read_json(s.resolve(ref(root/'artifact_bundle.json')['sha256']))['files']
        obj=maps[str(root)][name];nas=s.resolve(obj['sha256']);assert (root/name).read_bytes()==nas.read_bytes();verified.append({'root':str(root),'file':name,'object_ref':obj});return root/name
    assert ref(SOURCE122/'artifact_bundle.json')['sha256']==source['sha256'];inventory=read_json(member(SOURCE122,'attachment-inventory.json'))['records'];missing=[r for r in inventory if r['complete_original'] is None]
    assert [r['period'] for r in missing]==['2021-W50','2023-W48'] and len(inventory)==265
    for entry in missing:member(Path(entry['notice_source_root']),entry['notice_file'])
    capture=read_json(member(SOURCE122,'capture.json'));failed=next(r for r in capture['sources'] if r['period']=='2023-W48');assert failed['returncode']==56 and failed['http_status']==0
    for name in ['curl-stdout.json','curl-stderr.txt','headers.txt']:member(SOURCE122,f"raw/{failed['ordinal']:03}/{name}")
    original_root=ROOT/'artifacts/aer-influenza-period-originals-v1';member(original_root,'raw/133/response.body');member(original_root,'raw/133/headers.txt')
    legacy_root=ROOT/'artifacts/aer-influenza-transport-v1';legacy_pdf=member(legacy_root,'raw/001/response.body');assert file_hash(legacy_pdf)=='b663d224425a498c3905828faa27a061ec47e1d84014d3afbdec6a5f16f0f284'
    for name in ['supplemental/text/001/pypdf.txt','supplemental/text/001/pdfminer.txt']:
        text=member(legacy_root,name).read_text(encoding='utf-8');assert 'http://www.chinaivdc.cn/cnic/' in text
    pf=read_json(member(SOURCE122,'provenance/preparation/preflight.json'));market=read_json(s.resolve(pf['market_ref']['sha256']));target=s.resolve(pf['target_ref']['sha256'])
    import pandas as pd
    dates=pd.read_parquet(target)['formation_date'].astype(str).tolist();assert dates==pf['formation_dates'] and len(dates)==1222 and market['carriers']==44 and market['tushare_points_ceiling']==8000
    history=ref(HISTORY/'artifact_bundle.json');mh=read_json(s.resolve(history['sha256']))['files'];application=read_json(s.resolve(mh['history-application.json']['sha256']))
    for key,path in [('python',BUNDLED),('poppler',previous.POPPLER)]:assert file_hash(path)==pf['runtime_refs'][key]['sha256']
    for path in previous.CODE:assert file_hash(path)==pf['code_refs'][path.name]['sha256']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    tests=read_json(TEST/'receipt.json');assert tests['returncode']==0 and tests['passed']==4
    for name,digest in tests['code_hashes'].items():assert file_hash(ROOT/name)==digest
    w50,w48=missing;path=urlsplit(w50['notice_url']).path
    seeds=[{'kind':'pdf','period':'2023-W48','url':w48['PDF_URL'],'parent':{'url':w48['notice_url'],'source_root':w48['notice_source_root'],'file':w48['notice_file'],'sha256':w48['notice_sha256']},'route_hypothesis':False}]
    seeds += [{'kind':'notice','period':'2021-W50','url':urlunsplit((scheme,'www.chinaivdc.cn',path,'','')),'route_hypothesis':True,'route_origin':'Observed canonical notice path plus oldofficialPDF advertised host.'} for scheme in ['http','https']]
    mandate=deepcopy(old)
    for k,v in {'trials':1,'attempts':1,'data_calls':4}.items():mandate['budget'][k]+=v
    mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1]);code_refs={p.name:ref(p) for p in CODE};PREP.mkdir()
    write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);write_json(PREP/'preflight.json',{'source122_ref':source,'actual_NAS_member_refs':verified,'market':market,'market_ref':pf['market_ref'],
        'target_ref':pf['target_ref'],'formation_dates':dates,'history_ref':history,'history_application':application,'runtime_refs':pf['runtime_refs'],'code_refs':code_refs,
        'source122_audit_ref':ref(ROOT/'artifacts/aer-influenza-large-originals-review-v1/artifact_bundle.json'),'inherited_complete_originals':263,'tests':tests,
        'previous_goal_turn':'Progress:44neworiginals/916pages,263of265coverage, actualunchanged404parent and2023W48TLSfailure; commitf1a50e0.'})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    shutil.copytree(TEST,PREP/'tests')
    preparation=s.freeze_tree(PREP);memory=state['trials']['AER-INFLUENZA-LARGE-ORIGINALS-122']['memory_application']+' Thelegacydomain route is an explicitlytested composition, not an observed attachment orfirstvintage certification.'
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':dates[0],'end':dates[-1]},'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Recover theexact2023W48 original andtest advertisedlegacyofficialdomain paths for the2021W50 gap without guessingfilenames.',
        'falsifier':'Transport, routing, identity orversion evidence doesnot establish missingoriginals; no automatic sourcequalification.',
        'diagnostic_question':'Does an actually advertised legacydomain serve a verifiable missing report, and is the documented TLSgap recoverable?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,history,preparation,mandate['requirements_ref']],
        'source_contract':{'seeds':seeds,'excluded_known404_URL':w50['PDF_URL'],'code_refs':code_refs,'max_calls':MAX_CALLS,'PDF_cap':PDF_CAP,'HTML_cap':HTML_CAP,'retries':0,'redirects':0,
            'normal_TLS':True,'HTTP_only_public_notice':True,'max_followed_PDFs':2,'candidate_designed':False,'source_ready_for_development':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Add1engineeringplan/attempt and4calls to existing1call for oneexactTLSgap andtwoobserved-domain routehypotheses plusonlyactualuniqueHTTPSattachments. Time/storage ceilings andoldscience unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions']['original-influenza-surveillance-source'];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same-source precisegap andlegacydomain reopening.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,preparation]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read three frozen routes, then only eligible actuallylinked newHTTPS originals.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-influenza-final-gaps',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat(),'lease_seconds':3600});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'seed_requests':3,'max_calls':5}),flush=True)


def capture():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256'];rows=[];notices=[]
    def fetch(item):
        i=len(rows);assert i<MAX_CALLS;dest=OUT/'raw'/f'{i:03}';dest.mkdir(parents=True);body=dest/'response.body';ispdf=item['kind']=='pdf';begun=time.perf_counter();row={**item,'ordinal':i,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=http,https','--http1.1','--retry','0','--connect-timeout','10','--max-time',str(150 if ispdf else 30),'--max-redirs','0','--max-filesize',str(PDF_CAP if ispdf else HTML_CAP),
            '--user-agent','Mozilla/5.0','--header','Accept-Encoding: identity','--dump-header',str(dest/'headers.txt'),'--output',str(body),'--write-out','%{json}',item['url']]
        try:
            p=subprocess.run(args,capture_output=True,timeout=155 if ispdf else 35);(dest/'curl-stdout.json').write_bytes(p.stdout);(dest/'curl-stderr.txt').write_bytes(p.stderr);metrics=json.loads(p.stdout.decode('utf-8'))
            row.update(returncode=p.returncode,http_status=metrics['http_code'],redirects=metrics['num_redirects'],curl_error=metrics.get('errormsg'))
            if (dest/'headers.txt').exists() and (dest/'headers.txt').stat().st_size:row['headers']=parse_headers((dest/'headers.txt').read_bytes())
            assert p.returncode==0 and row['http_status']==200 and row['redirects']==0;raw=body.read_bytes();assert len(raw)<=(PDF_CAP if ispdf else HTML_CAP)
            if ispdf:assert complete_transfer(raw,row['headers'])
            else:assert raw and (b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower())
            row.update(status='received',format='pdf' if ispdf else 'html')
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(dest/'curl-stdout-partial.txt').write_bytes(exc.stdout or b'');(dest/'curl-stderr.txt').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        row['seconds']=time.perf_counter()-begun;rows.append(row);write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in rows),'complete':False})
        print(json.dumps({k:row.get(k) for k in ['ordinal','period','kind','status','returncode','http_status','bytes']},ensure_ascii=False),flush=True);return row
    for seed in plan['source_contract']['seeds']:
        row=fetch(seed)
        if row['kind']=='notice':notices.append({'source':row,'parsed':attachment(row['url'],(OUT/row['file']).read_bytes()) if row['status']=='received' else None})
    followed=[];seen={r['url'] for r in rows}|{plan['source_contract']['excluded_known404_URL']}
    for notice in notices:
        selected=notice['parsed']['selected'] if notice['parsed'] else None
        if selected and selected['url'] not in seen:
            source=notice['source'];followed.append(selected['url']);seen.add(selected['url']);fetch({'kind':'pdf','period':'2021-W50','url':selected['url'],'anchor':selected['text'],'parent':{'url':source['url'],'source_root':str(OUT),'file':source['file'],'sha256':source['sha256']},'route_hypothesis':False})
    write_json(OUT/'notice-read.json',{'records':notices,'followed_PDF_URLs':followed});write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':sum(r.get('bytes',0) for r in rows),'complete':True,'candidate_designed':False})
    print(json.dumps({'complete':True,'calls':len(rows),'PDFs_received':sum(r['kind']=='pdf' and r['status']=='received' for r in rows)}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    assert read_json(OUT/'capture.json')['complete'] and read_json(OUT/'pdf-read.json')['complete']
    for path in CODE:assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    configure().heartbeat();bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
        'data_calls':read_json(OUT/'capture.json')['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['data_calls']<=MAX_CALLS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-influenza-final-gaps.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','capture','read','heartbeat','finish']);action=p.parse_args().action
    if action in ['start','capture','finish']:{'start':start,'capture':capture,'finish':finish}[action]()
    else:getattr(configure(),action)()
    if action=='heartbeat':print('Lease renewed for3600seconds',flush=True)
