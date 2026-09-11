"""Capture official Treasury calendar sources before any economic design."""
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
import argparse
import json
import re
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'artifacts/aer-history-v22'
OUT = ROOT / 'artifacts/aer-treasury-calendar-source-v1'
TRIAL = 'AER-TREASURY-CALENDAR-SOURCE-55'
DIRECTION = 'treasury-original-issuance-calendar-source'
MAX_CALLS = 100
BYTE_CAP = 8 * 1024 * 1024
SEEDS = [
    ('index','https://gks.mof.gov.cn/ztztz/guozaiguanli/gzfxgzdt/'),
    *[('index','https://www.mof.gov.cn/gp/xxgkml/gks/index'+(f'_{i}' if i else '')+'.htm') for i in range(15)],
    ('calendar','https://czj.zhoukou.gov.cn/sitesources/czj/page_pc/dtyw/tzgg1/articleF4A5854D85194523B8C061D319048E07.html'),
    ('calendar','https://hn.mof.gov.cn/zt/fwdbwy/202310/t20231010_3910331.htm'),
    ('calendar','https://jsz.mof.gov.cn/zhengcefagui/202112/t20211208_3772940.htm'),
]


def ref(path):
    path = Path(path).resolve()
    return {'path':str(path),'sha256':file_hash(path)}


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.current=None; self.text=[]

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'a':
            a=dict(attrs); self.current={'href':a.get('href',''),'text':a.get('title','')}

    def handle_data(self, data):
        self.text.append(data)
        if self.current is not None: self.current['text'] += data

    def handle_endtag(self, tag):
        if tag.lower() == 'a' and self.current is not None:
            self.links.append(self.current); self.current=None


def official(url):
    parts=urlsplit(url); host=parts.hostname or ''
    return parts.scheme in ['http','https'] and (host == 'mof.gov.cn' or host.endswith('.mof.gov.cn') or host == 'czj.zhoukou.gov.cn')


def decode_html(data, content_type):
    declared=re.search(r'charset\s*=\s*[\"\']?([\w-]+)',data[:4096].decode('ascii',errors='ignore'),re.I)
    header=re.search(r'charset=([\w-]+)',content_type or '',re.I)
    enc=(declared or header).group(1) if declared or header else 'utf-8'
    if enc.lower() in ['gb2312','gbk']:enc='gb18030'
    return data.decode(enc),enc


