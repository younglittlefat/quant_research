"""Source61: follow exact remaining clock routes and explicitly classify source60."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag, urlencode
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
OUT=ROOT/'artifacts/aer-treasury-calendar-source-v7'
PREP=ROOT/'artifacts/aer-treasury-clock-preparation-v1'
TRIAL='AER-TREASURY-CALENDAR-CLOCK-61'
DIRECTION='treasury-original-issuance-calendar-source-v7'
MAX_CALLS=24;BYTE_CAP=8*1024*1024;TOTAL_CAP=64*1024*1024
CHINABOND='https://www.chinabond.com.cn/xxpl/ywzc_fxyfxdh/fxyfxdh_zqzl/zqzl_gz/gz_cxs/cxs_fxjh/202307/t20230717_853480289.html'
SEEDS=[('calendar',CHINABOND),
    ('attachment',urljoin(CHINABOND,'./P020230717525488009943.docx'))]+[
    ('search','https://search.mof.gov.cn/was5/web/search?'+urlencode({'channelid':295890,
        'searchword':f'{y}年第{q}季度国债发行','page':1,'perpage':50,'outlinepage':10}))
    for y,q in [(2021,'四'),(2022,'二'),(2024,'四'),(2025,'四')]]
TITLE=re.compile(r'2021年第四季度|2022年第二季度|2024年第四季度|2025年第四季度')


def allowed(url):
    p=urlsplit(url);h=p.hostname or ''
    return p.scheme in ['http','https'] and (h=='mof.gov.cn' or h.endswith('.mof.gov.cn') or
        h=='cnfin.com' or h.endswith('.cnfin.com') or h.endswith('.sina.com.cn') or h=='chinabond.com.cn' or h.endswith('.chinabond.com.cn'))


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    current=ledger.status();assert not OUT.exists()
    # The initial source61 preparation already revised the mandate and is frozen.
    before=read_json(PREP/'lane-before.json');after=read_json(PREP/'lane-after-revision.json')
    assert current==after, 'Resume only the exact persisted revision; never append another budget tranche'
    state=before['state'];old=ledger.mandate(state);m=ledger.mandate(after['state'])
    assert state['used']['trials']==60 and after['state']['lease'] is None
    assert after['state']['mode']=='broad_search'
    assert m['budget']['trials']==64 and m['plan_allocation']=={'engineering':49,'research':15}
    for k in ['used','trials','exposures','confirmations','rounds']:assert state[k]==after['state'][k],k
    assert after['state']['versions'][:-1]==state['versions']
    check=deepcopy(m);check['plan_allocation']=old['plan_allocation'];check['budget']['trials']-=4;check['budget']['attempts']-=4;assert check==old
    prior=[ref(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/artifact_bundle.json') for i in range(1,7)]
    prep=ref(PREP/'artifact_bundle.json');startup=store.freeze_tree(ROOT/'artifacts/aer-treasury-clock-startup-v1')
    for r in prior+[prep,startup]:store.resolve(r['sha256'])
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Explicit reopening after mandate revision: follow exact ChinaBond document route and remaining clock searches; classify source60 insufficiency without editing its original outcome.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Attachment identity or public clock remains unknown/late.',
        'priority_reason':'107 original table rows match earlier government-table images and a new original document route is observed.',
        'memory_query':'国债发行','memory_application':'Source57 recall and v22 exact contracts continue to apply. All source60 outcome bytes and rejected convergence, plus source61 pre-plan mode error, remain archived.',
        'history_refs':[prep,startup]+prior,
        'reopening':{'reason':'New exact route and required explicit qualification; no new economic mechanism.','evidence_refs':[prep,startup]+prior}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect exact remaining publication routes under the already revised mandate.',
        'next_action':'Capture bounded links, compare full documents, and state insufficiency before diagnostic completion.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-07-16'},
        'expected':'The exact ChinaBond route may bind2021Q4 bytes to the old announcement. Other explicit search titles may improve clocks. Explicit source-insufficiency status permits valid administrative convergence.',
        'falsifier':'Any file differs or clock remains late/ambiguous. Do not infer readiness from a migrated path, signature or headline.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Can the exact remaining publication routes resolve earlier document availability, and what is the explicit qualification state of completed source60?',
        'memory_application':'Explicit source reopening after revision, with60 unchanged. Reuse source57 history recall and v22 exact contracts; do not create an economic direction or refund previous work.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[prep,startup]+prior+[
            ref(ROOT/'tools'/n) for n in ['aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']],
        'source_contract':{'seeds':SEEDS,'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':.25,
            'follow_rule':'Only four exact quartertitles from MOF search; from calendar pages only directly linkedPDF/DOC/DOCX/XLS/XLSX including staticMOFvar n. Explicit ChinaBond marker route is frozen as a hypothesis, not assumed real. No arbitraryHTML recursion or JavaScript execution.',
            'reuse_rule':'NAS/SHA256 verified55-60 same-host/path/query bytes only.',
            'scope_rule':'Observed publication dates, original signature dates and migrated attachment paths remain distinct; no source completeness from absence of links. This plan also records the missing classification for60 without changing its outcome.',
            'capture_does_not_grant_readiness':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-clock',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    for n in [Path(__file__).name,'aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']:
        shutil.copyfile(ROOT/'tools'/n,OUT/n)
    old_sources={}
    for i in range(1,7):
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
                if item['kind'] in ['search','article','calendar','wrapper']:
                    for link in attachment_links(html):
                        child=urljoin(row['final_url'],link['href'])
                        if not allowed(child):continue
                        label=re.sub(r'\s+','',link['text'])
                        if item['kind']=='search' and TITLE.search(label) and '国债发行' in label and not ATTACH.search(child):
                            links.append({'kind':'calendar','url':child,'parent':url,'label':label})
                        elif item['kind']!='search' and ATTACH.search(child):
                            links.append({'kind':'attachment','url':child,'parent':url,'label':label})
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
    write_json(ROOT/'reports/aer-treasury-calendar-clock.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
