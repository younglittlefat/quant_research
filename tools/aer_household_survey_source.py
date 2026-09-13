"""Source160: four observed household-survey originals, no economic design."""
from copy import deepcopy
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import json, re, shutil, subprocess, sys, time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_energy_output_source import OriginalHTML
from aer_treasury_calendar_source import decode_html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-household-survey-source-v1'
PREP = ROOT/'artifacts/aer-household-survey-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v65'
BEFORE = 'a4aca3209785a709022e122b2a3477a969c68211afdc4b4d1767f23e67e6a34f'
PARENT = 'a6e4939ae9bbef4e075962f593e7683186fb82b8'
TRIAL = 'AER-HOUSEHOLD-SURVEY-SOURCE-160'
DIRECTION = 'nbs-household-income-consumption-original-source'
SECONDS = 720; CAP = 64*1024**2; MAX_CALLS = 4; RESPONSE_CAP = 4*1024**2
CURL = Path('C:/Windows/System32/curl.exe')
CODE = ['tools/aer_household_survey_source.py', 'docs/adaptive-etf-household-survey-source.md',
    'tools/aer_energy_output_source.py', 'tools/aer_treasury_calendar_source.py']


def ref(p): return {'path':str(Path(p).resolve()),'sha256':file_hash(p)}
def now(): return datetime.now(timezone.utc).isoformat()
def clean(text): return re.sub(r'\s+', '', unescape(text))


