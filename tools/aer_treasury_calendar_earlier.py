"""Source60: inspect four observed publication routes and their direct documents."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
import argparse
import json
import re
import shutil
import time
import urllib.request

from aer_treasury_calendar_source import Links, decode_html, ref
from aer_treasury_html import attachment_links, wire_url, DocumentMedia
from aer_treasury_calendar_missing import key, ATTACH
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-calendar-source-v6'
PREP=ROOT/'artifacts/aer-treasury-earlier-preparation-v1'
TRIAL='AER-TREASURY-CALENDAR-EARLIER-60'
DIRECTION='treasury-original-issuance-calendar-source-v6'
MAX_CALLS=24;BYTE_CAP=8*1024*1024;TOTAL_CAP=64*1024*1024
SEEDS=[
    ('article','https://www.cnfin.com/kx/detail/20220701/3652370_1.html'),
    ('article','https://www.cnfin.com/zs-lb/detail/20221008/3722155_1.html'),
    ('wrapper','http://file.finance.sina.com.cn/211.154.219.97:9494/MRGG/BOND/2021/2021-9/2021-09-30/19794947.HTML'),
    ('calendar','https://m.mof.gov.cn/tzgg/202204/t20220429_3807723.htm')]


def allowed(url):
    p=urlsplit(url);h=p.hostname or ''
    return p.scheme in ['http','https'] and (h=='mof.gov.cn' or h.endswith('.mof.gov.cn') or
        h=='cnfin.com' or h.endswith('.cnfin.com') or h.endswith('.sina.com.cn'))


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-source-completion-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==59 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials']==60 and old['plan_allocation']=={'engineering':46,'research':14}
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    recall=ref(ROOT/'artifacts/aer-treasury-missing-preparation-v1/artifact_bundle.json')
    prior=[ref(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/artifact_bundle.json') for i in range(1,6)]
    for r in [history,recall]+prior:store.resolve(r['sha256'])
    parent=ROOT/'artifacts/aer-treasury-calendar-source-v5/raw/003.html'
    assert SEEDS[2][1] in parent.read_bytes().decode('gb18030')
    for _,u in SEEDS:wire_url(u).encode('ascii');assert allowed(u)
    write_json(PREP/'earlier-clock-routes.json',{'seeds':SEEDS,'sina_parent_ref':ref(parent),
        'discovery':'Two CNfin articles explicitly reproduce government tables; one Sina government-document wrapper is directly linked by the retained announcement. The MOF annual plan is a separately identified document.',
        'boundary':'Compare every copied table against retained quarterly originals; do not infer source availability from headlines, filenames or signed dates. Annual plans remain annual plans.',
        'candidate_designed':False})
    m=deepcopy(old);m['plan_allocation']={'engineering':47,'research':13}
    revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Transfer the final unused research slot to bounded inspection of four observed earlier-clock routes. Total60 and all other resources/statistical conditions preserved.'})
    after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
    for k in ['used','trials','exposures','confirmations','rounds']:assert state[k]==after['state'][k],k
    assert after['state']['versions'][:-1]==state['versions'] and len(after['state']['versions'])==len(state['versions'])+1
    check=deepcopy(m);check['plan_allocation']=old['plan_allocation'];assert check==old
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'prior_consumption_and_scientific_conditions_preserved':True})
    prep=store.freeze_tree(PREP)
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Four newly observed publication routes: government tables reproduced as CNfin images, a directly linked Sina document wrapper and a MOF annual plan.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Copied table differs from retained original, clock is still late or document is unavailable.',
        'priority_reason':'Government tables on earlier articles may resolve specific late-mirror clocks without backdating any retained file.',
        'memory_query':'国债发行','memory_application':'The source57 central recall and exact v22 contracts still apply to this same source reopening; retain source55-59 and all old failures.',
        'history_refs':[history,recall,prep]+prior,
        'reopening':{'reason':'New directly observed routes for unresolved timing; no economic hypothesis.','evidence_refs':[prep]+prior}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect the four exact document routes before strategy design.',
        'next_action':'Capture static article images and directly linked documents, compare content and explicit clocks.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-07-16'},
        'expected':'Earlier mirrored government tables may improve publication evidence for2021Q4/2022Q3/2022Q4; the annual2022 source remains separate.',
        'falsifier':'Missing or inconsistent document or late publication clock; never replace realized issuance with an original plan.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Do these four concrete routes supply earlier observable government-table contents with explicit publication clocks?',
        'memory_application':'Source-only reopening; no candidate formula, returns, parameter search or old failure refund.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[history,recall,prep]+prior+[
            ref(ROOT/'tools'/n) for n in ['aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']],
        'source_contract':{'seeds':SEEDS,'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':.25,
            'follow_rule':'Only directPDF/DOC/DOCX/XLS/XLSX links from the four seeds, including staticMOFvar n; CNfin img src/data-src only inside xhcj_detail_main; Sina iframe/object/embed only directly staticPDF URLs. No recursiveHTML discovery or JavaScript execution.',
            'allowed_hosts':'mof.gov.cn and subdomains; cnfin.com and subdomains; sina.com.cn subdomains.',
            'reuse_rule':'NAS/SHA256 verified55-59 same-host/path/query bytes only; never repeat received identical URLs.',
            'encoding_rule':'wire_url preserves observedIRI and encodes once.',
            'scope_rule':'Mirrored government tables remain mirrors; compare fullcontents before associating clocks. Annual/quarterly and planned/actual remain distinct.',
            'capture_does_not_grant_readiness':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-earlier',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    for n in [Path(__file__).name,'aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']:
        shutil.copyfile(ROOT/'tools'/n,OUT/n)
    old_sources={}
    for i in range(1,6):
        root=ROOT/f'artifacts/aer-treasury-calendar-source-v{i}'
        for row in read_json(root/'capture-receipt.json')['sources']:
            if row.get('file'):old_sources.setdefault(key(row['url']),(root,row))
    queue=[{'kind':k,'url':u,'parent':None,'label':'seed'} for k,u in SEEDS]
    seen=set();records=[];calls=0;received=0
    while queue and calls<MAX_CALLS and received<TOTAL_CAP:
        item=queue.pop(0);url=urldefrag(item['url'])[0];identity=key(url)
        if identity in seen:continue
        seen.add(identity);assert allowed(url)
        row={**item,'url':url,'captured_at':datetime.now(timezone.utc).isoformat()};start=time.perf_counter()
        try:
            if identity in old_sources:
                root,prior_row=old_sources[identity];p=root/prior_row['file']
                assert file_hash(p)==prior_row['sha256'];store.resolve(prior_row['sha256']);data=p.read_bytes()
                row.update(final_url=prior_row['final_url'],content_type=prior_row['content_type'],http_status=prior_row['http_status'],
                    reuse_ref=ref(p),original_capture=prior_row['captured_at'],request_performed=False)
            else:
                row['request_url']=wire_url(url);calls+=1;row['request_performed']=True
                with urllib.request.urlopen(urllib.request.Request(row['request_url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as response:
                    assert allowed(response.url),'unexpected redirect domain'
                    data=response.read(min(BYTE_CAP,TOTAL_CAP-received)+1)
                    row.update(final_url=response.url,content_type=response.headers.get('Content-Type',''),http_status=response.status)
                received+=len(data);assert len(data)<=BYTE_CAP and received<=TOTAL_CAP,'source bytecap exceeded'
            suffix=Path(urlsplit(row['final_url']).path).suffix.lower()
            suffix=suffix if suffix in ['.pdf','.doc','.docx','.xls','.xlsx','.png','.jpg','.jpeg','.gif','.webp'] else '.html'
            if data.startswith(b'%PDF'):suffix='.pdf'
            elif data.lstrip().lower().startswith((b'<!doctype html',b'<html')):suffix='.html'
            target=OUT/'raw'/f'{len(records):03}{suffix}';target.parent.mkdir(exist_ok=True);target.write_bytes(data)
            row.update(status='received',file=target.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(target))
            if suffix=='.html':
                try:html,encoding=decode_html(data,row['content_type'])
                except UnicodeDecodeError:html=data.decode('gb18030');encoding='gb18030'
                page=Links();page.feed(html);media=DocumentMedia();media.feed(html);row['encoding']=encoding
                row['soft_error']=bool(re.search(r'您访问的页面不存在|页面不存在或已删除',html))
                decoded=OUT/'decoded'/f'{len(records):03}.txt';decoded.parent.mkdir(exist_ok=True)
                decoded.write_text(''.join(page.text),encoding='utf-8');row['metadata']=re.findall(r'<meta\b[^>]+>',html,re.I)
                links=[]
                if item['kind'] in ['article','calendar','wrapper']:
                    for link in attachment_links(html):
                        child=urljoin(row['final_url'],link['href'])
                        if allowed(child) and ATTACH.search(child):links.append({'kind':'attachment','url':child,'parent':url,'label':link['text']})
                for value in media.images if item['kind']=='article' else []:
                    child=urljoin(row['final_url'],value)
                    if allowed(child):links.append({'kind':'table_image','url':child,'parent':url,'label':'article img'})
                for value in media.documents if item['kind']=='wrapper' else []:
                    child=urljoin(row['final_url'],value)
                    if allowed(child):links.append({'kind':'attachment','url':child,'parent':url,'label':'static PDF container'})
                row['discovered_links']=links;queue=links+queue
        except Exception as exc:row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-start;records.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':records,'calls':calls,'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','url','status','bytes','soft_error','error_type']},ensure_ascii=False),flush=True)
        time.sleep(.25)
    print(json.dumps({'stage':'captured_awaiting_review','calls':calls,'received_bytes':received,'queued_remaining':len(queue)}),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json');receipt=read_json(OUT/'capture-receipt.json')
    assert review['candidate_returns'] is None and review['candidate_designed'] is False
    assert review.get('status') in ['inconclusive','blocked_qualification'], 'Declare source insufficiency before completing the diagnostic'
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running', 'Do not repeat a completed finish after convergence failure'
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-treasury-calendar-earlier.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
