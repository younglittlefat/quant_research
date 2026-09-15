"""Source59: complete observed Unicode links and inspect explicit publication routes."""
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
from aer_treasury_html import attachment_links, wire_url
from aer_treasury_calendar_missing import key, ATTACH
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-calendar-source-v5'
PREP=ROOT/'artifacts/aer-treasury-encoding-preparation-v1'
TRIAL='AER-TREASURY-CALENDAR-ENCODING-59'
DIRECTION='treasury-original-issuance-calendar-source-v5'
MAX_CALLS=40;BYTE_CAP=8*1024*1024;TOTAL_CAP=64*1024*1024
BENXI='https://czj.benxi.gov.cn/czdt/tzgg/content_503744'
SEEDS=[('attachment','https://czj.benxi.gov.cn/Upload/czj/ContentManage/Article/File/2020/12/31/'+name) for name in [
 '附件1：2021年记账式附息国债发行计划表.pdf.pdf','附件2：2021年储蓄国债发行计划表.pdf.pdf','附件3：2021年第一季度国债发行计划表.pdf.pdf']]+[
 ('calendar','https://quotes.sina.com.cn/bond/view/announcement_show.php?id=19795158')]+[
 ('search','https://search.mof.gov.cn/was5/web/search?'+urlencode({'channelid':295890,
 'searchword':f'{y}年第{q}季度国债发行','page':1,'perpage':50,'outlinepage':10})) for y,q in [(2021,'四'),(2022,'三'),(2022,'四'),(2023,'一')]]
TITLE=re.compile(r'2021年第四季度|2022年第[三四]季度|2023年第一季度')