class Cells(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.stack=[]; self.nested=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='table':
            if self.stack: self.nested+=1
            table={'rows':[]}; self.tables.append(table); self.stack.append({'table':table,'row':None,'cell':None})
        elif self.stack:
            state=self.stack[-1]
            if tag=='tr': state['row']=[]; state['table']['rows'].append(state['row'])
            elif tag in ['td','th'] and state['row'] is not None:
                state['cell']={'text':'','colspan':attrs.get('colspan','1'),'rowspan':attrs.get('rowspan','1')}; state['row'].append(state['cell'])
    def handle_endtag(self,tag):
        if not self.stack:return
        state=self.stack[-1]
        if tag=='table':self.stack.pop()
        elif tag=='tr':state['row']=None;state['cell']=None
        elif tag in ['td','th']:state['cell']=None
    def handle_data(self,data):
        if self.stack and self.stack[-1]['cell'] is not None:self.stack[-1]['cell']['text']+=data


def inspect(raw, content_type):
    decoded,encoding=decode_html(raw,content_type); visible=OriginalHTML();visible.feed(decoded);visible.close()
    parser=Cells();parser.feed(decoded);parser.close()
    tables=[]
    for table in parser.tables:
        rows=[[{**cell,'text':clean(cell['text'])} for cell in row] for row in table['rows'] if row]
        if rows:tables.append(rows)
    regex_tables=[]
    for match in re.finditer(r'<table\b[^>]*>(.*?)</table\s*>',decoded,re.I|re.S):
        rows=[]
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>',match.group(1),re.I|re.S):
            cells=[clean(re.sub(r'<[^>]*>','',c)) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>',row,re.I|re.S)]
            if cells:rows.append(cells)
        if rows:regex_tables.append(rows)
    simple=[[[c['text'] for c in row] for row in table] for table in tables]
    text='\n'.join(visible.text); terms=['可支配收入','消费支出','名义','实际','自产自用','季度','年度','抽样','样本','权数','四舍五入','修订','实物','现金']
    notes={term:[p for p in visible.paragraphs if term in p] for term in terms}
    return decoded, {'encoding':encoding,'headings':visible.headings,'metadata':visible.meta,'paragraphs':visible.paragraphs,
        'visible_text':text,'tables':tables,'regex_tables':regex_tables,'two_table_parsers_equal':simple==regex_tables and parser.nested==0,
        'nested_tables':parser.nested,'table_count':len(tables),'cell_count':sum(len(row) for table in tables for row in table),
        'numeric_cell_count':sum(bool(re.search(r'\d',c['text'])) for table in tables for row in table for c in row),
        'visible_date_strings':sorted(set(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}(?:\s+\d{2}:\d{2}(?::\d{2})?)?',text))),
        'source_notes':notes,'source_ready_for_development':False,'first_vintage_qualified':False}


def run():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); before=l.status(); state=before['state']; h=l.handoff(compact=True); old=deepcopy(l.mandate(state))
    assert before['sha256']==BEFORE and h['mode']=='broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round']==215
    assert state['used']['trials']==old['budget']['trials']==159 and state['used']['attempts']==old['budget']['attempts']==158
    assert old['plan_allocation']=={'engineering':135,'research':24} and h['budget_remaining']['seconds']>=SECONDS and h['budget_remaining']['data_calls']>=4 and h['budget_remaining']['storage_bytes']>=CAP
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    record=read_json(ROOT/'reports/aer-household-demand-review.json'); assert record['ledger_sha256']==BEFORE
    assert s.get('history_review','adaptive_etf_rotation/household-demand-history-v65')==(record['central_body'],record['history_review_revision'])
    post=read_json(s.resolve('458d24116e507679af4c52b4d192eaa5e2e368d245cabbdf22ce7ead529f111d'))['files']
    accepted=read_json(s.resolve(post['post-commit.json']['sha256']));assert accepted['git_head']==PARENT and accepted['ledger_sha256']==BEFORE and accepted['git_clean']
    history=ref(HISTORY/'artifact_bundle.json'); assert history['sha256']==record['central_body']['history_ref']['sha256']
    for name,item in read_json(s.resolve(history['sha256']))['files'].items():assert (HISTORY/name).read_bytes()==s.resolve(item['sha256']).read_bytes()
    app=read_json(HISTORY/'history-application.json');pages=read_json(HISTORY/'web-discovery.json')['observed_urls_for_source_only_followup']; assert len(pages)==4
    for page in pages:
        part=urlsplit(page['url']); assert part.scheme=='https' and part.hostname=='www.stats.gov.cn' and part.port in [None,443] and not part.username and not part.password and not part.query and not part.fragment
    market=read_json(HISTORY/'source-recall/source158/market-validation.json'); assert market['carriers']==44 and market['formation_dates']==1222 and market['market_members_copied']==565
    assert len(market['permission_receipts'])==9 and all(x['points']<=8000 and x['status']=='verified' for x in market['permission_receipts'])
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(ROOT/CODE[1])
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h);write_json(PREP/'mandate.json',mandate)
    pf={'history_ref':history,'history_review_ref':record['central_body']['review_bundle'],'history_post':accepted,'pages':pages,'market':market,
        'dependency_probe':{'python':'D:/git/quant-research/.venv/Scripts/python.exe','bs4_probe':'ModuleNotFoundError: No module named bs4','decision':'Use existing stdlib HTMLParser plus independent regex table extraction; no install or source execution occurred in the probe.'},
        'code_refs':{n:ref(ROOT/n) for n in CODE},'curl_ref':ref(CURL),'git_parent':PARENT,
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()},
        'previous_goal_turn':'Progress: H65 exacthistory/source-route decision,120NASrefs,commita6e4939 andfreshprocesspost passed. Fourreadonly failures preserved; no liveprocess or qualifiedcandidate.'}
    write_json(PREP/'preflight.json',pf)
    for name in CODE:
        dest=PREP/'code'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    prep=s.freeze_tree(PREP)
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-06-30'},
        'resources':{'seconds':float(SECONDS),'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'expected':'Actual NBS household-survey originals expose reporting periods, income/expenditure/category fields and annual/quarter scope/clock boundaries worth full-history source reconstruction.',
        'falsifier':'Missing source, incomplete tables, unresolved units/periods/annual scope or unsupported vintage prevent input admission. Four samples do not qualify all actual daily history.',
        'diagnostic_question':'What household income/spending fields and exact survey/annual-period definitions are present in the four observed official originals?',
        'memory_application':app['memory_application'],'diagnostic_code_ref':ref(__file__),'data_refs':[history,pf['history_review_ref'],prep,mandate['requirements_ref']],
        'source_contract':{'pages':pages,'max_GETs':4,'automatic_retries':0,'automatic_redirects':False,'max_response_bytes':RESPONSE_CAP,
            'transport':'One normalTLS HTTPS HTTP1.1 GET per exact observedURL; preserve raw body,headers,curlmetadata andfailures. No newsearch,attachment,redirector guessedURL.',
            'fields':'Original national/urban/rural per-capita income/expenditure,source/category text,nominal/real rates,YTD/annual period andsurveydefinitions. No derivedquarter,ratio orstrategy input.',
            'clock':'Own visible/metadata/URL andHTTP/capture clocks retained separately. No immutablefirstvintage certification.',
            'candidate_designed':False,'source_ready_for_development':False}}
    assert l.status()==before
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'H65 exactrecall andfour observedhouseholdsurvey originals justifyonebounded sourceprobe. Addoneengineeringplan/attempt;existingtime,GETs,space,oldcharges andscience unchanged.'})
    changed=l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']:assert changed[key]==state[key]
    assert changed['versions'][:-1]==state['versions']
    l.direction({'direction_id':DIRECTION,'mechanism':'统计局住户收入消费原报告及累计年度调查口径核验',
        'difference':'Household-survey income/expenditure source only, distinctpopulationfrombankloanflows,retailindustrylabelsandexternaldepositstocks. Noeconomicformula.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'backfillable',
        'first_falsifier':plan['falsifier'],'priority_reason':plan['expected'],'memory_query':'消费支出','memory_application':app['memory_application'],'history_refs':plan['data_refs']})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Capture four frozen householdsurvey originals and preserve precise field/period/clock limits before any economicdesign.'});l.plan(plan)
    token=l.claim(TRIAL,owner='primary-agent-household-survey-source',lease_seconds=900)['token'];started=time.perf_counter();OUT.mkdir()
    write_json(OUT/'plan.json',plan);write_json(OUT/'execution.json',{'token':token,'started_at':now()});shutil.copytree(PREP,OUT/'provenance/preparation');shutil.copytree(HISTORY,OUT/'provenance/history')
    rows=[]
    for i,page in enumerate(pages):
        d=OUT/'raw'/f'{i:03}';d.mkdir(parents=True);body=d/'response.body';header=d/'headers.txt';row={**page,'request_performed':True,'started_at':now()}
        cmd=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10','--max-time','30','--max-redirs','0','--max-filesize',str(RESPONSE_CAP),'--user-agent','Mozilla/5.0','--dump-header',str(header),'--output',str(body),'--write-out','%{json}',page['url']]
        try:
            process=subprocess.run(cmd,capture_output=True,timeout=40);(d/'curl-stdout.json').write_bytes(process.stdout);(d/'curl-stderr.txt').write_bytes(process.stderr)
            meta=json.loads(process.stdout.decode('utf-8'));row.update(returncode=process.returncode,http_status=meta['http_code'],redirects=meta['num_redirects'],content_type=meta['content_type'],normal_TLS_verification=True)
            assert process.returncode==0 and meta['http_code']==200 and meta['num_redirects']==0 and 0<body.stat().st_size<=RESPONSE_CAP
            decoded,inspection=inspect(body.read_bytes(),meta['content_type']);(d/'decoded.html').write_bytes(decoded.encode('utf-8'));write_json(d/'inspection.json',inspection)
            row.update(status='received',inspection_ref=ref(d/'inspection.json'),table_count=inspection['table_count'],cell_count=inspection['cell_count'],two_table_parsers_equal=inspection['two_table_parsers_equal'])
        except Exception as exc:
            if isinstance(exc,subprocess.TimeoutExpired):(d/'timeout-stdout.bin').write_bytes(exc.stdout or b'');(d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:400])
        if body.exists():row.update(body_ref=ref(body),bytes=body.stat().st_size)
        if header.exists():row['headers_ref']=ref(header)
        row['finished_at']=now();write_json(d/'receipt.json',row);rows.append(row);write_json(OUT/'capture.json',{'calls':len(rows),'sources':rows,'complete':len(rows)==4})
        print(json.dumps({k:row.get(k) for k in ['role','status','http_status','bytes','table_count','cell_count','two_table_parsers_equal','error_type']}),flush=True)
    received=sum(r['status']=='received' for r in rows)
    review={'status':'blocked_qualification','execution_completed':True,'received_originals':received,'requested_originals':4,
        'table_cells_observed':sum(r.get('cell_count',0) for r in rows),'source_ready_for_development':False,'candidate_designed':False,'new_accounts':0,'candidate_full_return':None,'deployment_qualified':False,
        'observed':f'Four frozenGETs completed;{received}originals received withrawresponse,tableandclockprojections. No completehousehold-surveyhistory ornewBaseprepare.',
        'explanation':'Fouroriginalsamples only establish source field andperiod inspection evidence. Allrequiredperiods,annual/quarterbasis,firstvisibleversions andactual44carrierpreparation remain unqualified.',
        'memory_application':app['memory_application'],'failure_boundary':'Noeconomicformula,returns,powerorA215candidate. Preserve annualself-consumption,aggregation,retail/creditpopulation differences,H65gapsandA214activitystop.',
        'reopen_condition':'Use the actual four captured originals and independent review to freeze the exact missing full-history field/clock scope or specific failed-URL recovery; no repeat of successfulsameURLbytes.',
        'next_action':'Independently review actual raw originals, tablecells, ownpublicationmetadata and annual/quarter survey definitions; then register a bounded complete-period source continuation justified by those bytes. Preserve allreceived originals andfailure receipts. Full actualinputs before economicdesign.'}
    write_json(OUT/'review.json',review)
    for name,obj in pf['code_refs'].items():assert file_hash(ROOT/name)==obj['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    bundle=s.freeze_tree(OUT);usage={'seconds':time.perf_counter()-started,'data_calls':4,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.finish(token,outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':review['explanation'],'next_action':review['next_action'],'resume_condition':review['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':prep,'history_ref':history,'usage':usage,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-household-survey-source.json';write_json(path,report);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}),flush=True)


if __name__=='__main__':run()
