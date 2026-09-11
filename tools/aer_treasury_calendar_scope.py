"""Source58: retain missing-HTML-link error and inspect the real Base end quarter."""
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
from aer_treasury_html import attachment_links
from aer_treasury_calendar_missing import key, ATTACH
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-calendar-source-v4'
PREP=ROOT/'artifacts/aer-treasury-scope-preparation-v1'
TRIAL='AER-TREASURY-CALENDAR-SCOPE-58'
DIRECTION='treasury-original-issuance-calendar-source-v4'
MAX_CALLS=60;BYTE_CAP=8*1024*1024;TOTAL_CAP=64*1024*1024
SEEDS=[
 ('calendar','https://zwgls.mof.gov.cn/ywgg/202606/t20260630_3992519.htm'),
 ('calendar','https://czj.benxi.gov.cn/czdt/tzgg/content_503744'),
 ('calendar','https://m.mof.gov.cn/czxw/202212/t20221229_3861338.htm'),
 *[('calendar',u) for u in [
 'https://m.mof.gov.cn/czxw/202506/t20250630_3966837.htm',
 'https://m.mof.gov.cn/czxw/202406/t20240627_3938202.htm',
 'https://m.mof.gov.cn/czxw/202312/t20231229_3924635.htm',
 'https://m.mof.gov.cn/czxw/202209/t20220930_3844066.htm',
 'https://m.mof.gov.cn/czxw/202203/t20220331_3800495.htm',
 'https://m.mof.gov.cn/czxw/202103/t20210330_3678385.htm']]]


