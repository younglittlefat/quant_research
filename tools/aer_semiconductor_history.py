"""Follow observed SIA archive cards to retained monthly originals before design."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
import argparse
import json
import re
import shutil
import subprocess
import time

from aer_semiconductor_source import Links, allowed, CURL
from aer_treasury_calendar_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-semiconductor-history-v1'
PREP=ROOT/'artifacts/aer-semiconductor-history-preparation-v1'
OLD=ROOT/'artifacts/aer-semiconductor-source-v1'
TRIAL='AER-SEMICONDUCTOR-HISTORY-113'
DIRECTION='semiconductor-public-billings-history'
MAX_CALLS=160
CAP=58720256
RAW_CAP=33554432
CODE=[Path(__file__),ROOT/'tools/aer_semiconductor_source.py',ROOT/'docs/adaptive-etf-semiconductor-history.md',ROOT/'tests/test_semiconductor_history.py']


def public_link(parent, href):
    url=urljoin(parent,href); p=urlsplit(url)
    if p.scheme=='http' and p.hostname=='www.semiconductors.org':
        url=urlunsplit(('https',p.netloc,p.path,p.query,''))
    else: url=urlunsplit((p.scheme,p.netloc,p.path,p.query,''))
    return url if allowed(url) else None


def category(url, raw):
    html=raw.decode('utf-8-sig'); rows=[]
    for chunk in re.split(r'<div\s+class=[\"\']resource-item[\"\']\s*>',html)[1:]:
        m=re.search(r'resource-item-meta[^>]*>[^<]*?(\d{2}/\d{2}/\d{2})',chunk)
        assert m, 'Archive card lacks an observed publication date'
        day=datetime.strptime(m[1],'%m/%d/%y').date().isoformat()
        parser=Links(); parser.feed(chunk)
        matches=[r for r in parser.links if r['tag']=='a' and 'semiconductor' in r['text'].lower() and 'sales' in r['text'].lower()]
        if not matches: continue
        link=matches[0]; target=public_link(url,link['href']); assert target
        rows.append({'url':target,'original_href':link['href'],'title':' '.join(link['text'].split()),'directory_date':day})
    assert rows, 'No semiconductor sales archive cards'
    assert [r['directory_date'] for r in rows]==sorted([r['directory_date'] for r in rows],reverse=True)
    selected=[{'kind':'release',**r} for r in rows if '2021-06-01'<=r['directory_date']<='2026-07-16']
    page_match=re.search(r'/page/(\d+)/',url); current=int(page_match[1]) if page_match else 1
    parser=Links(); parser.feed(html); later=[]
    for r in parser.links:
        if r['tag']!='a': continue
        target=public_link(url,r['href'])
        if not target: continue
        match=re.fullmatch(r'/policies/tax/market-data/page/(\d+)/',urlsplit(target).path)
        if match and current<int(match[1])<=10: later.append((int(match[1]),target,r['href']))
    next_page=None
    if min(r['directory_date'] for r in rows)>='2021-06-01' and later:
        num,target,href=min(later)
        next_page={'kind':'category','url':target,'original_href':href,'page':num}
    return {'cards':rows,'selected':selected,'next_page':next_page,
        'reached_before_initial_release':min(r['directory_date'] for r in rows)<'2021-06-01'}


def attachments(url, raw):
    parser=Links(); parser.feed(raw.decode('utf-8-sig')); links=[]; selected=[]
    for r in parser.links:
        target=public_link(url,r['href']); row={**r,'url':target}; links.append(row)
        if not target or r['tag']!='a': continue
        path=urlsplit(target).path.lower(); label=(r['text']+' '+path).lower()
        if urlsplit(target).hostname=='www.semiconductors.org' and path.endswith('.pdf') and '/wp-content/uploads/' in path and any(w in label for w in ['gsr','chart','graph']):
            if not any(s['url']==target for s in selected):
                selected.append({'kind':'chart','url':target,'original_href':r['href'],'anchor_text':r['text']})
    return links,selected[:4]


def start():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); state=before['state']; old=deepcopy(ledger.mandate(state))
    assert before['sha256']=='25da38cddf3882e85d93da2faeeb482d45d9fbb3634b73fe34a7554064589909'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials']==old['budget']['trials']==112 and state['used']['attempts']==old['budget']['attempts']==111
    assert state['used']['data_calls']==old['budget']['data_calls'] and old['plan_allocation']=={'engineering':93,'research':19}
    assert old['budget']['storage_bytes']-state['used']['storage_bytes']>=CAP and old['budget']['seconds']-state['used']['seconds']>=3600
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    prior=read_json(ROOT/'reports/aer-semiconductor-source-review.json'); source_ref=prior['source_ref']
    manifest=read_json(store.resolve(source_ref['sha256']))['files']
    assert file_hash(OLD/'artifact_bundle.json')==source_ref['sha256']
    receipt=read_json(store.resolve(manifest['capture.json']['sha256'])); assert receipt['calls']==32
    raw=store.resolve(manifest['raw/003/response.body']['sha256']).read_bytes()
    catalog=category(receipt['sources'][3]['url'],raw); assert len(catalog['cards'])==12
    seen={r['url'] for r in receipt['sources'] if r['status']=='received'}
    seeds=[r for r in catalog['selected'] if r['url'] not in seen]
    assert len(seeds)==1 and 'global-annual-semiconductor-sales-' in seeds[0]['url']
    assert catalog['next_page']['page']==2
    seeds=[catalog['next_page']]+seeds+[dict(r,kind='chart') for r in receipt['queue']]
    assert len(seeds)==4
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'preflight.json',ledger.preflight())
    write_json(PREP/'seeds.json',seeds); write_json(PREP/'prior-category.json',catalog)
    write_json(PREP/'reuse-selection.json',{'bundle':source_ref,'members':manifest,'bytes':sum(v['byte_size'] for v in manifest.values())})
    write_json(PREP/'previous-goal-turn.json',{'classification':'progress','commit':'d8a03b27e77f1a009c2c6358263d9c510f02aa3f',
        'evidence':'Source112 captured32originals and established exact archive/vintage/unit boundaries; no active handle or lease.'})
    for path in CODE: shutil.copyfile(path,PREP/path.name)
    contract=ref(CODE[2]); mandate=deepcopy(old)
    for key,delta in [('trials',1),('attempts',1),('data_calls',MAX_CALLS)]: mandate['budget'][key]+=delta
    mandate['plan_allocation']={'engineering':94,'research':19}; mandate['requirements_ref']=contract
    restored=deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key]=old[key]
    assert restored==old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key]==old['budget'][key]
    revision=ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source112 actual dated archive cards, annual release and two remaining chart URLs permit complete-history source reopening. Add1engineering plan/attempt and160boundedrequests; time/storage/science and all112oldplans preserved.'})
    after=ledger.status()
    for key in ['used','trials','directions','exposures','rounds','confirmations']: assert state[key]==after['state'][key]
    assert after['state']['versions'][:-1]==state['versions']
    write_json(PREP/'revision-preservation.json',{'revision_sha256':revision['sha256'],'budget_delta':{'trials':1,'attempts':1,'data_calls':MAX_CALLS},
        'old_usage_trials_and_scientific_rules_preserved':True,'other_ceilings_unchanged':True})
    prep=store.freeze_tree(PREP); refs=[source_ref,prior['review_ref'],prep,contract]
    memory=state['trials']['AER-SEMICONDUCTOR-SOURCE-112']['reflection']['memory_application']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'公开半导体出货销售额原稿、修订与时点来源检查',
        'difference':'Explicit source112 reopening through actual dated archive cards and annual/quarterly title variants; source completeness only, no new economic mechanism.',
        'scope':{'assets':['512480.SH','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any required month lacks original release/table/clock, unsupported archive links, unit conflicts or current revision substituted for dated source.',
        'priority_reason':'Exact category publication dates and next-page anchors support bounded original-history recovery.',
        'memory_query':'semiconductor','memory_application':memory,'history_refs':refs,
        'reopening':{'reason':'Source112 retained actual pagination, unselected annual title and missing chart URLs; preserve its qualification failure and all original versions.','evidence_refs':refs}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Complete original public source history before any A210 design.',
        'next_action':'Follow dated category cards through initial-window source boundary, retain original monthly release and chart bytes.'})
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Public dated archives may enumerate62monthly release periods2021April-2026May and their original tables; all clock/version and input gates remain separate.',
        'falsifier':'Missing periods, original tables, publication identity or immutable-vintage evidence; no arbitrary zero/forward-fill or unobserved URL construction.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'diagnostic_question':'Can observed archive cards supply all dated monthly source originals while preserving112versions and source failures?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'seeds':seeds,'per_response_bytes':4194304,'total_new_raw_bytes':RAW_CAP,'max_calls':MAX_CALLS,
            'allowed_hosts':['www.semiconductors.org','www.wsts.org'],'retries':0,'automatic_redirects':0,'timeout_seconds':20,
            'category_date_range':['2021-06-01','2026-07-16'],'category_page_cap':10,
            'pagination':'Only actual category anchors; nearest later observed page; stop when a dated card predates20210601.',
            'selection':'Actual card title contains semiconductor and sales, including annual/quarterly forms; each release at most4actual chart/graph/GSR PDF anchors.',
            'http_upgrade':'Only an observed http link on www.semiconductors.org may use https with identical authority/path/query, original_href retained; route hypothesis is not first-vintage proof.',
            'reuse_ref':source_ref,'code_refs':{p.name:ref(p) for p in CODE},'candidate_designed':False,'source_ready_for_development':False}}
    ledger.plan(plan); token=ledger.claim(TRIAL,owner='primary-agent-semiconductor-history',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()}); write_json(OUT/'plan.json',plan)
    for path in CODE: shutil.copyfile(path,OUT/path.name)
    for name,obj in manifest.items():
        target=OUT/'source112'/name; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(store.resolve(obj['sha256']).read_bytes()); assert file_hash(target)==obj['sha256']
    write_json(OUT/'reuse-receipt.json',{'source_ref':source_ref,'members':len(manifest),'raw_responses':32,'all_actual_NAS_bytes_verified':True})
    print(json.dumps({'trial':TRIAL,'seeds':len(seeds),'reused_members':len(manifest),'max_calls':MAX_CALLS}),flush=True)


def capture():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'capture.json').exists()
    plan=read_json(OUT/'plan.json'); assert file_hash(__file__)==plan['diagnostic_code_ref']['sha256']
    assert file_hash(CURL)=='73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    queue=deepcopy(plan['source_contract']['seeds']); seen={r['url'] for r in read_json(OUT/'source112/capture.json')['sources']}
    rows=[]; received=0
    while queue and len(rows)<MAX_CALLS and received<RAW_CAP:
        item=queue.pop(0); url=item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); i=len(rows); directory=OUT/'raw'/f'{i:03}'; directory.mkdir(parents=True)
        body=directory/'response.body'; cap=min(4194304,RAW_CAP-received)
        args=[str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0','--connect-timeout','10',
            '--max-time','20','--max-redirs','0','--max-filesize',str(cap),'--user-agent','Mozilla/5.0','--header','Accept: text/html,application/pdf,*/*',
            '--output',str(body),'--write-out','%{json}',url]
        row={**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}; started=time.perf_counter()
        try:
            process=subprocess.run(args,capture_output=True,timeout=25); metrics=json.loads(process.stdout.decode('utf-8'))
            row.update(returncode=process.returncode,http_status=metrics.get('http_code'),content_type=metrics.get('content_type'),
                redirect_url=metrics.get('redirect_url'),redirects=metrics.get('num_redirects'),normal_TLS_verification=True,
                native_error=process.stderr.decode('utf-8',errors='replace')[:500])
            if body.exists():
                raw=body.read_bytes(); received+=len(raw); row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=len(raw))
            else: raw=b''
            assert process.returncode==0 and row['redirects']==0 and len(raw)<=cap
            if row['http_status'] in [301,302,303,307,308] and allowed(row['redirect_url'] or ''):
                queue.append({**item,'url':row['redirect_url'],'redirected_from':url})
            assert 200<=row['http_status']<300 and raw
            selected=[]
            if raw.startswith(b'%PDF-'):
                assert b'%%EOF' in raw[-2048:]; row['format']='pdf'
            else:
                assert b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower(); row['format']='html'
                if item['kind']=='category':
                    catalog=category(url,raw); write_json(directory/'category.json',catalog); selected=catalog['selected']
                    if catalog['next_page']: selected.append(catalog['next_page'])
                    row['directory_cards']=len(catalog['cards']); row['reached_initial_boundary']=catalog['reached_before_initial_release']
                elif item['kind']=='release':
                    links,selected=attachments(url,raw); write_json(directory/'links.json',{'links':links,'selected':selected})
                else: raise AssertionError('Chart link returned HTML')
            for link in selected: queue.append({**link,'parent':{'url':url,'sha256':row['sha256']}})
            row['status']='received'
        except Exception as exc: row.update(status='unavailable',error_type=type(exc).__name__)
        row['seconds']=time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({'call':len(rows),**{k:row.get(k) for k in ['kind','status','http_status','bytes','format','directory_date','error_type']}}),flush=True)


def finish():
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review=read_json(OUT/'review.json'); execution=read_json(OUT/'execution.json'); plan=read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status']=='running'
    assert review['status']=='blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for path in CODE: assert file_hash(path)==plan['source_contract']['code_refs'][path.name]['sha256']
    bundle=store.freeze_tree(OUT)
    seconds=(datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    size=sum(p.stat().st_size for directory in [OUT,PREP] for p in directory.rglob('*') if p.is_file())
    calls=read_json(OUT/'capture.json')['calls']; assert seconds<=3600 and size<=CAP and calls<=MAX_CALLS
    usage={'seconds':seconds,'storage_bytes':size,'data_calls':calls}
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report={'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-semiconductor-history.json'; write_json(path,report)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==report
    print(json.dumps({'evidence_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['start','capture','finish'])
    {'start':start,'capture':capture,'finish':finish}[ap.parse_args().action]()
