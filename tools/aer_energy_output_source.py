"""Source128: three observed NBS original energy-output pages, source-only."""
from copy import deepcopy
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,urljoin
import argparse,json,re,shutil,subprocess,time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1];HISTORY=ROOT/'artifacts/aer-history-v46'
PREP=ROOT/'artifacts/aer-energy-output-preparation-v1';OUT=ROOT/'artifacts/aer-energy-output-source-v1'
TRIAL='AER-ENERGY-OUTPUT-SOURCE-128';DIRECTION='nbs-original-energy-output-source'
BEFORE='310b190786024f7e8a1a37c7759b94f7757eab260f8a3b72dc5a9f60731ef0df'
CAP=96*1024**2;SECONDS=1200;MAX_CALLS=3;RESPONSE_CAP=4*1024**2;CURL=Path('C:/Windows/System32/curl.exe')
CODE=[Path(__file__),ROOT/'docs/adaptive-etf-energy-output-source.md',ROOT/'src/quant_research/adapters/central.py',ROOT/'src/quant_research/adapters/storage.py',ROOT/'src/quant_research/continuity/central_ledger.py']
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def allowed(url):
    p=urlsplit(url);return p.scheme=='https' and p.hostname=='www.stats.gov.cn' and p.port in [None,443] and not p.username and not p.password and p.path.startswith('/sj/') and not p.query and not p.fragment


class OriginalHTML(HTMLParser):
    def __init__(self):
        super().__init__();self.paragraphs=[];self.headings=[];self.meta=[];self.text=[];self.links=[];self.active=None;self.heading=None;self.ignored=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in ['script','style']:self.ignored+=1
        if self.ignored:return
        if tag=='meta':self.meta.append(attrs)
        if tag=='p':self.active=[]
        if tag in ['h1','h2','h3','h4']:self.heading={'tag':tag,'text':[]}
        if tag in ['a','img','link'] and (attrs.get('href') or attrs.get('src')):self.links.append({'tag':tag,'raw_url':attrs.get('href') or attrs.get('src'),'text':attrs.get('title') or attrs.get('alt','')})
    def handle_endtag(self,tag):
        if tag in ['script','style'] and self.ignored:self.ignored-=1;return
        if self.ignored:return
        if tag=='p' and self.active is not None:self.paragraphs.append(''.join(self.active).strip());self.active=None
        if tag in ['h1','h2','h3','h4'] and self.heading is not None:self.headings.append({'tag':self.heading['tag'],'text':''.join(self.heading['text']).strip()});self.heading=None
    def handle_data(self,data):
        if self.ignored:return
        if data.strip():self.text.append(data.strip())
        if self.active is not None:self.active.append(data)
        if self.heading is not None:self.heading['text'].append(data)


