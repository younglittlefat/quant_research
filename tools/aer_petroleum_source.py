"""Source95: inspect original EIA petroleum releases and carrier boundaries."""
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
OUT=ROOT/'artifacts/aer-petroleum-source-v1'
PREP=ROOT/'artifacts/aer-petroleum-source-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v36'
TRIAL='AER-PETROLEUM-SOURCE-95'
DIRECTION='us-eia-weekly-petroleum-original-source'
HOSTS={'www.eia.gov','dataclouds.cninfo.com.cn'}
SAMPLES=[
 ('sample_20210630','https://www.eia.gov/petroleum/supply/weekly/archive/2021/2021_06_30/wpsr_2021_06_30.php'),
 ('sample_20220617_delayed','https://www.eia.gov/petroleum/supply/weekly/archive/2022/2022_06_17_data/wpsr_2022_06_17_data.php'),
 ('sample_20220629','https://www.eia.gov/petroleum/supply/weekly/archive/2022/2022_06_29/wpsr_2022_06_29.php'),
 ('sample_20231103_delayed','https://www.eia.gov/petroleum/supply/weekly/archive/2023/2023_11_03_data/wpsr_2023_11_03_data.php'),
 ('sample_20231115','https://www.eia.gov/petroleum/supply/weekly/archive/2023/2023_11_15/wpsr_2023_11_15.php'),
 ('sample_20260715','https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_07_15/wpsr_2026_07_15.php')]
