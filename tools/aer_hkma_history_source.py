"""Source66: bounded historical pagination, transaction workbook and clock pages."""
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import Links,decode_html,ref
from aer_hkma_source_check import allowed

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/aer-hkma-source-v1'
OUT=ROOT/'artifacts/aer-hkma-history-v1'
TRIAL='AER-HKMA-HISTORY-SOURCE-66'
DIRECTION='hkma-bank-liquidity-historical-source'
START='2021-07-01';END='2026-07-16'
MAX_CALLS=40;MAX_PAGES=16;BYTE_CAP=4*1024*1024;TOTAL_CAP=32*1024*1024
DOCUMENTATION='https://apidocs.hkma.gov.hk/documentation/'
WORKBOOK='https://www.hkma.gov.hk/media/eng/market-data-and-statistics/monetary-statistics/convertibility-undertaking/convertibility.xlsx'


def capture():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();state=before['state'];m=ledger.mandate(state)
    assert before['sha256']==read_json(ROOT/'reports/aer-hkma-source-check.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==65 and not OUT.exists()
    assert m['budget']['trials']==68 and m['plan_allocation']=={'engineering':52,'research':16}
    prior=ref(OLD/'artifact_bundle.json');history=ref(ROOT/'artifacts/aer-history-v25/artifact_bundle.json')
    for obj in [prior,history]:store.resolve(obj['sha256'])
    source=read_json(OLD/'capture-receipt.json');apis=[r for r in source['sources'] if r['kind']=='api_first_page']
    assert len(apis)==2 and all(r['status']=='received' for r in apis)
    assert all(r['url'].startswith('https://api.hkma.gov.hk/public/market-data-and-statistics/daily-monetary-statistics/') for r in apis)
    application='Source65 confirms44/9APIfieldsandtwoactualpublicationpages,butonly100recentrecords;forecasts can containnext-calendar-daytransactionsandlackAPIpublication/targetdatefields. Preserve H17OIS and vintage gaps,allpriorfailuresandbudgets.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'香港流动性日度记录、外汇交易工作簿与时点来源核对',
        'difference':'New generic documentation and transaction-workbook URLs are directly linked by65;bounded historical pagination and fixedyearlydatechecks inspect coverage without economic design.',
        'scope':{'assets':['159920.SZ'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Historical records absent or inconsistent,clock/forecasttargetdate missing,or transaction/publication distinction unresolved.',
        'priority_reason':'Reuse the exact successful65firstpages and inspect concrete linked sources to determine complete historical input boundaries.',
        'memory_query':'HKMA','memory_application':application,'history_refs':[history,prior],
        'reopening':{'reason':'65first-page and actualovernight-clock findings support a source-onlyhistoricalcoverage study.','evidence_refs':[prior]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Follow up source65 under its remaining engineering capacity, with no budget or scientific changes.',
        'next_action':'Verify documented offset overlap,allrawpages,transactionworkbookandfirstobservedrecordperyear;noA205design.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':START,'end':END},
        'expected':'Historical API and workbook coverage may be complete,while free-web publication clocks and OIS may remain unqualified.',
        'falsifier':'Absent records,overlap mismatch,no full coverage or unavailable information clocks; no grant based on API success alone.',
        'resources':{'seconds':1800.,'data_calls':MAX_CALLS,'storage_bytes':67108864},
        'diagnostic_question':'Can the two daily datasets and directly linked transaction workbook cover the full Base span, and which information clocks can actually be proven?',
        'memory_application':application,'diagnostic_code_ref':ref(__file__),
        'data_refs':[prior,history,ref(ROOT/'docs/adaptive-etf-hkma-history-source.md'),ref(ROOT/'tools/aer_hkma_source_check.py'),ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'documentation_url':DOCUMENTATION,'workbook_url':WORKBOOK,'api_urls':[r['url'] for r in apis],
            'window':[START,END],'max_requests':MAX_CALLS,'max_pages_per_dataset_including_reuse':MAX_PAGES,
            'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,'timeout_seconds':20,'retries':0,
            'pagination':'Reuse65firstpage;requiregenericdocumentationmentionsoffset,default100records,pageoffset=currentcombinedlength-1;firstrecordmustmatchpreviouslastrecordinallfields. Requirestrictdescendinguniquedatesandstopwhenoldest<=START.',
            'sample_pages':'FirstobservedAPIrecorddatewithintheBasespanperyear2021..2026;tryobserved65EnglishURLstructure/YYYY/MM/ms-YYYYMMDD/. Noabsence-to-holidayinference.',
            'candidate_designed':False,'original_h17_qualified':False}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-hkma-history',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'lane-before.json',before);write_json(OUT/'plan.json',plan)
    write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    for name in [Path(__file__).name,'aer_hkma_source_check.py','aer_treasury_calendar_source.py']:shutil.copyfile(ROOT/'tools'/name,OUT/name)
    receipts=[];received=0;calls=0;errors=[]
    def persist():write_json(OUT/'capture-receipt.json',{'sources':receipts,'calls':calls,'received_bytes':received,'errors':errors})
    def fetch(url,kind,label):
        nonlocal calls,received
        assert allowed(url) and calls<MAX_CALLS and received<TOTAL_CAP
        calls+=1;record={'url':url,'kind':kind,'label':label,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True};started=time.perf_counter();data=None
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}),timeout=20) as response:
                assert allowed(response.url),'Unexpected redirect host'
                data=response.read(min(BYTE_CAP,TOTAL_CAP-received)+1)
                record.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''))
            received+=len(data);assert len(data)<=BYTE_CAP and received<=TOTAL_CAP,'Received byte cap exceeded'
            suffix='.json' if kind=='api_page' else '.xlsx' if kind=='workbook' else '.html'
            p=OUT/'raw'/f'{len(receipts):03}{suffix}';p.parent.mkdir(exist_ok=True);p.write_bytes(data)
            record.update(status='received',file=p.relative_to(OUT).as_posix(),sha256=file_hash(p),bytes=len(data))
            if suffix=='.html':
                html,encoding=decode_html(data,record['content_type']);parser=Links();parser.feed(html)
                record.update(encoding=encoding,links=parser.links)
                p=OUT/'decoded'/f'{len(receipts):03}.txt';p.parent.mkdir(exist_ok=True);p.write_text(''.join(parser.text),encoding='utf-8')
        except Exception as exc:
            record.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500]);data=None
        record['seconds']=time.perf_counter()-started;receipts.append(record);persist()
        print(json.dumps({k:record.get(k) for k in ['label','status','bytes','error_type']},ensure_ascii=False),flush=True);time.sleep(.25)
        return data
    documentation=fetch(DOCUMENTATION,'documentation','generic_api_documentation')
    fetch(WORKBOOK,'workbook','currency_board_transactions')
    can_paginate=False
    if documentation is not None:
        parser=Links();parser.feed(documentation.decode('utf-8'));can_paginate='offset' in ''.join(parser.text).lower()
    combined={};coverage={}
    for source in apis:
        name='interbank' if source['url'].endswith('interbank-liquidity') else 'monetary_base'
        original=OLD/source['file'];assert file_hash(original)==source['sha256'];store.resolve(source['sha256'])
        destination=OUT/f'reused-{name}-first-page.json';shutil.copyfile(original,destination)
        obj=read_json(destination);assert obj['header']['success'];rows=obj['result']['records']
        assert len(rows)==100 and [r['end_of_date'] for r in rows]==sorted({r['end_of_date'] for r in rows},reverse=True)
        reused={'url':source['url'],'kind':'api_first_page_reuse','label':name,'file':destination.name,'sha256':source['sha256'],
            'bytes':destination.stat().st_size,'request_performed':False,'status':'received','original_capture':source['captured_at']}
        receipts.append(reused);persist();page_checks=[]
        if not can_paginate:errors.append({'dataset':name,'error':'Generic documentation did not confirm offset parameter'})
        for page in range(1,MAX_PAGES):
            if not can_paginate or rows[-1]['end_of_date']<=START:break
            offset=len(rows)-1;raw=fetch(source['url']+'?offset='+str(offset),'api_page',name+'_offset_'+str(offset))
            if raw is None:errors.append({'dataset':name,'offset':offset,'error':'Page request failed'});break
            try:
                obj=json.loads(raw);assert obj['header']['success'];new=obj['result']['records']
                assert len(new)>1 and new[0]==rows[-1],'One-record overlap differs or page empty'
                assert [r['end_of_date'] for r in new]==sorted({r['end_of_date'] for r in new},reverse=True),'Page dates not unique descending'
                assert all(r['end_of_date']<rows[-1]['end_of_date'] for r in new[1:]),'Page overlaps more than the requested boundary'
                page_checks.append({'offset':offset,'rows':len(new),'overlap_date':new[0]['end_of_date'],'oldest_date':new[-1]['end_of_date'],'all_overlap_fields_equal':True})
                rows.extend(new[1:])
            except Exception as exc:
                errors.append({'dataset':name,'offset':offset,'error_type':type(exc).__name__,'error':str(exc)});break
        combined[name]=rows;write_json(OUT/f'combined-{name}.json',rows)
        coverage[name]={'raw_rows_including_outside_window':len(rows),'oldest':rows[-1]['end_of_date'],'newest':rows[0]['end_of_date'],
            'source_window_reached':rows[-1]['end_of_date']<=START,'in_scope_rows':sum(START<=r['end_of_date']<=END for r in rows),'page_checks':page_checks}
        persist()
    dates=sorted(r['end_of_date'] for r in combined.get('interbank',[]) if START<=r['end_of_date']<=END)
    selected=[]
    for year in range(2021,2027):
        candidates=[d for d in dates if d.startswith(str(year))]
        if not candidates:errors.append({'year':year,'error':'No source record available for fixed yearly clock sample'});continue
        day=candidates[0];selected.append(day)
        url=f'https://www.hkma.gov.hk/eng/data-publications-and-research/data-and-statistics/daily-monetary-statistics/{day[:4]}/{day[5:7]}/ms-{day.replace("-","")}/'
        fetch(url,'historical_page','first_observed_'+str(year)+'_'+day)
    write_json(OUT/'coverage.json',{'datasets':coverage,'clock_sample_dates':selected,'errors':errors,'new_requests':calls,'received_bytes':received,
        'scope':'API extent and overlap only;full business-calendar/publication/semantic readiness and originalH17remainunqualified.','candidate_designed':False,'candidate_returns':None})
    persist();print(json.dumps({'stage':'captured_awaiting_review','new_requests':calls,'received_bytes':received,'coverage':coverage,'errors':errors},ensure_ascii=False),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json');receipt=read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['inconclusive','blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT);elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-hkma-history-source.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','finish']);args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
