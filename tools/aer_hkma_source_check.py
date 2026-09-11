"""Source65: bounded HKMA documentation, first-page and publication-clock check."""
from copy import deepcopy
from datetime import datetime,timezone
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import re
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import Links,decode_html,ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-hkma-source-v1'
PREP=ROOT/'artifacts/aer-hkma-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v25'
TRIAL='AER-HKMA-LIQUIDITY-SOURCE-65'
DIRECTION='hkma-bank-liquidity-source-inspection'
HOSTS={'apidocs.hkma.gov.hk','api.hkma.gov.hk','www.hkma.gov.hk'}
MAX_CALLS=12;BYTE_CAP=4*1024*1024;TOTAL_CAP=24*1024*1024
SEEDS=[
    ('documentation','https://apidocs.hkma.gov.hk/documentation/market-data-and-statistics/daily-monetary-statistics/daily-figures-interbank-liquidity/'),
    ('documentation','https://apidocs.hkma.gov.hk/documentation/market-data-and-statistics/daily-monetary-statistics/daily-figures-monetary-base/'),
    ('historical_page','https://www.hkma.gov.hk/eng/data-publications-and-research/data-and-statistics/daily-monetary-statistics/2023/04/ms-20230414/'),
    ('historical_page','https://www.hkma.gov.hk/gb_chi/data-publications-and-research/data-and-statistics/daily-monetary-statistics/2025/01/ms-20250109/')]


def allowed(url):
    parsed=urlsplit(url)
    return parsed.scheme=='https' and parsed.hostname in HOSTS and parsed.username is None and parsed.password is None