def capture():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    original=read_json(HISTORY/'lane-before.json'); before=original['state']
    current=ledger.status(); old=deepcopy(ledger.mandate(before))
    assert current['state']['lease'] is None and current['state']['used']['trials']==54
    assert TRIAL not in current['state']['trials'] and not OUT.exists()
    assert old['plan_allocation']=={'engineering':41,'research':15} and old['budget']['trials']==56
    m=deepcopy(old);m['plan_allocation']={'engineering':42,'research':14}
    preparation=ROOT/'artifacts/aer-treasury-source-preparation-v1'
    if current==original:
        history=store.freeze_tree(HISTORY)
        revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
            'reason':'Transfer one unused research slot to a bounded official Treasury source capture before design. Total56, all other budgets, scientific criteria and old consumption preserved.'})
    else:
        assert current==read_json(preparation/'state-after-initial-revision.json'), 'unexpected preparation state'
        assert ledger.mandate(current['state'])==m
        history=ref(HISTORY/'artifact_bundle.json');store.resolve(history['sha256'])
        revision={'resumed_existing_revision':True,'ledger_sha256':current['sha256'],
            'preparation_ref':store.freeze_tree(preparation)}
    after=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:
        assert before[key]==after[key],key
    assert after['versions'][:-1]==before['versions'] and len(after['versions'])==len(before['versions'])+1
    assert after['active_version']==before['active_version']+1
    assert {k:v for k,v in old.items() if k!='plan_allocation'}=={k:v for k,v in m.items() if k!='plan_allocation'}
    ledger.direction({'direction_id':DIRECTION,
        'mechanism':'Official Treasury auction-calendar, announcement and settlement-date source inspection; no candidate formula',
        'difference':'Unlike I179 equity opening-auction breadth or I38/I48/I49 internal budget auctions, this source scope concerns sovereign issuance announcements. Unlike A202 fiscal deposits and A196SHIBOR, event dates must come from the original publication.',
        'scope':{'assets':['511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Missing original quarter or ambiguous publication date; planned date cannot certify actual auction or cash settlement.',
        'priority_reason':'Official historical calendar and issue-notice routes are identified. Test completeness of source bytes before considering a strategy.',
        'memory_query':'auction; 国债发行; 承销; bid-to-cover; 招标',
        'memory_application':'Six live queries and four exact legacy contracts reopened. Related mechanisms are retained; no global novelty claim and no signal from candidate returns.',
        'history_refs':[history]})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,
        'reason':'Source qualification before hypothesis design; original records may preserve actionable prior information.',
        'next_action':'Capture bounded official catalog/calendar/attachment references and inspect publication-versus-event clocks before granting any source readiness.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-01-01','end':'2026-06-30'},
        'expected':'Official catalogs may yield all22 initial quarterly plans. Capture alone does not certify adjusted/actual auction, allocation or settlement histories.',
        'falsifier':'Any required quarter, original attachment, or publication clock is missing or contradictory; actual issuance requires separate issue/result verification.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':134217728},
        'diagnostic_question':'Which original calendar fields and publication times are reconstructible across2021Q1-2026Q2 without substituting planned for realized issuance?',
        'memory_application':'Engineering source inquiry only. No asset target, return calculation, economic ranking or old strategy replay.',
        'diagnostic_code_ref':ref(__file__),'data_refs':[history],
        'source_contract':{'seeds':[{'kind':k,'url':u} for k,u in SEEDS],
            'follow_rule':'Official calendar links whose titles contain2021-2026 and issuance plan/arrangement; from those pages only linkedPDF/DOC/DOCX/XLS/XLSX attachments. No broad crawl or return data.',
            'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':67108864,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':0.25,
            'required_quarters':22,'capture_does_not_grant_readiness':True,
            'timing_rule':'Preserve signed date, actual webpage publication date, attachment identity and event date separately. Current capture does not establish first-publication authenticity.',
            'scope_rule':'No inference from quarterly plan to realized amount, award, payment or current adjusted schedule. Extraordinary issuance and corrections remain separate.'}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-treasury-source',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json',plan);write_json(OUT/'allocation-preservation.json',{'revision':revision,'used_before':before['used'],'used_after_revision':after['used'],'all_old_research_state_unchanged':True})
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    queue=[{'kind':k,'url':u,'parent':None,'label':'seed'} for k,u in SEEDS]
    seen=set();records=[];received=0
    try:
        while queue and len(records)<MAX_CALLS and received<67108864:
            item=queue.pop(0);url=urldefrag(item['url'])[0]
            if url in seen:continue
            seen.add(url);assert official(url)
            row={**item,'url':url,'captured_at':datetime.now(timezone.utc).isoformat()};start=time.perf_counter()
            try:
                request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(request,timeout=20) as response:
                    assert official(response.url),'unexpected source redirect domain'
                    data=response.read(min(BYTE_CAP,67108864-received)+1)
                    row.update(http_status=response.status,content_type=response.headers.get('Content-Type',''),final_url=response.url)
                assert len(data)<=BYTE_CAP and received+len(data)<=67108864,'source byte cap exceeded'
                suffix=Path(urlsplit(row['final_url']).path).suffix.lower()
                suffix=suffix if suffix in ['.pdf','.doc','.docx','.xls','.xlsx'] else '.html'
                target=OUT/'raw'/f'{len(records):03}{suffix}';target.parent.mkdir(exist_ok=True);target.write_bytes(data);received+=len(data)
                row.update(status='received',file=target.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(target))
                if suffix=='.html':
                    text,encoding=decode_html(data,row['content_type']);page=Links();page.feed(text);row['encoding']=encoding
                    decoded=OUT/'decoded'/f'{len(records):03}.txt';decoded.parent.mkdir(exist_ok=True);decoded.write_text(''.join(page.text),encoding='utf-8')
                    links=[]
                    for link in page.links:
                        label=re.sub(r'\s+','',link['text']);child=urljoin(row['final_url'],link['href'])
                        if not official(child):continue
                        if item['kind']=='index' and re.search(r'202[1-6]年',label) and re.search(r'国债发行(?:计划|有关安排)',label):
                            links.append({'kind':'calendar','url':child,'parent':url,'label':label})
                        elif item['kind']=='calendar' and re.search(r'\.(?:pdf|docx?|xlsx?)(?:\?|$)',child,re.I):
                            links.append({'kind':'attachment','url':child,'parent':url,'label':label})
                    row['discovered_links']=links;queue.extend(links)
            except Exception as exc:
                row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
            row['seconds']=time.perf_counter()-start;records.append(row)
            write_json(OUT/'capture-receipt.json',{'sources':records,'calls':len(records),'received_bytes':received,'queue':queue,'complete':not queue})
            print(json.dumps({k:row.get(k) for k in ['kind','url','status','bytes','error_type']},ensure_ascii=False),flush=True)
            time.sleep(0.25)
        print(json.dumps({'stage':'captured_awaiting_review','calls':len(records),'received_bytes':received,'queued_remaining':len(queue)},ensure_ascii=False),flush=True)
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc));raise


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
    write_json(ROOT/'reports/aer-treasury-calendar-source.json',result)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','finish']);args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
