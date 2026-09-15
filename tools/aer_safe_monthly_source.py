"""Bounded source153 original SAFE monthly releases; continue the active direction."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
import argparse
import json
import shutil
import subprocess
import sys

from aer_safe_conversion_source import NoRedirect, Links, decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-safe-monthly-source-v1'
PREP = ROOT/'artifacts/aer-safe-monthly-preparation-v1'
TRIAL = 'AER-SAFE-MONTHLY-SOURCE-153'
DIRECTION = 'safe-bank-conversion-cross-border-actual-source'
PARENT = '9b2247b24999dc55f601164b1e68e438a495ab48'
BEFORE = 'b8e8de32f8a89b743e98c69e25bdcc1f7022a4b464b4a478a75ce779fdc7beb1'
MONTHS = [f'{y}-{m:02}' for y, end in [(2021,12),(2026,7)] for m in range(1,end+1)]
QUERIES = [f'国家外汇管理局公布{int(m[:4])}年{int(m[5:])}月银行结售汇和银行代客涉外收付款数据' for m in MONTHS]
SECONDS = 900
CAP = 96*1024**2
CODE = ['tools/aer_safe_monthly_source.py','docs/adaptive-etf-safe-monthly-source.md',
        'tools/aer_safe_conversion_source.py','tools/aer_treasury_calendar_source.py']
MEMBERS = ['network-calls.json','current-monthly-inventory.json','publication-clock-inventory.json',
           'regional-reconciliation.json','discrepancy-summary.json','review.json']


def now(): return datetime.now(timezone.utc).isoformat()
def ref(p): return {'path':str(p),'sha256':file_hash(p)}
def ledger(): return MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)


def start():
    s = CentralStore(); l = ledger(); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    old = deepcopy(l.mandate(state)); prior = read_json(ROOT/'reports/aer-safe-conversion-review.json')
    assert before['sha256'] == BEFORE == prior['ledger_sha256'] and h['mode'] == 'waiting_data'
    assert h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert state['directions'][DIRECTION]['status'] == 'active'
    assert state['used']['trials'] == old['budget']['trials'] == 152 and state['used']['attempts'] == old['budget']['attempts'] == 151
    assert h['budget_remaining']['data_calls'] == 0 and old['plan_allocation'] == {'engineering':129,'research':23}
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists(); PREP.mkdir()
    write_json(PREP/'lane-before.json',before); write_json(PREP/'handoff-before.json',h)
    command = [sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query','结售汇','--limit','50']
    p = subprocess.run(command,cwd=ROOT,capture_output=True,timeout=120)
    (PREP/'search-stdout.txt').write_bytes(p.stdout); (PREP/'search-stderr.txt').write_bytes(p.stderr)
    write_json(PREP/'search-process.json',{'command':command,'returncode':p.returncode,'previous_goal_turn':'Progress: source152 source/audit/closeout committed and fresh-process post verified; current-vintage monthly clock gap determines new original-release acquisition. No live process.'})
    assert p.returncode == 0
    search = json.loads(p.stdout.decode('utf-8-sig')); assert search['continuous']['ledger_sha256'] == BEFORE
    write_json(PREP/'storage-search.json',search)
    previous = state['trials']['AER-SAFE-CONVERSION-SOURCE-152']['outcome']['evidence_refs'][0]
    manifest = read_json(s.resolve(previous['sha256']))['files']; selection = {n:manifest[n] for n in MEMBERS}
    previous_review = read_json(s.resolve(selection['review.json']['sha256']))
    assert not previous_review['source_ready_for_new_design'] and previous_review['monthly_first_visible_records'] == 0
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['data_calls'] += 43; mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(ROOT/CODE[1])
    memory = previous_review['memory_application']+' Continue the identical active source direction. Preserve source152 originals and all 26 / 43 differences plus three scope gaps. This is acquisition of monthly originals, not an A203 parameter retry or new formula.'
    pf = {'before_sha256':BEFORE,'git_parent':PARENT,'source152_ref':previous,'source152_selection':selection,
        'history61_ref':prior['history_ref'],'review152_ref':prior['review_ref'],'code_refs':{n:ref(ROOT/n) for n in CODE},
        'search_counts':{'legacy':len(search['legacy']['matches']),'continuous':len(search['continuous']['matches']),
            'truncated':search['legacy']['results_truncated'],'external_scan':search['legacy']['external_scan']},
        'memory_application':memory,'months':MONTHS,'queries':QUERIES,
        'tracked_source_hashes':{n:file_hash(ROOT/n) for n in subprocess.check_output(['git','ls-files','src'],cwd=ROOT,text=True).splitlines()}}
    write_json(PREP/'preflight.json',pf); write_json(PREP/'mandate.json',mandate)
    for name in CODE:
        target = PREP/'code'/name; target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    prep = s.freeze_tree(PREP)
    plan = {'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},'resources':{'seconds':SECONDS,'data_calls':43,'storage_bytes':CAP},
        'expected':'Original monthly release pages may establish directly published fields and own historical release timestamps, distinct from updated all-history wrappers.',
        'falsifier':'Missing original reports, wrong periods/units, unexplained version differences or ambiguous clocks prevent complete historical input admission.',
        'diagnostic_question':'Which actual monthly fields and publication/version facts are supported for the frozen 19 months, and how do they compare with source152 current-vintage values?',
        'diagnostic_code_ref':ref(__file__),'memory_application':memory,'data_refs':[prep,previous,prior['history_ref']],
        'source_contract':{'months':MONTHS,'queries':QUERIES,'max_searches':19,'max_GETs':24,'domains':['safe.gov.cn'],
            'max_response_bytes':8*1024**2,'timeout_seconds':30,'automatic_retries':0,'automatic_redirects':False,
            'follow':'Only actual search result URLs or linked monthly originals/appendices relevant to the frozen periods. Never refetch source152 successful URLs.',
            'candidate_designed':False,'new_accounts':0,'complete_input_qualification':False}}
    l.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source152 establishes explicit current-vintage clock and regional gaps. Add one engineering plan/attempt and 43 bounded requests for 19 original monthly releases; no time/storage increase, old budget reset or scientific change.'})
    changed = l.status()['state']
    for key in ['used','trials','directions','exposures','rounds','confirmations']: assert changed[key] == state[key]
    assert changed['versions'][:-1] == state['versions']
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':plan['expected'],'next_action':'Acquire the frozen 19 monthly originals with own clocks and compare published fields to current vintage before any design.'})
    l.plan(plan); token = l.claim(TRIAL,owner='primary-agent-safe-monthly',lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json',{'token':token,'started_at':now()}); write_json(OUT/'plan.json',plan)
    write_json(OUT/'preparation-ref.json',prep); write_json(OUT/'network-calls.json',{'calls':[]})
    for name,obj in selection.items():
        target = OUT/'inputs/source152'/name; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(s.resolve(obj['sha256']),target); assert file_hash(target) == obj['sha256']
    print(json.dumps({'trial':TRIAL,'queries':QUERIES,'preparation_ref':prep,'search_counts':pf['search_counts']},ensure_ascii=False))


def search_begin(indices):
    l = ledger(); assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    log = read_json(OUT/'network-calls.json'); assert len(indices) <= 4
    for i in indices:
        assert 0 <= i < 19 and not any(c.get('query_index') == i for c in log['calls'])
        assert len(log['calls']) < 43
        log['calls'].append({'kind':'search','query_index':i,'month':MONTHS[i],'query':QUERIES[i],'domains':['safe.gov.cn'],'started_at':now()})
    write_json(OUT/'network-calls.json',log)
    print(json.dumps({'search_query':[{'q':QUERIES[i],'domains':['safe.gov.cn']} for i in indices]},ensure_ascii=False))


def search_done(indices, filename):
    log = read_json(OUT/'network-calls.json'); p = OUT/filename; read_json(p)
    for i in indices:
        c = next(c for c in log['calls'] if c.get('query_index') == i)
        assert not c.get('finished_at');c.update(finished_at=now(),status='returned',response_ref=ref(p))
    write_json(OUT/'network-calls.json',log)


def capture(url, month, parent):
    l = ledger(); assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and month in MONTHS
    log = read_json(OUT/'network-calls.json'); parts = urlsplit(url)
    assert parts.scheme in ['http','https'] and parts.hostname and (parts.hostname == 'safe.gov.cn' or parts.hostname.endswith('.safe.gov.cn'))
    assert not parts.username and not parts.password and len(log['calls']) < 43
    gets = [c for c in log['calls'] if c['kind'] == 'GET']; assert len(gets) < 24 and url not in {r['url'] for r in gets}
    assert url not in {r['url'] for r in read_json(OUT/'inputs/source152/network-calls.json')['calls']}
    if parent:
        pc = next(c for c in gets if c['url'] == parent and c.get('html_projection'))
        assert url in {r['url'] for r in read_json(OUT/pc['html_projection'])['links']}
        observed_ref = ref(OUT/pc['html_projection'])
    else:
        matches = [p for p in OUT.glob('web-search-*.json') if url in p.read_text(encoding='utf-8')]; assert matches
        observed_ref = ref(matches[0])
    d = OUT/'raw'/f'{len(gets):03}'; d.mkdir(parents=True)
    c = {'kind':'GET','url':url,'month':month,'parent':parent,'observed_ref':observed_ref,'started_at':now()}
    log['calls'].append(c); write_json(OUT/'network-calls.json',log)
    try:
        try: response = build_opener(NoRedirect).open(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30)
        except HTTPError as exc: response = exc
        with response:
            raw = response.read(8*1024**2+1); (d/'response.body').write_bytes(raw)
            (d/'headers.txt').write_text(str(response.headers),encoding='utf-8')
            c.update(status=response.code,final_url=response.url,byte_size=len(raw),body_ref=ref(d/'response.body'),headers_ref=ref(d/'headers.txt'),
                content_type=response.headers.get('Content-Type'),http_date=response.headers.get('Date'),http_last_modified=response.headers.get('Last-Modified'))
            assert len(raw) <= 8*1024**2
            if response.code == 200 and ('html' in (c['content_type'] or '').lower() or raw.lstrip().lower().startswith((b'<!doctype',b'<html'))):
                text,encoding = decode_html(raw,c['content_type']); parser = Links();parser.feed(text)
                (d/'decoded.html').write_text(text,encoding='utf-8')
                write_json(d/'html.json',{'encoding':encoding,'text':'\n'.join(parser.text),
                    'links':[{'url':urljoin(url,r['href']),'href':r['href'],'text':' '.join(r['text'].split())} for r in parser.links]})
                c['html_projection'] = (d/'html.json').relative_to(OUT).as_posix()
    except (URLError,TimeoutError) as exc:c.update(status='transport_failed',error_type=type(exc).__name__)
    c['finished_at'] = now();write_json(d/'receipt.json',c);write_json(OUT/'network-calls.json',log)
    l.heartbeat(read_json(OUT/'execution.json')['token'],lease_seconds=1800)
    print(json.dumps({k:v for k,v in c.items() if k not in ['observed_ref','body_ref','headers_ref']},ensure_ascii=False),flush=True)


def finish():
    s = CentralStore(); l = ledger(); r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed'] and not r['source_ready_for_new_design']
    for name in CODE:assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name) == digest
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) <= 43 and all(c.get('finished_at') for c in calls)
    usage = {'seconds':(datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
        'data_calls':len(calls),'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.heartbeat(e['token'],lease_seconds=1800); bundle = s.freeze_tree(OUT)
    l.finish(e['token'],outcome={'finding':r,'evidence_refs':[bundle]},usage=usage,
        reflection={k:r[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.decide({'mode':'waiting_data','reason':r['explanation'],'next_action':r['next_action'],
        'resume_condition':r['reopen_condition'],'evidence_refs':[bundle]})
    report = {'result':r,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),'usage':usage,'handoff':l.handoff(compact=True)}
    p = ROOT/'reports/aer-safe-monthly-source.json';write_json(p,report);obj = s.stage_object(p);s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']}))


if __name__ == '__main__':
    p = argparse.ArgumentParser();p.add_argument('action',choices=['start','search-begin','search-done','capture','finish'])
    p.add_argument('--indices',type=int,nargs='+');p.add_argument('--file');p.add_argument('--url');p.add_argument('--month');p.add_argument('--parent')
    a = p.parse_args()
    if a.action == 'search-begin':search_begin(a.indices)
    elif a.action == 'search-done':search_done(a.indices,a.file)
    elif a.action == 'capture':capture(a.url,a.month,a.parent)
    else:{'start':start,'finish':finish}[a.action]()