def capture():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-auction-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==64 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials']==old['budget']['attempts']==64
    assert old['plan_allocation']=={'engineering':50,'research':14}
    assert len(list(HISTORY.glob('*-search.json')))==12
    history=store.freeze_tree(HISTORY)
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    shutil.copyfile(__file__,PREP/Path(__file__).name)
    shutil.copyfile(ROOT/'docs/adaptive-etf-hkma-source-check.md',PREP/'source-contract.md')
    write_json(PREP/'discovered-routes.json',{'seeds':SEEDS,'history_ref':history,'source_contract_ref':ref(ROOT/'docs/adaptive-etf-hkma-source-check.md'),
        'evidence_value':'Official daily API docs and dated historical pages may resolve exact H17 balance/settlement/publication source gaps without ETF returns or paid permissions.',
        'candidate_designed':False,'original_h17_qualified':False,'ois_qualified':False})
    m=deepcopy(old);m['budget']['trials']+=4;m['budget']['attempts']+=4
    m['plan_allocation']={'engineering':52,'research':16};m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-hkma-source-check.md')
    restored=deepcopy(m);restored['budget']=old['budget'];restored['plan_allocation']=old['plan_allocation'];restored['requirements_ref']=old['requirements_ref'];assert restored==old
    revision=ledger.revise({'mandate':m,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Add four bounded plans(two engineering,two research)andfourattempts to inspect newly identified officialHKMA daily source routes before economic design. All other resources,scientificcriteriaandoldhistorypreserved.'})
    after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']:assert state[key]==after['state'][key],key
    assert after['state']['versions'][:-1]==state['versions'] and len(after['state']['versions'])==len(state['versions'])+1
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'old_use_exposure_confirmations_rounds_preserved':True,
        'scientific_criteria_and_other_resource_limits_unchanged':True,'plan_allocation':m['plan_allocation'],'budget':m['budget']})
    prep=store.freeze_tree(PREP)
    application=('Reopen original I194-H17 source-pending currency-board balance/operations and clock requirements. '
        'Current retained draft includes HIBOR-OIS; no OIS or originalH17 readiness claim. '
        'I95/I124 M1/M2 and I194H10 inventory gaps remain old research,not new candidates. '
        '12newboundedhistoryqueries and exact archived contracts retain10externaldocumentgaps;no global novelty claim.')
    ledger.direction({'direction_id':DIRECTION,'mechanism':'香港联系汇率银行体系流动性来源核对，无经济候选公式',
        'difference':'New official daily dataset documentation and explicitly dated publication pages are inspected to distinguish balance components,FX trade/settlement dates,forecast vintages and publication clocks.',
        'scope':{'assets':['159920.SZ'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Source cannot be retrieved,fields lack required timing/semantics,or only current final values are available; no automatic qualification.',
        'priority_reason':'Two observed HKMA daily API documentation routes and two historical publication pages give a concrete bounded way to inspect H17 source gaps.',
        'memory_query':'HKMA','memory_application':application,'history_refs':[history,prep],
        'reopening':{'reason':'Source-only follow-up to exact I194H17 pending evidence; no strategy trial or removal of its OIS requirement.','evidence_refs':[history,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect official HKMA fields and observed historical clocks before any A205 design.',
        'next_action':'Capture four seeds and at most the two directly documented daily API first pages; preserve all failures.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Official documentation and example historic publications may specify usable daily balance and settlement fields; first-page coverage and timing may be insufficient.',
        'falsifier':'Missing response,wrong fields,no publication vintage,or inability to separate announced forecasts from realized settlement; sample availability never proves complete historical scope.',
        'resources':{'seconds':1800.,'data_calls':MAX_CALLS,'storage_bytes':67108864},
        'diagnostic_question':'Which HKMA balance/operation/forecast fields and explicit information clocks exist in these exact sources, and what remains missing?',
        'memory_application':application,'diagnostic_code_ref':ref(__file__),
        'data_refs':[history,prep,m['requirements_ref'],ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'seeds':SEEDS,'max_requests':MAX_CALLS,'per_request_byte_cap':BYTE_CAP,'total_received_byte_cap':TOTAL_CAP,
            'timeout_seconds':20,'retries':0,'minimum_request_interval_seconds':.25,'allowed_hosts':sorted(HOSTS),
            'follow_rule':'Only exact api.hkma.gov.hk/public/market-data-and-statistics/daily-monetary-statistics/daily-figures-* URLs visibly present in the two documentation pages. Fetch one default first page per dataset path; accept only no query or offset=0. Do not paginate or fetch links from historical sample pages.',
            'scope':'Fields, units, explicit clocks, sample records and retrieval failures; no complete-history grant, no OIS, no immutable first-vintage certification, no strategy design.'}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-hkma-source',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    shutil.copyfile(__file__,OUT/Path(__file__).name);shutil.copyfile(ROOT/'tools/aer_treasury_calendar_source.py',OUT/'aer_treasury_calendar_source.py')
    queue=[{'kind':kind,'url':url,'parent':None} for kind,url in SEEDS];seen=set();api_paths=set();records=[];received=0
    while queue and len(records)<MAX_CALLS and received<TOTAL_CAP:
        item=queue.pop(0);url=item['url']
        if url in seen:continue
        assert allowed(url);seen.add(url);start=time.perf_counter()
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html,application/json'}),timeout=20) as response:
                assert allowed(response.url),'Unexpected redirect host'
                data=response.read(min(BYTE_CAP,TOTAL_CAP-received)+1)
                row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''))
            received+=len(data);assert len(data)<=BYTE_CAP and received<=TOTAL_CAP,'Received byte cap exceeded'
            suffix='.json' if item['kind']=='api_first_page' else '.html'
            p=OUT/'raw'/f'{len(records):03}{suffix}';p.parent.mkdir(exist_ok=True);p.write_bytes(data)
            row.update(status='received',file=p.relative_to(OUT).as_posix(),bytes=len(data),sha256=file_hash(p))
            if suffix=='.html':
                html,encoding=decode_html(data,row['content_type']);page=Links();page.feed(html);row['encoding']=encoding
                decoded=OUT/'decoded'/f'{len(records):03}.txt';decoded.parent.mkdir(exist_ok=True);decoded.write_text(''.join(page.text),encoding='utf-8')
                row['links']=page.links
                if item['kind']=='documentation':
                    candidates=re.findall(r'https://api\.hkma\.gov\.hk/[^\s\"\'<>\\]+',unescape(html))
                    for child in candidates:
                        parsed=urlsplit(child);path=parsed.path.rstrip('/')
                        if (allowed(child) and path.startswith('/public/market-data-and-statistics/daily-monetary-statistics/daily-figures-')
                                and parsed.query in ['', 'offset=0'] and not parsed.fragment and path not in api_paths):
                            api_paths.add(path);queue.append({'kind':'api_first_page','url':child,'parent':url})
            else:
                parsed=json.loads(data);row['json_top_level_keys']=list(parsed) if isinstance(parsed,dict) else None
        except Exception as exc:
            row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        row['seconds']=time.perf_counter()-start;records.append(row)
        write_json(OUT/'capture-receipt.json',{'sources':records,'calls':len(records),'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','url','status','bytes','error_type']},ensure_ascii=False),flush=True)
        time.sleep(.25)
    print(json.dumps({'stage':'captured_awaiting_review','calls':len(records),'received_bytes':received,'queue_remaining':len(queue)}),flush=True)


def finish():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json');receipt=read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['inconclusive','blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT)
    elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':elapsed,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={key:review[key] for key in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-hkma-source-check.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','finish']);args=parser.parse_args()
    (capture if args.action=='capture' else finish)()
