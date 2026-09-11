"""Bounded new-route reopening of source55; never rerun a completed capture."""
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

from aer_treasury_calendar_source import Links, decode_html
import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'artifacts/aer-treasury-calendar-source-v1'
OUT = ROOT / 'artifacts/aer-treasury-calendar-source-v2'
PREP = ROOT / 'artifacts/aer-treasury-reopening-preparation-v1'
TRIAL = 'AER-TREASURY-CALENDAR-REOPENING-56'
DIRECTION = 'treasury-original-issuance-calendar-source-v2'
MAX_CALLS = 100
BYTE_CAP = 8 * 1024 * 1024
CALENDARS = [
    'https://zwgls.mof.gov.cn/ywgg/202603/t20260331_3986590.htm',
    'https://zwgls.mof.gov.cn/ywgg/202512/t20251231_3981011.htm',
    'https://zwgls.mof.gov.cn/ywgg/202511/t20251101_3975517.htm',
    'https://m.mof.gov.cn/czxw/202506/t20250630_3966837.htm',
    'https://bgt.mof.gov.cn/zhuantilanmu/rdwyh/czyw/202503/t20250331_3961091.htm',
    'http://zwgls.mof.gov.cn/ywgg/202511/t20251101_3975510.htm',
    'https://jx.mof.gov.cn/xxgk/tongzhitonggao/202410/t20241024_3946225.htm',
    'https://m.mof.gov.cn/czxw/202406/t20240627_3938202.htm',
    'https://jx.mof.gov.cn/xxgk/tongzhitonggao/202404/t20240410_3932492.htm',
    'https://m.mof.gov.cn/czxw/202312/t20231229_3924635.htm',
    'https://m.mof.gov.cn/czxw/202212/t20221229_3861338.htm',
    'https://m.mof.gov.cn/czxw/202209/t20220930_3844066.htm',
    'https://yn.mof.gov.cn/tongzhitonggao/202212/t20221216_3858612.htm',
    'https://m.mof.gov.cn/czxw/202203/t20220331_3800495.htm',
    'https://ah.mof.gov.cn/tongzhitonggao/202203/t20220303_3792351.htm',
    'https://m.mof.gov.cn/czxw/202103/t20210330_3678385.htm',
    'https://www.gov.cn/zhengce/zhengceku/2021-03/30/content_5596846.htm',
    'http://gks.mof.gov.cn/ztztz/guozaiguanli/gzfxgzdt/202106/t20210630_3727887.htm',
]
SEARCHES = [f'{y}年第{q}季度国债发行' for y, q in [
    (2021,'一'),(2021,'三'),(2021,'四'),(2022,'一'),(2022,'三'),(2023,'四'),(2024,'二'),(2024,'四')]]
SEEDS = [('calendar', url) for url in CALENDARS] + [
    ('attachment','https://www.gov.cn/zhengce/zhengceku/2021-03/30/5596846/files/31dbb281a39940ad920ab2e9c91b5b03.pdf'),
    ('index','https://czj.benxi.gov.cn/czdt/tzgg_103'),
] + [('index','https://search.mof.gov.cn/was5/web/search?' + urlencode({
    'channelid':295890,'searchword':q,'page':1,'perpage':50,'outlinepage':10})) for q in SEARCHES]


def ref(path):
    path = Path(path).resolve()
    return {'path':str(path),'sha256':file_hash(path)}


def official(url):
    p = urlsplit(url); h = p.hostname or ''
    return p.scheme in ['http','https'] and (h == 'mof.gov.cn' or h.endswith('.mof.gov.cn')
        or h in ['www.gov.cn','czj.benxi.gov.cn'])