def allowed(url):
    p=urlsplit(url);h=p.hostname or ''
    return p.scheme in ['http','https'] and (h=='mof.gov.cn' or h.endswith('.mof.gov.cn') or
        h=='czj.benxi.gov.cn' or h.endswith('.sina.com.cn'))


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-scope.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==58 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials']==60 and old['plan_allocation']=={'engineering':45,'research':15}
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    recall=ref(ROOT/'artifacts/aer-treasury-missing-preparation-v1/artifact_bundle.json')
    prior=[ref(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/artifact_bundle.json') for i in [1,2,3,4]]
    for r in [history,recall]+prior:store.resolve(r['sha256'])
    failed=[r for r in read_json(ROOT/'artifacts/aer-treasury-calendar-source-v4/capture-receipt.json')['sources'] if r.get('error_type')=='UnicodeEncodeError']
    assert [r['url'] for r in failed]==[u for k,u in SEEDS if k=='attachment']
    for _,u in SEEDS:wire_url(u).encode('ascii')
    write_json(PREP/'encoding-and-clock-routes.json',{'seeds':SEEDS,'old_pretransmission_failures':failed,
        'reason':'Encode the observedIRIs to validASCII requesttargets; do not change documentidentity or infer source absence from a local encodingerror.',
        'clock_mirror_boundary':'Sina announcmentpage is a mirror for a governmentPDF; newsmetadata alone is not an originalMOF publication certificate.',
        'original_source_window_error_preserved':True,'candidate_designed':False})
    m=deepcopy(old);m['plan_allocation']={'engineering':46,'research':14}
    revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Transfer oneunused researchslot to correcting three knownURI failures and bounded publication-source inspection. Total60 and allresources/statistical conditions preserved.'})
    after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
    for k in ['used','trials','exposures','confirmations','rounds']:assert state[k]==after['state'][k],k
    assert after['state']['versions'][:-1]==state['versions'] and len(after['state']['versions'])==len(state['versions'])+1
    check=deepcopy(m);check['plan_allocation']=old['plan_allocation'];assert check==old
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'prior_consumption_and_scientific_conditions_preserved':True})
    prep=store.freeze_tree(PREP)
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Reopen only observedIRI encoding failures and explicit public-clock routes for retainedquarterly attachments.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Referenced bytes or explicit usable publication clock remains absent or contradictory.',
        'priority_reason':'Three observed attachmentrequests never reached the network because their paths were notURI-encoded.',
        'memory_query':'国债发行','memory_application':'57 fresh centralrecall and exactv22 contracts apply; preserve55-58 failures and source-only identity.',
        'history_refs':[history,recall,prep]+prior,
        'reopening':{'reason':'Known source-client failure and remaining timestamp evidence; no new economic hypothesis.','evidence_refs':[prep]+prior}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Complete the exact source-client repair before design.',
        'next_action':'Capture validURI forms and frozen clockdiscovery seeds, then inspect bytes and publicdate conflicts.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-07-16'},
        'expected':'Observed encodedlinks may complete23-quarter file inventory; publicationeligibility still needs explicit evidence.',
        'falsifier':'Required byte or publicationclock is absent, late or contradictory; do not infer it from path, filename or signature.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Can actual attachmentIRIs and newly specified publicrecords resolve the last bytegap and timinggaps?',
        'memory_application':'Keep the original three charged encodingfailures and every prior source result; no strategy definition or returnstudy.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[history,recall,prep]+prior+[
            ref(ROOT/'tools'/n) for n in ['aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']],
        'source_contract':{'seeds':SEEDS,'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':.25,
            'follow_rule':'Only four specifiedquarter calendar titles fromofficialsearch; from calendarpages only directly linkedPDF/DOC/DOCX/XLS/XLSX, including staticMOFvar n literals. NoJavaScript execution.',
            'reuse_rule':'SHA256 andNAS-verified55-58 same-host/path/query bytes reused acrossHTTP/HTTPS.',
            'encoding_rule':'Preserve originalIRI and store encodedrequestURL; never double-encode existingpercentescapes.',
            'scope_rule':'Inventory23quarters, actualBase21. Mirrors retain theiridentity; no firstpublication claim from newsheadlines. No actualauction or candidatetarget.',
            'capture_does_not_grant_readiness':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-encoding',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    for n in [Path(__file__).name,'aer_treasury_html.py','aer_treasury_calendar_source.py','aer_treasury_calendar_missing.py']:
        shutil.copyfile(ROOT/'tools'/n,OUT/n)
    old_sources={}
    for i in [1,2,3,4]:
        root=ROOT/f'artifacts/aer-treasury-calendar-source-v{i}'
        for row in read_json(root/'capture-receipt.json')['sources']:
            if row.get('file'):old_sources.setdefault(key(row['url']),(root,row))
    queue=[{'kind':k,'url':u,'parent':BENXI if k=='attachment' else None,'label':'seed'} for k,u in SEEDS]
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
            suffix=suffix if suffix in ['.pdf','.doc','.docx','.xls','.xlsx'] else '.html'
            if data.lstrip().lower().startswith((b'<!doctype html',b'<html')):suffix='.html'
            target=OUT/'raw'/f'{len(records):03}{suffix}';target.parent.mkdir(exist_ok=True);target.write_bytes(data)
            row.update(status='received',file=target.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(target))
            if suffix=='.html':
                try:text,encoding=decode_html(data,row['content_type'])
                except UnicodeDecodeError:
                    text=data.decode('gb18030');encoding='gb18030';row['encoding_fallback']='strict declareddecode failed; explicitGB18030 succeeded'
                page=Links();page.feed(text);row['encoding']=encoding
                row['soft_error']=bool(re.search(r'您访问的页面不存在|页面不存在或已删除',text))
                decoded=OUT/'decoded'/f'{len(records):03}.txt';decoded.parent.mkdir(exist_ok=True)
                decoded.write_text(''.join(page.text),encoding='utf-8');row['metadata']=re.findall(r'<meta\b[^>]+>',text,re.I)
                links=[]
                for link in attachment_links(text):
                    child=urljoin(row['final_url'],link['href']);label=re.sub(r'\s+','',link['text'])
                    if not allowed(child):continue
                    if item['kind']=='search' and TITLE.search(label) and '国债发行' in label and not ATTACH.search(child):
                        links.append({'kind':'calendar','url':child,'parent':url,'label':label})
                    elif item['kind']=='calendar' and ATTACH.search(child):
                        links.append({'kind':'attachment','url':child,'parent':url,'label':label})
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
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-treasury-calendar-encoding.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