def inspect(raw,url):
    text=raw.decode('utf-8-sig');p=OriginalHTML();p.feed(text);p.close()
    paragraphs=[{'index':i,'text':x} for i,x in enumerate(p.paragraphs) if x]
    keywords=['原煤','原油','天然气','发电','统计范围','同比增长速度','日均产品产量']
    selected=[x for x in paragraphs if any(k in x['text'] for k in keywords)]
    return {'paragraphs':paragraphs,'source_paragraphs':selected,'headings':p.headings,'metadata':p.meta,'visible_text':p.text,
     'visible_datetime_strings':sorted(set(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}', '\n'.join(p.text)))),
     'links':[{**x,'url':urljoin(url,x['raw_url'])} for x in p.links],
     'source_ready_for_development':False,'first_vintage_qualified':False,'candidate_designed':False}


def start():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and before==read_json(HISTORY/'source-before-state.json') and state['lease'] is None and not h['pending_trials'] and h['next_round']==211
    assert state['used']['trials']==old['budget']['trials']==127 and state['used']['attempts']==old['budget']['attempts']==126 and old['plan_allocation']=={'engineering':107,'research':20}
    assert h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']==2 and h['budget_remaining']['storage_bytes']>=CAP
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    history=ref(HISTORY/'artifact_bundle.json');manifest=read_json(s.resolve(history['sha256']))['files']
    for name,obj in manifest.items():assert (HISTORY/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    app=read_json(HISTORY/'history-application.json');pages=read_json(HISTORY/'web-discovery.json')['pages'];assert len(pages)==3 and all(allowed(p['url']) for p in pages)
    source127=state['trials']['AER-INFLUENZA-CLOCK-REPLAY-127']['outcome']['evidence_refs'][0];m127=read_json(s.resolve(source127['sha256']))['files'];market=read_json(s.resolve(m127['market-validation.json']['sha256']))
    assert market['carriers']==44 and market['formation_dates']==1222 and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768 and len(market['permission_receipts'])==9 and all(x['points']<=8000 for x in market['permission_receipts'])
    assert market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb' and market['source_preflight']['execution_inputs_ready']
    audit127=ref(ROOT/'artifacts/aer-influenza-clock-replay-review-v1/artifact_bundle.json');s.resolve(audit127['sha256'])
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')==read_json(HISTORY/'code-before.json')['evaluator_sha256']
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'mandate.json',mandate);code_refs={p.name:ref(p) for p in CODE}
    write_json(PREP/'preflight.json',{'history_ref':history,'code_refs':code_refs,'curl_ref':ref(CURL),'source127_ref':source127,'source127_audit_ref':audit127,'market_ref':m127['market-validation.json'],'market':market,'previous_goal_turn':'Progress:127proved632current-report input gaps and committed66ee6fd064e712a48daeed0182bbb7a9a7dc6912.','no_new_actual_market_prepare_or_accounts':True})
    for p in CODE:shutil.copyfile(p,PREP/p.name)
    preparation=s.freeze_tree(PREP);memory=' '.join([app['memory_application'],app['current_counterevidence'],*app['limits']])
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
     'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},'expected':'Three actual original NBS pages distinguish monthly/combined quantities, reported comparable growth and recorded clocks before any candidate design.',
     'falsifier':'Missing originals, ambiguous units/periods/clocks or unavailable full history prevent source readiness. Original growth is not imputed from independently published annual levels.',
     'diagnostic_question':'Do observed original energy-output releases expose usable physical fields and explicit scope/timing limits worth full-period reconstruction?',
     'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[history,preparation,source127,audit127,mandate['requirements_ref']],
     'source_contract':{'pages':pages,'code_refs':code_refs,'curl_ref':ref(CURL),'max_calls':3,'response_bytes':RESPONSE_CAP,'raw_bytes':MAX_CALLS*RESPONSE_CAP,
      'transport':'One normalTLS HTTPS HTTP1.1 GET per exact observed URL; no retries/redirects/guessed links/attachments. Save raw headers/body and all curl outputs, including failures.',
      'fields':'Original paragraphs for coal/crude/refining/gas/electricity quantities,dailymean,reported YoY andfive generation-type YoY; keep units, monthly/YTD/Jan-Feb and duplicate occurrences explicit.',
      'clock':'Record actual visible date,metadata,URL dates andHTTP clocks separately; no first-vintage certification.', 'source_ready_for_development':False,'candidate_designed':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),'reason':'After history46 and observed official NBS originals, add1engineeringplan/attempt and1request to remaining2, for3fixed source probes. No time/space ceiling change or historical refunds.'})
    after=l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']:assert after[k]==state[k]
    assert after['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'国家统计局规上工业能源实物产出原月报及可比统计口径来源核验','difference':'Physical production source question distinct from oldPMI survey definitions; no economic formula or source qualification.',
     'scope':{'assets':['515220.SH','159930.SZ','511010.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable','first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'coal production','memory_application':memory,'history_refs':plan['data_refs']})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Capture3fixed observed official reports and audit units,periods,scope andclocks without candidate design.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-energy-output-source',lease_seconds=3600)['token'];OUT.mkdir();write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(HISTORY,OUT/'provenance/history')
    print(json.dumps({'trial':TRIAL,'calls':3,'source_only':True}),flush=True)


def run():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);plan=read_json(OUT/'plan.json');assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    rows=[]
    for i,page in enumerate(plan['source_contract']['pages']):
        url=page['url'];assert allowed(url);d=OUT/'raw'/f'{i:03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';started=time.perf_counter();row={**page,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',url]
        try:
            p=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(p.stdout);(d/'curl-stderr.txt').write_bytes(p.stderr);m=json.loads(p.stdout.decode('utf-8'))
            row.update(returncode=p.returncode,http_status=m['http_code'],redirects=m['num_redirects'],content_type=m['content_type'],normal_TLS_verification=True)
            if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
            if header.exists():row['headers_ref']=ref(header)
            assert p.returncode==0 and m['http_code']==200 and m['num_redirects']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            raw=body.read_bytes();assert b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower();data=inspect(raw,url);write_json(d/'inspection.json',data);row.update(status='received',inspection_ref=ref(d/'inspection.json'))
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):
                (d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            if body.exists():row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=body.stat().st_size)
            if header.exists():row['headers_ref']=ref(header)
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        row['seconds']=time.perf_counter()-started;rows.append(row);write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'complete':len(rows)==3,'received_bytes':sum(r.get('bytes',0) for r in rows)})
        print(json.dumps({k:row.get(k) for k in ['period','status','http_status','bytes','error_type']}),flush=True)


def finish():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);review=read_json(OUT/'review.json');execution=read_json(OUT/'execution.json');capture=read_json(OUT/'capture.json');plan=read_json(OUT/'plan.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and capture['complete'] and review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    l.heartbeat(execution['token'],lease_seconds=3600);bundle=s.freeze_tree(OUT);usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),'data_calls':capture['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['data_calls']<=MAX_CALLS and usage['storage_bytes']<=CAP
    l.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'history_ref':ref(HISTORY/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)};path=ROOT/'reports/aer-energy-output-source.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'bundle':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','run','finish']);{'start':start,'run':run,'finish':finish}[p.parse_args().action]()
