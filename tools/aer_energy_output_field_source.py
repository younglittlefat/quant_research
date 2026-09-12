"""Source130: one bounded transport reopening and complete explicit field extraction."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,json,shutil,subprocess,time
import aer_energy_output_history as previous
import aer_energy_output_fields as fields
from aer_energy_output_history import ROOT,OUT as SOURCE129,CURL,RESPONSE_CAP,inspect,allowed,ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT=ROOT/'artifacts/aer-energy-output-fields-v1';PREP=ROOT/'artifacts/aer-energy-output-fields-preparation-v1'
TRIAL='AER-ENERGY-OUTPUT-FIELDS-130';DIRECTION='nbs-original-energy-output-fields-reopening'
BEFORE='b5b6c739e0ee2e3e957690d5c8485ec372977304add018ccccd32cb0d7d7f03e'
CAP=128*1024**2;SECONDS=3600;MAX_CALLS=1
CODE=[Path(__file__),Path(fields.__file__),ROOT/'docs/adaptive-etf-energy-output-fields.md',*previous.CODE]

def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==129 and state['used']['attempts']==old['budget']['attempts']==128 and old['plan_allocation']=={'engineering':109,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']==0 and h['budget_remaining']['storage_bytes']>=CAP and not OUT.exists() and not PREP.exists()
    source=state['trials'][previous.TRIAL]['outcome']['evidence_refs'][0];sm=read_json(s.resolve(source['sha256']))['files']
    selected=['plan.json','capture.json','original-period-inventory.json','transport-failures.json','clock-locations.json','halfyear-June-scope.json','review.json','provenance/preparation/preflight.json']
    originals={}
    for name in selected:
        raw=s.resolve(sm[name]['sha256']).read_bytes();assert raw==(SOURCE129/name).read_bytes();originals[name]=read_json(SOURCE129/name)
    oldplan=originals['plan.json'];capture=originals['capture.json'];inventory=oldplan['source_contract']['inventory'];pf129=originals['provenance/preparation/preflight.json']
    for p in previous.CODE:assert file_hash(p)==oldplan['source_contract']['code_refs'][p.name]['sha256']
    assert originals['original-period-inventory.json']['metrics']['missing_original_periods']==['2021-04']
    missing=next(r for r in capture['sources'] if r['period']=='2021-04');assert missing['status']=='unavailable' and missing['returncode']==28 and allowed(missing['url'])
    assert sum(r['status']=='received' for r in capture['sources'])==67 and len(inventory['expected_periods'])==68
    audit=ref(ROOT/'artifacts/aer-energy-output-history-review-v1/artifact_bundle.json');am=read_json(s.resolve(audit['sha256']))['files'];assert read_json(s.resolve(am['readback.json']['sha256']))['source_metrics']==originals['original-period-inventory.json']['metrics']
    market=pf129['market'];assert market['carriers']==44 and market['formation_dates']==1222 and market['source_preflight']['execution_inputs_ready'] and all(r['points']<=8000 for r in market['permission_receipts'])
    assert read_json(s.resolve(pf129['source128_preflight']['market_ref']['sha256']))==market
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[2])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'source129_ref':source,'source129_manifest':sm,'source129_audit_ref':audit,'source129_selected':originals,'inventory':inventory,'missing_original':missing,
     'history_ref':pf129['history_ref'],'market':market,'market_ref':pf129['source128_preflight']['market_ref'],'code_refs':code_refs,'curl_ref':ref(CURL),'previous_goal_turn':'Progress:129archived67actual originals,remaining2021April timeout and2023June halfyear-scope gaps; committed3190d4336b714072504d080a95938cb5555127bc.',
     'no_new_market_prepare_or_accounts':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    prep=s.freeze_tree(PREP);memory=state['trials'][previous.TRIAL]['memory_application']
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':inventory['formation_window'],'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
     'expected':'Recover the one actually timed-out2021April original with30second connection allowance; extract five explicit product quantities/growth plus separately scored dailymeans,powergrowth andYTD from all fixed originals.',
     'falsifier':'Original absence,unparsed orambiguous periods/fields,precision disagreement or unresolved clocks prevent their qualification. Core completeness cannot hide missing auxiliary fields or substitute for daily replay.',
     'diagnostic_question':'Which actual core andauxiliary field groups are complete andsemantically correct across the68expected reports?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[source,audit,prep,pf129['history_ref'],mandate['requirements_ref']],
     'source_contract':{'expected_periods':inventory['expected_periods'],'source129_ref':source,'missing_URL':missing['url'],'new_requests':1,'reused_originals':67,'connect_seconds':30,'request_seconds':60,'python_timeout_seconds':75,
      'code_refs':code_refs,'curl_ref':ref(CURL),'response_bytes':RESPONSE_CAP,'core_fields':['five_current_quantities','five_official_comparable_yoy'],
      'separate_auxiliary_fields':['daily_means','five_generation_type_growth','five_YTD_quantities_and_yoy'],'no_automatic_retries':True,'source_ready_for_development':False,'candidate_designed':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'129actual10second connection timeout andcomplete67originals justify1engineeringplan/attempt and1request with30second allowance; full explicit field extraction. Time/space ceilings,oldfailures andscientific rules unchanged.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions'];original=state['directions'][previous.DIRECTION];direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source; one failed-original transport reopening andfull explicit numerical field qualification.',first_falsifier=plan['falsifier'],priority_reason=plan['expected'],memory_application=memory,history_refs=plan['data_refs'],reopening={'reason':plan['expected'],'evidence_refs':[source,prep]})
    l.direction(direction);l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'One boundedGET,67NASoriginalcopies andfrozen explicitfield extraction without economic design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-energy-output-fields',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation')
    print(json.dumps({'trial':TRIAL,'expected_periods':68,'new_requests':1,'reused_originals':67}),flush=True)

def run():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);pf=read_json(PREP/'preflight.json');plan=read_json(OUT/'plan.json');contract=plan['source_contract']
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    for p in CODE:assert file_hash(p)==contract['code_refs'][p.name]['sha256']
    assert file_hash(CURL)==contract['curl_ref']['sha256'];old=pf['source129_selected']['capture.json']['sources'];rows=[];copied=[];last=time.perf_counter()
    for page in contract['expected_periods']:
        d=OUT/'raw'/page['period'];d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';found=[r for r in old if r['period']==page['period'] and r['status']=='received'];assert len(found)<=1
        source=found[0] if found else pf['missing_original'];row={**page,'url':source['url'],'source129_record':source,'request_performed':not bool(found),'recorded_at':datetime.now(timezone.utc).isoformat()}
        try:
            if found:
                parent=Path(source['file']).parent;members={n:v for n,v in pf['source129_manifest'].items() if Path(n).parent==parent};assert len(members)==5
                for name,obj in members.items():
                    raw=s.resolve(obj['sha256']).read_bytes();assert raw==(SOURCE129/name).read_bytes() and len(raw)==obj['byte_size'];(d/Path(name).name).write_bytes(raw);copied.append({'original_member':name,'sha256':obj['sha256'],'copied_member':(d/Path(name).name).relative_to(OUT).as_posix()})
            else:
                assert page['period']=='2021-04' and source['url']==contract['missing_URL'] and allowed(source['url'])
                cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','30','--max-time','60','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',source['url']]
                p=subprocess.run(cmd,capture_output=True,timeout=75);(d/'curl-stdout.json').write_bytes(p.stdout);(d/'curl-stderr.txt').write_bytes(p.stderr);row['returncode']=p.returncode
            m=read_json(d/'curl-stdout.json');row.update(returncode=m['exitcode'],http_status=m['http_code'],received_bytes=m['size_download'],error=m['errormsg'])
            assert m['exitcode']==0 and m['http_code']==200 and m['num_redirects']==0 and m['ssl_verify_result']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            parsed=inspect(body.read_bytes(),row['url'])
            if found:assert parsed==read_json(d/'inspection.json')
            else:write_json(d/'inspection.json',parsed)
            metadata={x.get('name'):x.get('content') for x in parsed['metadata'] if x.get('name')};titles=[x['text'] for x in parsed['headings'] if '能源生产情况' in x['text']]
            if metadata.get('ArticleTitle'):titles.append(metadata['ArticleTitle'])
            row.update(status='received',body_ref=ref(body),inspection_ref=ref(d/'inspection.json'),titles=titles,expected_title_present=page['title'] in titles)
            assert row['expected_title_present']
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',exception_type=type(exc).__name__,exception=str(exc)[:400])
        if header.exists():row['headers_ref']=ref(header)
        rows.append(row);write_json(OUT/'capture.json',{'records':rows,'complete':len(rows)==68,'new_requests':sum(x['request_performed'] for x in rows),'copied_NAS_members':copied})
        if time.perf_counter()-last>300:l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=3600);last=time.perf_counter()
    extracted=[]
    for row in rows:
        if row['status']!='received':continue
        extracted.append({**fields.extract(read_json(row['inspection_ref']['path']),row['period']),'source_ref':row['body_ref'],'inspection_ref':row['inspection_ref'],'url':row['url']})
    write_json(OUT/'initial-fields.json',{'records':extracted,'code_ref':ref(Path(fields.__file__)),'immutable_first_extraction':True})
    summary=fields.summarize(extracted);summary.update(expected_original_periods=68,received_original_periods=len(extracted),missing_original_periods=[r['period'] for r in rows if r['status']!='received'])
    write_json(OUT/'initial-field-summary.json',summary);print(json.dumps(summary),flush=True)

def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');capture=read_json(OUT/'capture.json');plan=read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and capture['complete'] and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':capture['new_requests'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['data_calls']<=MAX_CALLS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-energy-output-fields.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
