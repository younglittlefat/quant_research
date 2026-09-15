"""Source154 bounded main-site monthly originals from observed SAFE catalog links."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
import argparse
import json
import re
import shutil
import subprocess
import sys

from aer_safe_conversion_source import NoRedirect, Links, decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-safe-history-source-v1'
PREP=ROOT/'artifacts/aer-safe-history-preparation-v1'
TRIAL='AER-SAFE-HISTORY-SOURCE-154'
OLD_DIRECTION='safe-bank-conversion-cross-border-monthly-originals'
DIRECTION='safe-bank-conversion-cross-border-full-monthly-originals'
BEFORE='4f04a814802652fb172738feb0c18fb68e1a481f4f9b3026d3e7875ff35b76be'
PARENT='87d215ac26a5948983c2a041dc4366a8aca93a47'
MONTHS=[f'{y}-{m:02}' for y in range(2021,2027) for m in range(1,13) if f'{y}-{m:02}'<='2026-07']
SECONDS=1500
CAP=80*1024**2
CODE=['tools/aer_safe_history_source.py','docs/adaptive-etf-safe-history-source.md',
      'tools/aer_safe_conversion_source.py','tools/aer_treasury_calendar_source.py',
      'tools/aer_safe_monthly_inspect.py','tools/aer_safe_monthly_verify.py']
SEED_PARENT='https://www.safe.gov.cn/safe/sjjd/index_3.html'
SEED='https://www.safe.gov.cn/safe/sjjd/index_4.html'
TITLE=re.compile(r'国家外汇管理局公布(202[1-6])年(\d+)月(?:份)?银行结售汇和银行代客涉外收付款数据')


def now():return datetime.now(timezone.utc).isoformat()
def ref(p):return {'path':str(p),'sha256':file_hash(p)}
def ledger():return MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)


def start():
    s=CentralStore();l=ledger();before=l.status();state=before['state'];h=l.handoff(compact=True);old=deepcopy(l.mandate(state))
    prior=read_json(ROOT/'reports/aer-safe-monthly-review.json')
    assert before['sha256']==BEFORE==prior['ledger_sha256'] and h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials']
    assert h['next_round']==214 and state['used']['trials']==old['budget']['trials']==153 and state['used']['attempts']==old['budget']['attempts']==152
    assert old['plan_allocation']=={'engineering':130,'research':23} and h['budget_remaining']['data_calls']==0
    assert h['budget_remaining']['seconds']+1200>=SECONDS and h['budget_remaining']['storage_bytes']>=CAP
    assert state['directions'][OLD_DIRECTION]['status']=='active'
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==PARENT and not OUT.exists() and not PREP.exists()
    source=state['trials']['AER-SAFE-MONTHLY-SOURCE-153']['outcome']['evidence_refs'][0]
    manifest=read_json(s.resolve(source['sha256']))['files']
    selected={n:o for n,o in manifest.items() if n.startswith(('raw/','inputs/source152/')) or n in
        ['network-calls.json','monthly-release-inventory.json','inspection-summary.json','independent-readback.json','published-current-comparison.json',
         'original-cumulative-comparison.json','regional-published-comparison.json','review.json']}
    assert sum(o['byte_size'] for o in selected.values())<32*1024**2
    old_inventory=read_json(s.resolve(selected['monthly-release-inventory.json']['sha256']))
    retained={a['month']:a for a in old_inventory['articles'] if a['source_scope']=='national'}
    assert len(retained)==15 and set(retained)<=set(MONTHS)
    missing=sorted(set(MONTHS)-set(retained));assert len(missing)==52
    calls=read_json(s.resolve(selected['network-calls.json']['sha256']))['calls']
    parent=next(c for c in calls if c.get('url')==SEED_PARENT)
    assert SEED in {x['url'] for x in read_json(s.resolve(selected[parent['html_projection']]['sha256']))['links']}
    PREP.mkdir();write_json(PREP/'lane-before.json',before);write_json(PREP/'handoff-before.json',h)
    cmd=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','结售汇','--limit','50']
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'search-stdout.txt').write_bytes(p.stdout);(PREP/'search-stderr.txt').write_bytes(p.stderr)
    write_json(PREP/'search-process.json',{'command':cmd,'returncode':p.returncode,
        'previous_goal_turn':'Progress: source153 captured 19 releases, verified 380 printed fields, changed the required version/clock acquisition, archived and committed with fresh-process post. No live process.'})
    assert p.returncode==0;search=json.loads(p.stdout.decode('utf-8-sig'));assert search['continuous']['ledger_sha256']==BEFORE
    write_json(PREP/'storage-search.json',search)
    memory=state['trials']['AER-SAFE-MONTHLY-SOURCE-153']['outcome']['finding']['memory_application']+' Full main-site monthly acquisition only; retain four branch versions, current-series/cumulative conflicts, nonresident domestic-flow definitions and late June2026 clock. No economic candidate.'
    mandate=deepcopy(old);mandate['budget']['trials']+=1;mandate['budget']['attempts']+=1;mandate['budget']['data_calls']+=90;mandate['budget']['seconds']+=1200
    mandate['plan_allocation']['engineering']+=1;mandate['requirements_ref']=ref(ROOT/CODE[1])
    pf={'source153_ref':source,'review153_ref':prior['review_ref'],'source153_selection':selected,'retained_national_months':sorted(retained),
        'missing_national_months':missing,'months':MONTHS,'memory_application':memory,'git_parent':PARENT,'before_sha256':BEFORE,
        'code_refs':{n:ref(ROOT/n) for n in CODE},'search_counts':{'legacy':len(search['legacy']['matches']),
        'continuous':len(search['continuous']['matches']),'truncated':search['legacy']['results_truncated'],'external_scan':search['legacy']['external_scan']},
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()}}
    write_json(PREP/'preflight.json',pf);write_json(PREP/'mandate.json',mandate)
    for name in CODE:
        dest=PREP/'code'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    prep=s.freeze_tree(PREP)
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source153 identified 52 missing national originals and exact catalog links. Add one engineering plan/attempt, 90 GETs and 1200 seconds; storage total unchanged. Preserve all old charges, trials, science and exposure.'})
    revised=l.status()['state'];expected=deepcopy(state['directions']);expected[OLD_DIRECTION]['status']='prior_mandate'
    assert revised['directions']==expected and revised['versions'][:-1]==state['versions']
    for key in ['used','trials','exposures','rounds','confirmations']:assert revised[key]==state[key]
    original=state['directions'][OLD_DIRECTION]
    direction={k:deepcopy(original[k]) for k in ['mechanism','scope','data_status','first_falsifier','memory_query']}
    direction.update(direction_id=DIRECTION,difference='Same source mechanism explicitly reopened for the frozen 52 missing national monthly originals, with 15 retained national pages and four branch versions preserved.',
        priority_reason='Complete original publication coverage before any A214 design.',memory_application=memory,history_refs=[source,prior['review_ref'],prep],
        reopening={'reason':'The finished source153 subset lacks 52 national originals; the bounded budget revision moved its direction to prior_mandate. Continue the same source mechanism under the new administrative version.',
            'evidence_refs':[source,prior['review_ref'],prep]})
    l.direction(direction)
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check','window':{'start':'2021-07-01','end':'2026-07-16'},
        'resources':{'seconds':SECONDS,'data_calls':90,'storage_bytes':CAP},'expected':'Actual catalog links may yield the 52 missing main-site original monthly releases and complete the frozen 67-month original-report scope.',
        'falsifier':'Unobserved/ambiguous URLs, missing reports, incorrect fields or unproven clock/version semantics prevent full historical input admission.',
        'diagnostic_question':'Are all intended main-site monthly originals actually obtainable, and what original numbers/publication and version differences do they support?',
        'diagnostic_code_ref':ref(__file__),'memory_application':memory,'data_refs':[source,prior['review_ref'],prep],
        'source_contract':{'months':MONTHS,'missing_national_months':missing,'retained_national_months':sorted(retained),
            'seed_parent':SEED_PARENT,'seed':SEED,'max_catalog_GETs':38,'max_original_GETs':52,'max_GETs':90,'max_searches':0,
            'allowed_host':'www.safe.gov.cn','max_response_bytes':8*1024**2,'timeout_seconds':30,'automatic_retries':0,'automatic_redirects':False,
            'follow':'Actual next-page catalog links only; freeze canonical monthly URL selection before original GETs. Never refetch successful source152/153 URLs.',
            'candidate_designed':False,'new_accounts':0,'full_Base_prepare_required_before_design':True}}
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Walk the observed monthly catalog route, freeze actual original URLs, acquire and inspect the full intended monthly scope.'})
    l.plan(plan);token=l.claim(TRIAL,owner='primary-agent-safe-history',lease_seconds=1800)['token']
    OUT.mkdir();write_json(OUT/'execution.json',{'token':token,'started_at':now()});write_json(OUT/'plan.json',plan);write_json(OUT/'network-calls.json',{'calls':[]})
    shutil.copytree(PREP,OUT/'provenance/preparation');write_json(OUT/'preparation-ref.json',prep)
    for name,obj in selected.items():
        dest=OUT/'inputs/source153'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(s.resolve(obj['sha256']),dest)
        assert file_hash(dest)==obj['sha256']
    print(json.dumps({'trial':TRIAL,'missing_national_months':missing,'preparation_ref':prep,'search_counts':pf['search_counts']},ensure_ascii=False))


def parent_projection(url):
    for folder in [OUT,OUT/'inputs/source153']:
        for c in read_json(folder/'network-calls.json')['calls']:
            if c.get('url')==url and c.get('html_projection'):return folder/c['html_projection']
    raise ValueError('parent not captured')


def capture(url,parent,kind,month=None):
    l=ledger();assert l.status()['state']['trials'][TRIAL]['status']=='running';log=read_json(OUT/'network-calls.json')
    assert urlsplit(url).scheme=='https' and urlsplit(url).hostname=='www.safe.gov.cn' and not urlsplit(url).username and not urlsplit(url).password
    assert kind in ['catalog','monthly'] and (kind!='monthly' or month in read_json(PREP/'preflight.json')['missing_national_months'])
    assert len(log['calls'])<90 and sum(c['kind']==kind for c in log['calls'])<({'catalog':38,'monthly':52}[kind])
    old=read_json(OUT/'inputs/source153/network-calls.json')['calls']+read_json(OUT/'inputs/source153/inputs/source152/network-calls.json')['calls']
    assert url not in {c.get('url') for c in old+log['calls']}
    pp=parent_projection(parent);assert url in {r['url'] for r in read_json(pp)['links']}
    d=OUT/'raw'/f"{len(log['calls']):03}";d.mkdir(parents=True)
    c={'kind':kind,'url':url,'parent':parent,'parent_ref':ref(pp),'month':month,'started_at':now()};log['calls'].append(c);write_json(OUT/'network-calls.json',log)
    try:
        try:response=build_opener(NoRedirect).open(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30)
        except HTTPError as exc:response=exc
        with response:
            raw=response.read(8*1024**2+1);(d/'response.body').write_bytes(raw);(d/'headers.txt').write_text(str(response.headers),encoding='utf-8')
            c.update(status=response.code,final_url=response.url,byte_size=len(raw),body_ref=ref(d/'response.body'),headers_ref=ref(d/'headers.txt'),
                content_type=response.headers.get('Content-Type'),http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            assert len(raw)<=8*1024**2
            if response.code==200 and 'html' in (c['content_type'] or '').lower():
                text,encoding=decode_html(raw,c['content_type']);p=Links();p.feed(text);(d/'decoded.html').write_text(text,encoding='utf-8')
                write_json(d/'html.json',{'encoding':encoding,'text':'\n'.join(p.text),'links':[{'url':urljoin(url,r['href']),'href':r['href'],'text':' '.join(r['text'].split())} for r in p.links]})
                c['html_projection']=(d/'html.json').relative_to(OUT).as_posix()
    except (URLError,TimeoutError) as exc:c.update(status='transport_failed',error_type=type(exc).__name__)
    c['finished_at']=now();write_json(d/'receipt.json',c);write_json(OUT/'network-calls.json',log)
    l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=1800)
    print(json.dumps({k:c.get(k) for k in ['kind','month','url','status','byte_size']},ensure_ascii=False),flush=True)
    return c


def walk():
    assert not read_json(OUT/'network-calls.json')['calls'] and not (OUT/'original-selection.json').exists()
    wanted=set(read_json(PREP/'preflight.json')['missing_national_months']);found={};catalogs=[];url=SEED;parent=SEED_PARENT;duplicates=[]
    while len(catalogs)<38:
        c=capture(url,parent,'catalog');catalogs.append(c)
        if not c.get('html_projection'):break
        links=read_json(OUT/c['html_projection'])['links']
        for r in links:
            m=TITLE.search(r['text'])
            if m:
                month=f'{m.group(1)}-{int(m.group(2)):02}'
                if month in wanted and re.fullmatch(r'https://www\.safe\.gov\.cn/safe/\d{4}/\d{4}/\d+\.html',r['url']):
                    row={'month':month,'url':r['url'],'parent':url,'title':m.group(0)}
                    if month in found and found[month]['url']!=r['url']:duplicates.append({'existing':found[month],'alternative':row})
                    else:found.setdefault(month,row)
        if wanted<=set(found):break
        next_links={r['url'] for r in links if '下一页' in r['text'] and '/safe/sjjd/index_' in r['url']}
        if len(next_links)!=1:break
        parent=url;url=next_links.pop()
    selection={'originals':[found[m] for m in sorted(found)],'missing_months':sorted(wanted-set(found)),
        'duplicate_month_URLs':duplicates,'catalogs':len(catalogs),'candidate_designed':False,'code_ref':ref(__file__)}
    write_json(OUT/'original-selection.json',selection)
    s=CentralStore();obj=s.stage_object(OUT/'original-selection.json');s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==selection
    write_json(OUT/'original-selection-ref.json',obj)
    print(json.dumps({'catalogs':len(catalogs),'selected_originals':len(found),'missing':selection['missing_months'],'duplicates':duplicates,'selection_ref':obj},ensure_ascii=False))


def originals():
    selection=read_json(OUT/'original-selection.json');assert not selection['duplicate_month_URLs']
    assert not any(c['kind']=='monthly' for c in read_json(OUT/'network-calls.json')['calls'])
    for row in selection['originals']:capture(row['url'],row['parent'],'monthly',row['month'])


def finish():
    s=CentralStore();l=ledger();r=read_json(OUT/'review.json');e=read_json(OUT/'execution.json');pf=read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status']=='running' and not r['candidate_designed'] and not r['source_ready_for_new_design']
    for name in CODE:assert file_hash(ROOT/name)==pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    calls=read_json(OUT/'network-calls.json')['calls'];assert len(calls)<=90 and all(c.get('finished_at') for c in calls)
    usage={'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
        'data_calls':len(calls),'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds']<=SECONDS and usage['storage_bytes']<=CAP
    l.heartbeat(e['token'],lease_seconds=1800);bundle=s.freeze_tree(OUT)
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,
        reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':r['explanation'],'next_action':r['next_action'],'resume_condition':r['reopen_condition'],'evidence_refs':[bundle]})
    report={'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    p=ROOT/'reports/aer-safe-history-source.json';write_json(p,report);obj=s.stage_object(p);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['start','walk','originals','finish']);a=p.parse_args();{'start':start,'walk':walk,'originals':originals,'finish':finish}[a.action]()
