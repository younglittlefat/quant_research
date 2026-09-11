"""Source70: four observed regional publication pages and visible attachments."""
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

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref, decode_html
from aer_gold_reserve_source import allowed
from aer_gold_reserve_inspect import Anchors

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-publication-source-v1'
PREP = ROOT / 'artifacts/aer-gold-publication-preparation-v1'
TRIAL = 'AER-GOLD-PUBLICATION-SOURCE-70'
DIRECTION = 'official-gold-reserve-regional-publication'
SEEDS = ['https://www.safe.gov.cn/shanghai/2021/0812/1576.html',
    'https://www.safe.gov.cn/jiangxi/2021/0616/1689.html',
    'https://www.safe.gov.cn/shaanxi/2021/0726/971.html',
    'https://www.safe.gov.cn/shaanxi/2021/0830/1000.html']


def capture():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT / 'reports/aer-gold-reserve-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 69 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == old['budget']['attempts'] == 69 and old['plan_allocation'] == {'engineering':55,'research':14}
    prior = ref(ROOT / 'artifacts/aer-gold-reserve-review-v1/artifact_bundle.json'); store.resolve(prior['sha256'])
    contract = ref(ROOT / 'docs/adaptive-etf-gold-publication-source.md')
    cache = {}; cache_refs = []
    for directory in ['aer-gold-reserve-source-v1', 'aer-gold-reserve-workbooks-v1']:
        parent = ROOT / 'artifacts' / directory
        bundle = ref(parent / 'artifact_bundle.json'); manifest = read_json(store.resolve(bundle['sha256'])); cache_refs.append(bundle)
        for row in read_json(parent / 'capture-receipt.json')['sources']:
            assert row['status'] == 'received' and manifest['files'][row['file']]['sha256'] == row['sha256']
            cache[row['url']] = {'directory': parent, 'source': row}
    PREP.mkdir();write_json(PREP / 'lane-before.json',before)
    shutil.copyfile(__file__,PREP / Path(__file__).name);shutil.copyfile(contract['path'],PREP / 'source-contract.md')
    write_json(PREP / 'reopening-evidence.json',{'prior_review':prior,'cache_refs':cache_refs,'seeds':SEEDS,
        'prior_web_exposure':'Shanghai PDF contains full2021values despite wrapper dated2021Aug12; raw capture and other three pages not yet checked.'})
    mandate = deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=12
    mandate['plan_allocation']={'engineering':56,'research':14};mandate['requirements_ref']=contract
    restored=deepcopy(mandate);restored['budget']=old['budget'];restored['plan_allocation']=old['plan_allocation'];restored['requirements_ref']=old['requirements_ref'];assert restored==old
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Add one engineering plan, one attempt and12calls for four actual regional publication pages and their visible attachments. Preserve all other resource ceilings, old use and scientific criteria.'})
    after=ledger.status();write_json(PREP / 'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']:assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP / 'preservation.json',{'revision_sha256':revision['sha256'],'prior_use_history_scientific_criteria_preserved':True,
        'budget_delta':{'trials':1,'attempts':1,'data_calls':12},'all_other_resource_ceilings_unchanged':True})
    prep=store.freeze_tree(PREP)
    application='Source68/69 current stocks and workbook versions agree but lack monthlypublicclocks; olddated regional wrappers may link newer files. Preserve all original errors and originalhistoryv26 boundaries; noA205economicdesign.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'官方黄金储备分局历史公布页面与附件时间核对',
        'difference':'Four specific dated regional pages provide a falsifiable route to test public timing instead of inferring it from annual file metadata.',
        'scope':{'assets':['518880.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Attachments contain realized months after wrapper date, links absent, or limited clocks do not cover Base.',
        'priority_reason':'Observed four official pages and Shanghai future-month counterexample justify a finite timing check.',
        'memory_query':'黄金储备','memory_application':application,'history_refs':[prior,prep],
        'reopening':{'reason':'Source69 monthlyavailabilitygap; four actual regional source routes are newly observed.','evidence_refs':[prior,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Inspect four concrete regional publication routes before any new strategy.',
        'next_action':'Capture originals, date-to-content conflicts and limited matching months; do not grant full-history qualification.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Some regional pages may retain timely partial-year attachments; others may link updated full-year files and invalidate naive publication clocks.',
        'falsifier':'Future realized months in dated wrappers, absent links, or no full temporal coverage.',
        'resources':{'seconds':1800.,'data_calls':12,'storage_bytes':67108864},
        'diagnostic_question':'What do these four retained public pages establish about actual content periods and historical availability?',
        'memory_application':application,'diagnostic_code_ref':ref(__file__),
        'data_refs':[prior,prep,contract,*cache_refs,ref(ROOT / 'tools/aer_gold_reserve_inspect.py'),ref(ROOT / 'tools/aer_gold_reserve_source.py'),ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'seeds':SEEDS,'max_new_requests':12,'per_request_byte_cap':4194304,'total_new_byte_cap':50331648,
            'timeout_seconds':20,'retries':0,'follow_rule':'Visible body html/xlsx/xls/pdf labels or official reserve asset2021 titles from four seeds only; no empty anchors or attachment recursion. Exact priorURLs reuse verifiedNASbytes.',
            'candidate_designed':False,'shanghai_future_months_already_seen':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-gold-publication',lease_seconds=3600)['token']
    OUT.mkdir();write_json(OUT / 'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT / 'plan.json',plan)
    for name in [Path(__file__).name,'aer_gold_reserve_inspect.py','aer_gold_reserve_source.py','aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT / 'tools' / name,OUT / name)
    queue=[{'url':u,'kind':'regional_page','parent':None} for u in SEEDS];seen=set();records=[];calls=0;received=0
    while queue and calls<12 and received<50331648:
        item=queue.pop(0);url=item['url']
        if url in seen:continue
        assert allowed(url);seen.add(url);row={**item,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            if url in cache:
                prior=cache[url]['source'];raw_path=store.resolve(prior['sha256']);raw=raw_path.read_bytes()
                assert file_hash(raw_path)==prior['sha256']
                row.update(request_performed=False,source_reuse=True,prior_capture=prior,content_type=prior['content_type'],final_url=prior['final_url'])
            else:
                calls+=1;row['request_performed']=True
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as response:
                    assert allowed(response.url);raw=response.read(min(4194304,50331648-received)+1)
                    row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                        http_last_modified=response.headers.get('Last-Modified'),http_date=response.headers.get('Date'))
                received+=len(raw)
            suffix=Path(urlsplit(url).path).suffix.lower()
            path=OUT / 'raw' / (f'{len(records):03}'+suffix);path.parent.mkdir(exist_ok=True);path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw))
            assert len(raw)<=4194304 and received<=50331648
            row['status']='received'
            if suffix in ['.html','.htm']:
                html,encoding=decode_html(raw,row['content_type']);row['encoding']=encoding;a=Anchors();a.feed(html);row['anchors']=a.rows
                if item['kind']=='regional_page':
                    for anchor in a.rows:
                        visible=re.sub(r'\s+','',anchor['text']);href=anchor['attrs'].get('href')
                        if not href or not visible:continue
                        if not (visible.lower() in ['html','xls','xlsx','pdf'] or ('官方储备资产' in visible and '2021' in visible)):continue
                        child=urldefrag(urljoin(row['final_url'],href))[0]
                        if allowed(child) and Path(urlsplit(child).path).suffix.lower() in ['.html','.htm','.pdf','.xls','.xlsx']:
                            queue.append({'url':child,'kind':'attachment','parent':url,'anchor':anchor})
        except Exception as exc:row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        records.append(row);write_json(OUT / 'capture-receipt.json',{'sources':records,'calls':calls,'received_bytes':received,
            'queue':queue,'all_generated_links_handled':not any(x['url'] not in seen for x in queue)})
        print(json.dumps({k:row.get(k) for k in ['file','kind','status','bytes','source_reuse','error_type']}),flush=True)
        time.sleep(.25)


def finish():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    receipt=read_json(OUT / 'capture-receipt.json');execution=read_json(OUT / 'execution.json');review=read_json(OUT / 'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['blocked_qualification','inconclusive'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-gold-publication-source.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