def allowed(url):
    p=urlsplit(url);h=p.hostname or ''
    return p.scheme in ['http','https'] and (h=='mof.gov.cn' or h.endswith('.mof.gov.cn') or h=='czj.benxi.gov.cn')


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status();state=before['state'];m=ledger.mandate(state)
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-missing.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==57 and not OUT.exists() and not PREP.exists()
    assert m['budget']['trials']==60 and m['plan_allocation']=={'engineering':45,'research':15}
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    recall=ref(ROOT/'artifacts/aer-treasury-missing-preparation-v1/artifact_bundle.json')
    prior=[ref(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/artifact_bundle.json') for i in [1,2,3]]
    for r in [history,recall]+prior:store.resolve(r['sha256'])
    old_sources={};recovered=[]
    for i in [1,2,3]:
        root=ROOT/f'artifacts/aer-treasury-calendar-source-v{i}'
        for row in read_json(root/'capture-receipt.json')['sources']:
            if row.get('file'):old_sources.setdefault(key(row['url']),(root,row))
    for kind,url in SEEDS:
        if key(url) not in old_sources:continue
        root,row=old_sources[key(url)]
        if urlsplit(url).hostname!='m.mof.gov.cn':continue
        p=root/row['file'];assert file_hash(p)==row['sha256'];store.resolve(row['sha256'])
        text,_=decode_html(p.read_bytes(),row['content_type']);old=Links();old.feed(text)
        links=[l for l in attachment_links(text) if ATTACH.search(l['href'])]
        assert not old.links or not [l for l in old.links if ATTACH.search(l['href'])]
        assert len(links)==1
        recovered.append({'source_ref':ref(p),'url':url,'old_parser_attachment_count':0,'corrected_links':links})
    assert len(recovered)==6
    write_json(PREP/'parser-failure-and-scope.json',{'recovered_six_mobile_pages':recovered,
        'seeds':SEEDS,'source55_56_57_preserved':True,'actual_base_window':['2021-07-01','2026-07-16'],
        'original_source_inventory':['2021Q1','2026Q2'],'extended_inventory':['2021Q1','2026Q3'],
        'explanation':'The old HTML parser missed links stored in staticvar n strings. The original inventory also ended before the actualBase window. No strategy outcomes are involved.',
        'candidate_designed':False,'budget_revision':False})
    prep=store.freeze_tree(PREP)
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Explicit reopening for source-parser error and the omitted2026Q3 boundary, plus newly located2021Q1 government attachment page.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Original attachment, usable publication clock or full actualBase source coverage remains absent.',
        'priority_reason':'Six retained rawpages contain previously missed attachment links; exact2026Q3 and2021Q1 pages are newly located.',
        'memory_query':'国债发行','memory_application':'Reuse the fresh57 centralrecall and exactv22 contracts; correct parser findings without altering original raw evidence, charges or source verdicts.',
        'history_refs':[history,recall,prep]+prior,
        'reopening':{'reason':'Concrete parser failure and fullwindow inventory omission; no new economic mechanism.', 'evidence_refs':[prep]+prior}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Repair source discovery before design.',
        'next_action':'Read known static attachment literals without executing scripts; capture bounded links and final-quarter notice.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-07-16'},
        'expected':'Corrected extraction and exact newpages may fill original inventory and the2026Q3 boundary; no priorpublication certificate is presumed.',
        'falsifier':'Bytes, clock or actual required field remains missing; no candidate formula or outcomes.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Do retained static mobile attachments and new explicitquarter pages repair source availability through the real Base end?',
        'memory_application':'55-57 original source verdicts and all consumption retained. This source reopen records parser and inventory errors explicitly.',
        'diagnostic_code_ref':ref(__file__),
        'data_refs':[history,recall,prep,ref(ROOT/'tools/aer_treasury_html.py'),ref(ROOT/'tools/aer_treasury_calendar_source.py'),ref(ROOT/'tools/aer_treasury_calendar_missing.py')]+prior,
        'source_contract':{'seeds':SEEDS,'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':.25,
            'follow_rule':'Only directly linked document attachments fromfrozen calendarseeds, including literalvar n content passed todocument.write(n). NoJavaScript execution or pagedcrawl.',
            'mobile_attachment_route_hypothesis':'For each mobileattachment, also probe gks.mof.gov.cn/ztztz/guozaiguanli/gzfxgzdt/<same month>/<same basename>. This is an unverified routing hypothesis.',
            'reuse_rule':'Verify NAS and SHA256 then reuse55-57 same-host/path/query bytes acrossHTTP/HTTPS.',
            'scope_rule':'Inventory23quarters, actualBase overlaps21. Planned dates, ordinary/key-term, short-term, savings and special issuances remain separate; no actual auctions or quantities certified.',
            'timing_rule':'Do not infer earlier publication from directory or signature; no silent backdating of later mirrors.',
            'capture_does_not_grant_readiness':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-scope',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan)
    for name in [Path(__file__).name,'aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']:
        shutil.copyfile(ROOT/'tools'/name,OUT/name)
    queue=[{'kind':k,'url':u,'parent':None,'label':'seed'} for k,u in SEEDS]
    seen=set();records=[];calls=0;received=0
    while queue and calls<MAX_CALLS and received<TOTAL_CAP:
        item=queue.pop(0);url=urldefrag(item['url'])[0];identity=key(url)
        if identity in seen:continue
        seen.add(identity);assert allowed(url)
        row={**item,'url':url,'captured_at':datetime.now(timezone.utc).isoformat()};start=time.perf_counter()
        try:
            if identity in old_sources:
                root,prior_row=old_sources[identity];source=root/prior_row['file']
                assert file_hash(source)==prior_row['sha256'];store.resolve(prior_row['sha256']);data=source.read_bytes()
                row.update(final_url=prior_row['final_url'],content_type=prior_row['content_type'],http_status=prior_row['http_status'],
                    reuse_ref=ref(source),original_capture=prior_row['captured_at'],request_performed=False)
            else:
                calls+=1;row['request_performed']=True
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as response:
                    assert allowed(response.url),'unexpected redirect domain'
                    data=response.read(min(BYTE_CAP,TOTAL_CAP-received)+1)
                    row.update(final_url=response.url,content_type=response.headers.get('Content-Type',''),http_status=response.status)
                received+=len(data);assert len(data)<=BYTE_CAP and received<=TOTAL_CAP,'source bytecap exceeded'
            suffix=Path(urlsplit(row['final_url']).path).suffix.lower()
            suffix=suffix if suffix in ['.pdf','.doc','.docx','.xls','.xlsx'] else '.html'
            if data.lstrip().lower().startswith((b'<!doctype html',b'<html')):suffix='.html'
            target=OUT/'raw'/f'{len(records):03}{suffix}';target.parent.mkdir(exist_ok=True);target.write_bytes(data)
            row.update(status='received',file=target.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(target))
            if suffix=='.html':
                text,encoding=decode_html(data,row['content_type']);page=Links();page.feed(text);row['encoding']=encoding
                row['soft_error']=bool(re.search(r'您访问的页面不存在|页面不存在或已删除',text))
                decoded=OUT/'decoded'/f'{len(records):03}.txt';decoded.parent.mkdir(exist_ok=True)
                decoded.write_text(''.join(page.text),encoding='utf-8');row['metadata']=re.findall(r'<meta\b[^>]+>',text,re.I)
                links=[]
                if item['kind']=='calendar':
                    for link in attachment_links(text):
                        child=urljoin(row['final_url'],link['href'])
                        if not allowed(child) or not ATTACH.search(child):continue
                        links.append({'kind':'attachment','url':child,'parent':url,'label':link['text']})
                        if urlsplit(child).hostname=='m.mof.gov.cn':
                            p=urlsplit(child).path;tail=p.rsplit('/',2)[-2:]
                            derived='https://gks.mof.gov.cn/ztztz/guozaiguanli/gzfxgzdt/'+'/'.join(tail)
                            links.append({'kind':'attachment','url':derived,'parent':url,'label':link['text'],'unverified_route_hypothesis':True})
                row['discovered_links']=links;queue=links+queue
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-start;records.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':records,'calls':calls,'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','url','status','bytes','soft_error','error_type']},ensure_ascii=False),flush=True)
        time.sleep(.25)
    print(json.dumps({'stage':'captured_awaiting_review','calls':calls,'received_bytes':received,'queued_remaining':len(queue)}),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json');receipt=read_json(OUT/'capture-receipt.json')
    assert review['candidate_returns'] is None and review['candidate_designed'] is False
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-treasury-calendar-scope.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
