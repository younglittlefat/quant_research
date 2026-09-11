"""Source71: exact-path official-host hypothesis for two retained Jiangxi links."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_gold_reserve_source import allowed

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-gold-jiangxi-route-v1'
PREP=ROOT/'artifacts/aer-gold-jiangxi-preparation-v1'
OLD=ROOT/'artifacts/aer-gold-publication-source-v1'
TRIAL='AER-GOLD-JIANGXI-ROUTE-71'
DIRECTION='official-gold-reserve-jiangxi-route'


def capture():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();state=before['state'];old=deepcopy(ledger.mandate(state))
    assert before['sha256']==read_json(ROOT/'reports/aer-gold-publication-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials']==70 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials']==old['budget']['attempts']==70 and old['plan_allocation']=={'engineering':56,'research':14}
    prior=ref(OLD/'artifact_bundle.json');store.resolve(prior['sha256'])
    page=next(r for r in read_json(OLD/'regional-pages.json') if '/jiangxi/' in r['source']['url'])
    assert file_hash(OLD/page['source']['file'])==page['source']['sha256']
    routes=[]
    for item in page['unfollowed_visible_links']:
        if item['visible_text'] not in ['xlsx','pdf']:continue
        original=item['attrs']['href'];p=urlsplit(original);assert p.hostname=='100.1.63.56' and p.path.startswith('/safe/file/file/20210608/')
        target=urlunsplit(('https','www.safe.gov.cn',p.path,p.query,p.fragment))
        routes.append({'original_href':original,'url':target,'visible_text':item['visible_text'],
            'parent':page['source']['url'],'parent_sha256':page['source']['sha256'],'route_hypothesis_not_original_absolute_href':True})
    assert len(routes)==2
    contract=ref(ROOT/'docs/adaptive-etf-gold-jiangxi-route.md')
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'route-hypotheses.json',{'source70_ref':prior,'routes':routes})
    shutil.copyfile(__file__,PREP/Path(__file__).name);shutil.copyfile(contract['path'],PREP/'source-contract.md')
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1
    mandate['plan_allocation']={'engineering':57,'research':14};mandate['requirements_ref']=contract
    restored=deepcopy(mandate);restored['budget']=old['budget'];restored['plan_allocation']=old['plan_allocation'];restored['requirements_ref']=old['requirements_ref'];assert restored==old
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Add one engineering plan and one attempt for the exact two Jiangxi attachment route hypotheses. Existing three data calls suffice; all other resource ceilings, old use and scientific criteria unchanged.'})
    after=ledger.status();write_json(PREP/'lane-after-revision.json',after)
    for key in ['used','trials','exposures','confirmations','rounds']:assert after['state'][key]==state[key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'preservation.json',{'revision_sha256':revision['sha256'],'prior_use_history_scientific_criteria_preserved':True,
        'budget_delta':{'trials':1,'attempts':1},'all_other_resource_ceilings_unchanged':True})
    prep=store.freeze_tree(PREP)
    application='Source70 preservesShanghaiyearendcontentunderAugustdateandidenticalShaanxiJan-Mayfiles; JiangxiJune16page actualhrefscontainanotherhost. Test two exactpaths under a disclosed officialhosthypothesis, noautomatic historicalrouteorvintagegrant.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'江西分局黄金储备原附件官网路径假设核验',
        'difference':'Two exact attachment paths and queries are preserved while testing the already observed official file host; not a guessed filename or new economic rule.',
        'scope':{'assets':['518880.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Official host has no matching content or identity/timing remains ambiguous.',
        'priority_reason':'Two actual missed routes can test earlier source content without broad crawling.',
        'memory_query':'黄金储备','memory_application':application,'history_refs':[prior,prep],
        'reopening':{'reason':'Source70 actualnonallowlistedhrefs point to specific paths in the documented officialfile hierarchy.','evidence_refs':[prior,prep]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Read two exact officialhostroutehypotheses using existing call capacity.',
        'next_action':'Keep originalhrefs and currentroute separate, compare actualbytes with70attachments, noA205design.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Official host may serve the exact June2021paths and match the two already decoded Jan-Mayattachments; current reachability will not prove historical route availability.',
        'falsifier':'No file, mismatchedcontent or unresolved historicalrouteandmonthlycoverage.',
        'resources':{'seconds':900.,'data_calls':2,'storage_bytes':16777216},
        'diagnostic_question':'Do the two exact Jiangxi paths resolve on the known officialhost, and what actual source identity/timing can be established?',
        'memory_application':application,'diagnostic_code_ref':ref(__file__),
        'data_refs':[prior,prep,contract,ref(ROOT/'tools/aer_gold_reserve_source.py'),ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract':{'routes':routes,'max_requests':2,'per_request_byte_cap':4194304,'total_byte_cap':8388608,
            'timeout_seconds':20,'retries':0,'candidate_designed':False,'no_original_ip_requests':True}}
    ledger.plan(plan);token=ledger.claim(TRIAL,owner='primary-agent-gold-jiangxi',lease_seconds=1800)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()});write_json(OUT/'plan.json',plan)
    for name in [Path(__file__).name,'aer_gold_reserve_source.py','aer_treasury_calendar_source.py']:shutil.copyfile(ROOT/'tools'/name,OUT/name)
    records=[];received=0
    for item in routes:
        row={**item,'request_performed':True,'captured_at':datetime.now(timezone.utc).isoformat()}
        try:
            with urllib.request.urlopen(urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as response:
                assert allowed(response.url);raw=response.read(4194305)
                row.update(final_url=response.url,http_status=response.status,content_type=response.headers.get('Content-Type',''),
                    http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            received+=len(raw);suffix=Path(urlsplit(item['url']).path).suffix
            path=OUT/'raw'/(f'{len(records):03}'+suffix);path.parent.mkdir(exist_ok=True);path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(),sha256=file_hash(path),bytes=len(raw));assert len(raw)<=4194304 and received<=8388608
            row['status']='received'
        except Exception as exc:row.update(status='unavailable',error_type=type(exc).__name__,error=str(exc)[:500])
        records.append(row);write_json(OUT/'capture-receipt.json',{'sources':records,'calls':len(records),'received_bytes':received})
        print(json.dumps({k:row.get(k) for k in ['file','status','bytes','error_type']}),flush=True);time.sleep(.25)


def finish():
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    receipt=read_json(OUT/'capture-receipt.json');execution=read_json(OUT/'execution.json');review=read_json(OUT/'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status'] in ['blocked_qualification','inconclusive'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle=store.freeze_tree(OUT)
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},
        usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    result={'result':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)};write_json(ROOT/'reports/aer-gold-jiangxi-route.json',result)
    print(json.dumps({'evidence_ref':bundle,'handoff':result['handoff']},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['capture','finish']);a=p.parse_args()
    (capture if a.action=='capture' else finish)()
