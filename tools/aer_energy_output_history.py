"""Source129: all frozen observed energy-report originals and explicit period gaps."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,re,shutil,subprocess,time
import aer_energy_output_source as previous
from aer_energy_output_source import ROOT,OUT as SOURCE128,CURL,RESPONSE_CAP,inspect,ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-energy-output-history-v1';PREP=ROOT/'artifacts/aer-energy-output-history-preparation-v1';DISC=ROOT/'artifacts/aer-energy-output-discovery-v1'
TRIAL='AER-ENERGY-OUTPUT-HISTORY-129';DIRECTION='nbs-original-energy-output-history-reopening';BEFORE='c446e6cf052168039831411528df9ee01c80eed116969b82f306c0d6b40b02ab'
CAP=128*1024**2;SECONDS=3600;MAX_CALLS=66
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-energy-output-history.md',*previous.CODE]
def allowed(url):
    p=urlsplit(url);return p.scheme=='https' and p.hostname=='www.stats.gov.cn' and p.port in [None,443] and not p.username and not p.password and not p.query and not p.fragment and p.path.startswith(('/sj/','/zwfwck/sjfb/','/xxgk/sjfb/zxfb2020/'))


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and before==read_json(DISC/'lane-before.json') and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==128 and state['used']['attempts']==old['budget']['attempts']==127 and old['plan_allocation']=={'engineering':108,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']==0 and h['budget_remaining']['storage_bytes']>=CAP and not OUT.exists() and not PREP.exists()
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    discovery=ref(DISC/'artifact_bundle.json');dm=read_json(s.resolve(discovery['sha256']))['files']
    for name,obj in dm.items():assert (DISC/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    inventory=read_json(DISC/'inventory.json');source=state['trials'][previous.TRIAL]['outcome']['evidence_refs'][0];assert source==inventory['source128_ref']
    sm=read_json(s.resolve(source['sha256']))['files'];preflight=read_json(s.resolve(sm['provenance/preparation/preflight.json']['sha256']));oldplan=read_json(s.resolve(sm['plan.json']['sha256']))
    for p in previous.CODE:assert file_hash(p)==oldplan['source_contract']['code_refs'][p.name]['sha256']
    assert len(inventory['expected_periods'])==68 and len(inventory['sources'])==69 and sum(x['source128'] is None for x in inventory['sources'])==MAX_CALLS and all(allowed(x['url']) for x in inventory['sources'])
    source_audit=ref(ROOT/'artifacts/aer-energy-output-source-review-v1/artifact_bundle.json');s.resolve(source_audit['sha256']);s.resolve(preflight['history_ref']['sha256'])
    market=read_json(s.resolve(preflight['market_ref']['sha256']));assert market==preflight['market'] and market['carriers']==44 and market['formation_dates']==1222 and market['source_preflight']['execution_inputs_ready'] and all(r['points']<=8000 for r in market['permission_receipts'])
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=MAX_CALLS;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'code_refs':code_refs,'curl_ref':ref(CURL),'source128_ref':source,'source128_manifest':sm,'source128_audit_ref':source_audit,'source128_preflight':preflight,'discovery_ref':discovery,'inventory':inventory,'history_ref':preflight['history_ref'],'market':market,'no_new_market_prepare_or_accounts':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory=state['trials'][previous.TRIAL]['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':inventory['formation_window'],'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
     'expected':'Freeze and capture all observed originals for68expected energy reporting intervals, preserving69URL versions, three reused sources, explicit missing fields and publication clocks.',
     'falsifier':'Absent original, period/title conflict or incomplete source fields/timing prevents source readiness. Halfyear generation-type growth cannot replace missing June growth.',
     'diagnostic_question':'Which full historical original release texts and period/version/clock gaps actually exist before any economic formula?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,source_audit,discovery,prep,preflight['history_ref'],mandate['requirements_ref']],
     'source_contract':{'inventory':inventory,'code_refs':code_refs,'curl_ref':ref(CURL),'max_calls':MAX_CALLS,'response_bytes':RESPONSE_CAP,'capture_originals_only':True,'no_automatic_attachments_or_retries':True,'source_ready_for_development':False,'candidate_designed':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'Source128 originals and frozen observed68period/69URL inventory support1engineeringplan/attempt and66new requests. Reuse3actualNAS sources. Time/space ceilings, oldcosts andscientific rules unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions'][previous.DIRECTION];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source; full observed original periods and versions after three actual samples.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,discovery,prep]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Read3NAS originals and66fixed originalURLs once; preserve every period/field/clock gap.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-energy-output-history',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(DISC,OUT/'provenance/discovery')
    print(json.dumps({'trial':TRIAL,'expected_periods':68,'URL_versions':69,'new_requests':66,'reused_originals':3}),flush=True)


def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');pf=read_json(PREP/'preflight.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    assert file_hash(CURL)==plan['source_contract']['curl_ref']['sha256'];rows=[];last=time.perf_counter();nas=[]
    for i,page in enumerate(plan['source_contract']['inventory']['sources']):
        d=OUT/'raw'/f'{i:03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';url=page['url'];assert allowed(url)
        started=time.perf_counter();row={k:page[k] for k in ['period','title','url','period_role']};row.update(captured_at=datetime.now(timezone.utc).isoformat(),request_performed=page['source128'] is None)
        try:
            if page['source128'] is not None:
                old=page['source128'];parent=Path(old['file']).parent;members={n:v for n,v in pf['source128_manifest'].items() if Path(n).parent==parent};assert len(members)==5
                for name,obj in members.items():
                    raw=s.resolve(obj['sha256']).read_bytes();original=SOURCE128/name;assert raw==original.read_bytes() and len(raw)==obj['byte_size'];(d/Path(name).name).write_bytes(raw);nas.append({'source':ref(original),'copied_file':(d/Path(name).name).relative_to(OUT).as_posix()})
                assert file_hash(body)==old['sha256'];row.update(source128_record=old,reused_NAS_original=True)
            else:
                cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',url]
                p=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(p.stdout);(d/'curl-stderr.txt').write_bytes(p.stderr);row['returncode']=p.returncode;assert p.returncode==0
            m=read_json(d/'curl-stdout.json');row.update(returncode=0,http_status=m['http_code'],redirects=m['num_redirects'],content_type=m['content_type'],normal_TLS_verification=True)
            assert m['http_code']==200 and m['num_redirects']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            raw=body.read_bytes();assert b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower();data=inspect(raw,url)
            if page['source128'] is not None:assert data==read_json(d/'inspection.json')
            else:write_json(d/'inspection.json',data)
            metadata={x.get('name'):x.get('content') for x in data['metadata'] if x.get('name')};titles=[x['text'] for x in data['headings'] if '能源生产情况' in x['text']]
            if metadata.get('ArticleTitle'):titles.append(metadata['ArticleTitle'])
            visible='\n'.join(data['visible_text']);chinese_dates=sorted(set(re.findall(r'20\d{2}年\s*\d{1,2}月\s*\d{1,2}日',visible)))
            row.update(status='received',inspection_ref=ref(d/'inspection.json'),reported_titles=titles,expected_title_present=page['title'] in titles,visible_datetime_strings=data['visible_datetime_strings'],visible_Chinese_dates=chinese_dates,metadata_publication=metadata.get('PubDate'),source_paragraphs=len(data['source_paragraphs']))
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        row['seconds']=time.perf_counter()-started;rows.append(row)
        write_json(OUT/'capture.json',{'sources':rows,'calls':sum(x['request_performed'] for x in rows),'complete':len(rows)==69,'received_bytes':sum(x.get('bytes',0) for x in rows),'NAS_copied_members':nas})
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
        print(json.dumps({k:row.get(k) for k in ['period','status','request_performed','http_status','bytes','expected_title_present','error_type']}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');capture=read_json(OUT/'capture.json');plan=read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and capture['complete'] and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':capture['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['data_calls']<=MAX_CALLS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'discovery_ref':ref(DISC/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-energy-output-history.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
