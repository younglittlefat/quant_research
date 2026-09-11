"""One bounded capture for six missing quarters; preserve source55/56 verbatim."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag, urlencode
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request

from aer_treasury_calendar_source import Links, decode_html, ref
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-calendar-source-v3'
PREP=ROOT/'artifacts/aer-treasury-missing-preparation-v1'
TRIAL='AER-TREASURY-CALENDAR-MISSING-57'
DIRECTION='treasury-original-issuance-calendar-source-v3'
MAX_CALLS=80
BYTE_CAP=8*1024*1024
TOTAL_CAP=64*1024*1024
MISSING=['2021Q1','2021Q3','2022Q2','2024Q1','2024Q3','2025Q3']
TITLE=re.compile(r'2021年(?:第[一三]季度|记账式附息国债)|2022年第二季度|2024年第[一三]季度|2025年第三季度')
ATTACH=re.compile(r'\.(?:pdf|docx?|xlsx?)(?:\?|$)',re.I)
SEARCHES=['2021年记账式附息国债、储蓄国债']+[
    f'{y}年第{q}季度国债发行' for y,q in [(2022,'二'),(2024,'一'),(2024,'三'),(2025,'三')]]
DERIVED=[('calendar','https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/'+tail) for tail in [
    '202203/t20220331_3800495.htm','202312/t20231229_3924635.htm','202406/t20240627_3938202.htm']]
SEEDS=[
    ('calendar','https://zwgls.mof.gov.cn/ywgg/202511/t20251101_3975516.htm'),
    ('calendar','https://www.cnfin.com/kx/detail/20210630/3203113_1.html'),
    ('attachment','https://czj.zhoukou.gov.cn/sitesources/czj/upfile/2021/01/1610589177375.pdf'),
    ('index','https://jx.mof.gov.cn/xxgk/tongzhitonggao/index_7.htm'),
]+[('search','https://search.mof.gov.cn/was5/web/search?'+urlencode({
    'channelid':295890,'searchword':q,'page':1,'perpage':50,'outlinepage':10})) for q in SEARCHES]+DERIVED


def allowed(url):
    p=urlsplit(url); h=p.hostname or ''
    return p.scheme in ['http','https'] and (h=='mof.gov.cn' or h.endswith('.mof.gov.cn') or
        h in ['czj.zhoukou.gov.cn','www.cnfin.com','f1.cnfin.com'])


def key(url):
    p=urlsplit(urldefrag(url)[0]); return (p.hostname,p.path,p.query)


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==56 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials']==56 and old['plan_allocation']=={'engineering':43,'research':13}
    PREP.mkdir(); write_json(PREP/'lane-before.json',before)
    for i,q in enumerate(['','国债发行']):
        run=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search',
            '--lane','adaptive_etf_rotation','--query',q,'--limit','8'],cwd=ROOT,
            capture_output=True,text=True,encoding='utf-8',check=True)
        result=json.loads(run.stdout); write_json(PREP/f'history-search-{i}.json',result)
        print(json.dumps({'history_query':q,'source':result['source'],
            'continuous_hits':len(result['continuous']['matches'])},ensure_ascii=False),flush=True)
    previous=[ref(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/artifact_bundle.json') for i in [1,2]]
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json')
    for r in previous+[history]:store.resolve(r['sha256'])
    write_json(PREP/'new-routes.json',{'seeds':SEEDS,'derived_unverified_routes':DERIVED,
        'missing_quarters':MISSING,'prior_readable_quarters':16,'required_quarters':22,
        'mirror_scope':'CNfin page and its linked f1.cnfin.com attachment are a provenance-preserving mirror; no original-publication certificate.',
        'candidate_designed':False,'prior_review':ref(ROOT/'reports/aer-treasury-calendar-review.json')})
    m=deepcopy(old);m['budget']['trials']=60;m['plan_allocation']={'engineering':45,'research':15}
    revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Four-plan bounded continuation after11 new readable quarters and concrete routes for remaining gaps; retain every prior consumption and scientific condition.'})
    after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
    for k in ['used','trials','exposures','confirmations','rounds']:assert state[k]==after['state'][k],k
    assert after['state']['versions'][:-1]==state['versions']
    assert len(after['state']['versions'])==len(state['versions'])+1
    assert after['state']['active_version']==state['active_version']+1
    expected=deepcopy(m);expected['budget']['trials']=56;expected['plan_allocation']=old['plan_allocation']
    assert expected==old
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],
        'used_trials_exposures_confirmations_rounds_preserved':True,'scientific_conditions_preserved':True})
    prep=store.freeze_tree(PREP)
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Same source question as55/56, only the six missing quarters and frozen alternative routes.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Missing readable quarter or unverified publication vintage; no inference of actual issuance.',
        'priority_reason':'Concrete new original attachment and official search routes after16/22 quarter coverage.',
        'memory_query':'国债发行','memory_application':'Fresh central recall plus exact historyv22; retain55/56 gaps and no new economic identity.',
        'history_refs':[history,prep]+previous,
        'reopening':{'reason':'New missing-quarter routes, preserved separately from completed55/56.', 'evidence_refs':[prep]+previous}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Source reopening before candidate design.',
        'next_action':'Capture frozen missing-quarter seeds and eligible attached originals, then inspect fields and clocks.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-06-30'},
        'expected':'New routes can improve readable-quarter coverage, without presuming original publication or realized issuance.',
        'falsifier':'Any required quarter or sufficient vintage remains missing; design prohibited.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Can six missing quarterly attachments and their publication clocks be reconstructed from new routes?',
        'memory_application':'Source55/56 are preserved, including failed requests, late timestamps and repeated protocol calls.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[history,prep,ref(ROOT/'tools/aer_treasury_calendar_source.py')]+previous,
        'source_contract':{'seeds':SEEDS,'derived_unverified_routes':DERIVED,'missing_quarters':MISSING,
            'follow_rule':'Only missing-quarter issuance-plan titles; from calendar pages only directly linked document attachments. No unregistered paging.',
            'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':0.25,
            'reuse_rule':'Reuse verified55/56 same-host/path/query regardless of http/https; all original clocks and provenance retained.',
            'timing_rule':'Publication, signed, retrieval and event dates separate. Mirror or migration date cannot establish earlier source availability.',
            'scope_rule':'Quarterly plans only; no actual auction volumes/results, no target construction or return evaluation.',
            'capture_does_not_grant_readiness':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-missing',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan);shutil.copyfile(__file__,OUT/Path(__file__).name)
    shutil.copyfile(ROOT/'tools/aer_treasury_calendar_source.py',OUT/'source55-parser-dependency.py')
    old_sources={}
    for i in [1,2]:
        root=ROOT/f'artifacts/aer-treasury-calendar-source-v{i}'
        for row in read_json(root/'capture-receipt.json')['sources']:
            if row.get('file'):old_sources.setdefault(key(row['url']),(root,row))
    queue=[{'kind':k,'url':u,'parent':None,'label':'seed'} for k,u in SEEDS]
    seen=set();records=[];received=0;calls=0
    while queue and calls<MAX_CALLS and received<TOTAL_CAP:
        item=queue.pop(0);url=urldefrag(item['url'])[0]; identity=key(url)
        if identity in seen:continue
        seen.add(identity);assert allowed(url)
        row={**item,'url':url,'captured_at':datetime.now(timezone.utc).isoformat(),
            'provenance':'news_mirror' if 'cnfin.com' in (urlsplit(url).hostname or '') else 'government'}
        start=time.perf_counter()
        try:
            if identity in old_sources:
                root,prior=old_sources[identity];source=root/prior['file']
                assert file_hash(source)==prior['sha256'];store.resolve(prior['sha256']);data=source.read_bytes()
                row.update(final_url=prior['final_url'],content_type=prior['content_type'],http_status=prior['http_status'],
                    reuse_ref=ref(source),original_capture=prior['captured_at'],request_performed=False)
            else:
                calls+=1;row['request_performed']=True
                request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(request,timeout=20) as response:
                    assert allowed(response.url),'unexpected redirect domain'
                    data=response.read(min(BYTE_CAP,TOTAL_CAP-received)+1)
                    row.update(final_url=response.url,content_type=response.headers.get('Content-Type',''),http_status=response.status)
                received+=len(data)
                assert len(data)<=BYTE_CAP and received<=TOTAL_CAP,'source byte cap exceeded'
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
                for link in page.links:
                    label=re.sub(r'\s+','',link['text']);child=urljoin(row['final_url'],link['href'])
                    if not allowed(child):continue
                    if TITLE.search(label) and '国债' in label and not ATTACH.search(child):
                        links.append({'kind':'calendar','url':child,'parent':url,'label':label})
                    elif item['kind']=='calendar' and ATTACH.search(child):
                        links.append({'kind':'attachment','url':child,'parent':url,'label':label})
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
    write_json(ROOT/'reports/aer-treasury-calendar-missing.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