def capture():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert state['lease'] is None and state['used']['trials']==55
    assert TRIAL not in state['trials'] and not OUT.exists() and not PREP.exists()
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-source.json')['handoff']['ledger_sha256']
    assert old['plan_allocation']=={'engineering':42,'research':14} and old['budget']['trials']==56
    PREP.mkdir(); write_json(PREP/'lane-before.json',before)
    # Same-source reopening retains the prior live history scan and exact contracts.
    history=ref(ROOT/'artifacts/aer-history-v22/artifact_bundle.json'); store.resolve(history['sha256'])
    previous=ref(OLD/'artifact_bundle.json'); store.resolve(previous['sha256'])
    write_json(PREP/'new-route-discovery.json',{'seeds':SEEDS,
        'basis':'Public official indexed pages and exact links, September11. Search engine publication age is not used as historical availability.',
        'third_party_link_discovery_only':'The2021Q3 original MOF URL was printed in a2021broker report; its contents have not been source-qualified.',
        'previous_result':read_json(OLD/'review.json'),'candidate_designed':False})
    m=deepcopy(old); m['plan_allocation']={'engineering':43,'research':13}
    revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Transfer final unused research slot to newly identified official source routes; total56 and every other resource/scientific boundary unchanged.'})
    after=ledger.status()['state']; write_json(PREP/'lane-after-revision.json',ledger.status())
    for k in ['used','trials','exposures','confirmations','rounds']: assert state[k]==after[k],k
    assert after['versions'][:-1]==state['versions'] and len(after['versions'])==len(state['versions'])+1
    assert after['active_version']==state['active_version']+1
    assert {k:v for k,v in old.items() if k!='plan_allocation'}=={k:v for k,v in m.items() if k!='plan_allocation'}
    write_json(PREP/'preservation.json',{'revision':revision,'used_preserved':True,'scientific_conditions_preserved':True})
    prep=store.freeze_tree(PREP)
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Same source question as55, reopened solely for newly identified official paths. No new economic mechanism.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Required quarter or unambiguous publication clock absent; calendar cannot certify actual auction.',
        'priority_reason':'New MOF debt-management/mobile and StateCouncil routes have concrete indexed pages.',
        'memory_query':'auction; 国债发行; 承销; bid-to-cover; 招标',
        'memory_application':'Reuse source55 historyv22 exact contracts and negative coverage. Prior failure and all economic definitions remain.',
        'history_refs':[history,previous,prep],
        'reopening':{'reason':'New official source routes after55 capture, preserved as separate bounded attempt.','evidence_refs':[previous,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Explicit source reopening before design.',
        'next_action':'Capture only frozen seeds and eligible calendar/attachment links, then audit bytes and clocks.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-06-30'},
        'expected':'New routes may repair17 unreadable quarter gaps; readiness requires original dates as well as readable files.',
        'falsifier':'Any of22 quarters missing or timing contradictory; do not infer actual issuance or returns.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Do separately identified official routes provide complete usable quarterly plan vintages?',
        'memory_application':'55 remains blocked_qualification; no formula, candidate target, or return ranking.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[history,previous,prep,ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'seeds':SEEDS,'follow_rule':'Official2021-2026 calendar titles; calendar pages follow only linkedPDF,DOC,DOCX,XLS,XLSX. No paging beyond frozen search seeds.',
            'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':67108864,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':0.25,
            'reuse_rule':'Existing55 same-URL raw files reused after SHA256 and NAS identity verification; no request.',
            'required_quarters':22,'capture_does_not_grant_readiness':True,
            'timing_rule':'Signed, webpage publication, retrieval and event clocks separate; absent or late publication cannot be backdated.',
            'scope_rule':'Plans only. Actual volume, allocation, payment, corrections and extraordinary issuance remain unqualified.'}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-treasury-reopening',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan); shutil.copyfile(__file__,OUT/Path(__file__).name)
    shutil.copyfile(ROOT/'tools/aer_treasury_calendar_source.py',OUT/'source55-parser-dependency.py')
    old_sources={r['url']:r for r in read_json(OLD/'capture-receipt.json')['sources'] if r.get('file')}
    queue=[{'kind':k,'url':u,'parent':None,'label':'seed'} for k,u in SEEDS]
    seen=set(); records=[]; received=0; calls=0
    while queue and calls<MAX_CALLS and received<67108864:
        item=queue.pop(0); url=urldefrag(item['url'])[0]
        if url in seen: continue
        seen.add(url); assert official(url)
        row={**item,'url':url,'captured_at':datetime.now(timezone.utc).isoformat()}; start=time.perf_counter()
        try:
            if url in old_sources:
                prior=old_sources[url]; source=OLD/prior['file']
                assert file_hash(source)==prior['sha256']; store.resolve(prior['sha256'])
                data=source.read_bytes(); row.update(final_url=prior['final_url'],content_type=prior['content_type'],
                    http_status=prior['http_status'],reuse_ref=ref(source),request_performed=False)
            else:
                calls+=1; row['request_performed']=True
                request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(request,timeout=20) as response:
                    assert official(response.url),'unexpected redirect domain'
                    data=response.read(min(BYTE_CAP,67108864-received)+1)
                    row.update(final_url=response.url,content_type=response.headers.get('Content-Type',''),http_status=response.status)
                assert len(data)<=BYTE_CAP and received+len(data)<=67108864,'source byte cap exceeded'
                received+=len(data)
            suffix=Path(urlsplit(row['final_url']).path).suffix.lower()
            suffix=suffix if suffix in ['.pdf','.doc','.docx','.xls','.xlsx'] else '.html'
            if data.lstrip().lower().startswith((b'<!doctype html',b'<html')): suffix='.html'
            target=OUT/'raw'/f'{len(records):03}{suffix}'; target.parent.mkdir(exist_ok=True); target.write_bytes(data)
            row.update(status='received',file=target.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(target))
            if suffix=='.html':
                text,encoding=decode_html(data,row['content_type']); page=Links(); page.feed(text); row['encoding']=encoding
                row['soft_error']=bool(re.search(r'您访问的页面不存在|页面不存在或已删除',text))
                decoded=OUT/'decoded'/f'{len(records):03}.txt'; decoded.parent.mkdir(exist_ok=True)
                decoded.write_text(''.join(page.text),encoding='utf-8')
                row['metadata']=re.findall(r'<meta\b[^>]+>',text,re.I)
                links=[]
                for link in page.links:
                    label=re.sub(r'\s+','',link['text']); child=urljoin(row['final_url'],link['href'])
                    if not official(child): continue
                    if re.search(r'202[1-6]年',label) and re.search(r'国债发行(?:计划|有关安排)',label) and not re.search(r'\.(pdf|docx?|xlsx?)(?:\?|$)',child,re.I):
                        links.append({'kind':'calendar','url':child,'parent':url,'label':label})
                    elif item['kind']=='calendar' and re.search(r'\.(?:pdf|docx?|xlsx?)(?:\?|$)',child,re.I):
                        links.append({'kind':'attachment','url':child,'parent':url,'label':label})
                row['discovered_links']=links; queue=links+queue
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-start; records.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':records,'calls':calls,'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','url','status','bytes','soft_error','error_type']},ensure_ascii=False),flush=True)
        time.sleep(0.25)
    print(json.dumps({'stage':'captured_awaiting_review','calls':calls,'received_bytes':received,'queued_remaining':len(queue)},ensure_ascii=False),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    execution=read_json(OUT/'execution.json'); review=read_json(OUT/'review.json'); receipt=read_json(OUT/'capture-receipt.json')
    assert review['candidate_returns'] is None and review['candidate_designed'] is False
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-treasury-calendar-reopening.json',result); print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['capture','finish']); a=p.parse_args()
    (capture if a.action=='capture' else finish)()
