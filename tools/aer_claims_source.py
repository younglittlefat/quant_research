"""Source89: inspect actual DOL weekly-release routes and version boundaries."""
from copy import deepcopy
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit
import argparse
import json
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-claims-source-v1'
PREP=ROOT/'artifacts/aer-claims-source-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v34'
TRIAL='AER-CLAIMS-SOURCE-89'
DIRECTION='us-dol-weekly-claims-release-source'
HOSTS={'oui.doleta.gov','www.dol.gov'}
SEEDS=[
    ('archive','https://oui.doleta.gov/unemploy/claims_arch.asp'),
    ('newsroom_2021','https://www.dol.gov/newsroom/releases?agency=39&page=13&state=All&topic=132&year=all'),
    ('shutdown_notice','https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20251509.pdf'),
    ('revision_notice','https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20260435.pdf'),
    ('revision_release','https://www.dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20260478.pdf'),
    ('sample_20250515','https://oui.doleta.gov/press/2025/051525.pdf'),
    ('sample_20250925','https://oui.doleta.gov/press/2025/092525.pdf'),
    ('sample_20260115','https://oui.doleta.gov/press/2026/011526.pdf')]


def allowed(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname in HOSTS and p.username is None and p.password is None


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.current=None
    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        if tag=='a' and values.get('href'):
            self.current={'href':values['href'],'text':''}
    def handle_data(self,data):
        if self.current is not None: self.current['text']+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.current is not None:
            self.links.append(self.current); self.current=None


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before==read_json(HISTORY/'lane-before.json')
    assert before['sha256']=='9daaec07606a8f97819bc010d8f896808c68a80b2b18816c796563c46a75653e'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==88
    assert state['used']['attempts']==old['budget']['attempts']==87
    assert state['used']['data_calls']==old['budget']['data_calls']==2672
    assert old['plan_allocation']=={'engineering':71,'research':17}
    assert not OUT.exists() and not PREP.exists()
    preflight=ledger.preflight(); application=read_json(HISTORY/'history-application.json')
    assert application['query_count']==15 and not application['new_strategy_designed']
    history=store.freeze_tree(HISTORY); contract=ref(ROOT/'docs/adaptive-etf-claims-source.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json',before)
    write_json(PREP/'real-provider-preflight.json',preflight); write_json(PREP/'history-application.json',application)
    for path in [Path(__file__),Path(contract['path'])]: shutil.copyfile(path,PREP/path.name)
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',16)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':72,'research':17}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering plan/attempt and16requests after15central queries and discovered official DOL archive, shutdown and revision notices; preserve all old failures and scientific conditions.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']: assert state[key]==after['state'][key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],
        'budget_delta':{'trials':1,'attempts':1,'data_calls':16},'all_old_work_and_use_preserved':True,
        'all_other_ceilings_and_scientific_rules_unchanged':True})
    prep=store.freeze_tree(PREP); memory=application['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国失业保险原周报、公布时点与季调修订来源核对',
        'difference':'Separate official weekly labor-release archive; no cost/pairs or PMI-level economic formula reused.',
        'scope':{'assets':['513100.SH','513500.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Unavailable original periods, unclear weekly/time identity or revised history substituted for original release blocks readiness.',
        'priority_reason':'Observed official archive and concrete shutdown/revision counterexamples allow a bounded source test before any candidate design.',
        'memory_query':'initial claims','memory_application':memory,'history_refs':[history,prep]})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect exact official release sources before any A208 formula.',
        'next_action':'Capture fixed official seeds and limited directly linked 2021 releases; preserve omissions, revisions and release-time boundaries.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Archive metadata and representative original releases may establish a route for later complete-input validation; sparse inspection never qualifies data.',
        'falsifier':'Missing or conflicting period/vintage/publication evidence; latest revised API history used as prior known data.',
        'resources':{'seconds':1800.,'data_calls':16,'storage_bytes':67108864},
        'diagnostic_question':'Which original US weekly claims fields, release clocks, historical routes and revision/shutdown boundaries are actually available?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[history,prep,contract],
        'source_contract':{'seeds':SEEDS,'allowed_hosts':sorted(HOSTS),'max_logical_requests':16,
            'per_response_byte_cap':2097152,'total_raw_byte_cap':25165824,'timeout_seconds':20,'retries':0,
            'first_two_weekly_news_links':True,'max_pdf_links_per_news':2,'no_form_submission':True,
            'source_ready_for_development':False,'candidate_designed':False,'first_vintage_certified':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-claims-source',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    redirects=[]
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            assert allowed(newurl),'Unexpected redirect host'
            redirects.append({'from':req.full_url,'to':newurl,'code':code})
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(RestrictedRedirect()); rows=[]; received=0; seen=set()
    queue=[{'kind':kind,'url':url,'parent':None} for kind,url in SEEDS]
    while queue and len(rows)<16:
        item=queue.pop(0); url=item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); started=time.perf_counter(); redirect_start=len(redirects)
        row={**item,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/pdf'})
            with opener.open(request,timeout=20) as response:
                raw=response.read(2097153)
                row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                    http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw); path=OUT/'raw'/f'{len(rows):03}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw))
            assert len(raw)<=2097152 and received<=25165824
            row['status']='received'
            if item['kind'] in ['newsroom_2021','weekly_news']:
                parser=Links(); parser.feed(raw.decode('utf-8'))
                links=[{**link,'url':urljoin(row['final_url'],link['href'])} for link in parser.links]
                selected=[]
                for link in links:
                    candidate=link['url']
                    if not allowed(candidate) or candidate in [r['url'] for r in selected]: continue
                    match=('unemployment insurance weekly claims' in ' '.join(link['text'].lower().split())
                        if item['kind']=='newsroom_2021' else urlsplit(candidate).path.lower().endswith('.pdf'))
                    if match and candidate!='https://www.dol.gov/ui/data.pdf': selected.append(link)
                    if len(selected)==2: break
                row['selected_visible_links']=selected
                for link in selected: queue.append({'kind':'weekly_news' if item['kind']=='newsroom_2021' else 'weekly_pdf',
                    'url':link['url'],'parent':{'url':row['final_url'],'sha256':row['sha256'],'anchor_text':link['text']}})
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-started; row['redirects']=redirects[redirect_start:]; rows.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':rows,'calls':len(rows),'logical_request_definition':True,
            'redirects':redirects,'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','status','bytes','error_type']}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    execution=read_json(OUT/'execution.json'); review=read_json(OUT/'review.json'); receipt=read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-claims-source.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'result':review,'evidence_ref':bundle,'handoff':summary['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','finish']); args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