SEEDS=[
 ('archive','https://www.eia.gov/petroleum/supply/weekly/archive/'),
 ('schedule','https://www.eia.gov/petroleum/supply/weekly/schedule.php'),
 ('carrier_contract','https://dataclouds.cninfo.com.cn/sjother/fund/2025/20250319/ba436bf94a03491e8f30ec6797f0cf20.pdf')]+SAMPLES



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
    assert before['sha256']=='ac9ee967dc3b21d38b51da729e16f4c769934671a63d5e2b7085b02fdc21209b'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==94
    assert state['used']['attempts']==old['budget']['attempts']==93
    assert state['used']['data_calls']==old['budget']['data_calls']==2972
    assert old['plan_allocation']=={'engineering':76,'research':18}
    assert not OUT.exists() and not PREP.exists()
    preflight=ledger.preflight(); application=read_json(HISTORY/'history-application.json')
    assert application['query_count']==14 and not application['new_strategy_designed']
    history=store.freeze_tree(HISTORY); contract=ref(ROOT/'docs/adaptive-etf-petroleum-source.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json',before)
    write_json(PREP/'real-provider-preflight.json',preflight); write_json(PREP/'history-application.json',application)
    prior_root=ROOT/'artifacts/aer-claims-input-v1'; prior_source=ref(prior_root/'artifact_bundle.json')
    prior_manifest=read_json(store.resolve(prior_source['sha256']))
    market_proof=[]
    for name in ['daily-validation.json','market-input-check.json']:
        obj=prior_manifest['files'][name]; actual=store.resolve(obj['sha256'])
        assert actual.read_bytes()==(prior_root/name).read_bytes()
        market_proof.append({'file':name,'sha256':obj['sha256'],'actual_nas_bytes_equal':True})
    write_json(PREP/'prior-market-proof.json',{'source93_ref':prior_source,'members':market_proof,
        'scope':'Previously validated real43-carrier market input only; petroleum source is not admitted.'})
    for path in [Path(__file__),Path(contract['path'])]: shutil.copyfile(path,PREP/path.name)
    mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',24),('storage_bytes',33554432)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':77,'research':18}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    assert mandate['budget']['seconds']==old['budget']['seconds']
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'One bounded engineering plan/attempt,24requests and32MiB storage after14central queries and exact primary archive/delayed-release/carrier discovery; preserve all old usage, failures and scientific conditions.'})
    after=ledger.status(); write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']: assert state[key]==after['state'][key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],
        'budget_delta':{'trials':1,'attempts':1,'data_calls':24,'storage_bytes':33554432},'all_old_work_and_use_preserved':True,
        'all_other_ceilings_and_scientific_rules_unchanged':True})
    prep=store.freeze_tree(PREP); memory=application['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'EIA美国石油原周报、延期发布日期及载体来源核对',
        'difference':'Original petroleum stock source only; no metal inventory, metal curve, PMI or preannouncement surprise rule reused.',
        'scope':{'assets':['159981.SZ','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Unavailable original stock tables, ambiguous statistical/release identity, rounding/unit conflicts or incomplete carrier evidence block readiness.',
        'priority_reason':'Observed EIA archive and two duplicate-date delayed releases permit a bounded source inspection before complete inputs and any strategy design.',
        'memory_query':'EIA','memory_application':memory,'history_refs':[history,prep]})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect exact official release sources before any A209 formula.',
        'next_action':'Capture fixed official seeds and six directly linked original CSV/PDF pairs; preserve units, vintages and delayed release identities.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Archive metadata and representative original releases may establish a route for later complete-input validation; sparse inspection never qualifies data.',
        'falsifier':'Missing or conflicting period/vintage/publication evidence; latest revised API history used as prior known data.',
        'resources':{'seconds':1800.,'data_calls':24,'storage_bytes':67108864},
        'diagnostic_question':'Which original petroleum stock fields, release identities, units, archive links and carrier boundaries are actually supported?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':[history,prep,contract,prior_source],
        'source_contract':{'seeds':SEEDS,'allowed_hosts':sorted(HOSTS),'max_logical_requests':24,
            'per_response_byte_cap':8388608,'total_raw_byte_cap':25165824,'timeout_seconds':20,'retries':0,
            'fixed_sample_pages':6,'max_csv_and_pdf_per_sample':1,'no_form_submission':True,
            'source_ready_for_development':False,'candidate_designed':False,'first_vintage_certified':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-petroleum-source',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    provenance=OUT/'provenance'; provenance.mkdir()
    shutil.copytree(HISTORY,provenance/'history'); shutil.copytree(PREP,provenance/'preparation')
    redirects=[]
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            redirects.append({'from':req.full_url,'to':newurl,'code':code,'allowed':allowed(newurl)})
            assert allowed(newurl),'Unexpected redirect host'
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(RestrictedRedirect()); rows=[]; received=0; seen=set()
    queue=[{'kind':kind,'url':url,'parent':None} for kind,url in SEEDS]
    while queue and len(rows)<24:
        item=queue.pop(0); url=item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); started=time.perf_counter(); redirect_start=len(redirects)
        row={**item,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,text/csv,application/pdf'})
            with opener.open(request,timeout=20) as response:
                raw=response.read(8388609)
                row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                    http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw); path=OUT/'raw'/f'{len(rows):03}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw))
            assert len(raw)<=8388608 and received<=25165824
            row['status']='received'
            if item['kind'].startswith('sample_'):
                parser=Links(); parser.feed(raw.decode('utf-8'))
                selected=[]
                for extension in ['csv','pdf']:
                    matches=[]
                    for link in parser.links:
                        candidate=urljoin(row['final_url'],link['href'])
                        if allowed(candidate) and urlsplit(candidate).path.lower().endswith('/table1.'+extension):
                            if candidate not in [r['url'] for r in matches]: matches.append({**link,'url':candidate})
                    assert len(matches)<=1,'Ambiguous original Table1 links'
                    if matches:
                        link=matches[0]; selected.append(link)
                        queue.append({'kind':'table1_'+extension,'url':link['url'],
                            'sample_kind':item['kind'],'parent':{'url':row['final_url'],'sha256':row['sha256'],'anchor_text':link['text']}})
                row['selected_visible_links']=selected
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
    assert review['status']=='blocked_qualification'
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    summary={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-petroleum-source.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'result':review,'evidence_ref':bundle,'handoff':summary['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['capture','finish']); args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
