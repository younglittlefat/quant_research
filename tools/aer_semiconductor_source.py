"""Bounded public SIA/WSTS source discovery; no economic candidate or replay."""
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import argparse
import json
import shutil
import subprocess
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-semiconductor-source-v1'
PREP = ROOT/'artifacts/aer-semiconductor-source-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v43'
TRIAL = 'AER-SEMICONDUCTOR-SOURCE-112'
DIRECTION = 'semiconductor-public-billings-source'
CURL = Path('C:/Windows/System32/curl.exe')
HOSTS = {'www.semiconductors.org', 'www.wsts.org'}
CAP = 67108864
MAX_CALLS = 32
RAW_CAP = 25165824
RESPONSE_CAP = 4194304
CODE = [Path(__file__), ROOT/'docs/adaptive-etf-semiconductor-source.md', ROOT/'tests/test_semiconductor_source.py']


def allowed(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in HOSTS and p.port in [None, 443] and not p.username and not p.password


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []; self.anchor = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'a' and a.get('href'):
            self.anchor = {'tag': tag, 'href': a['href'], 'text': '', 'rel': a.get('rel', '')}
        elif tag in ['link', 'script', 'img'] and (a.get('href') or a.get('src')):
            self.links.append({'tag': tag, 'href': a.get('href') or a.get('src'), 'text': a.get('alt', ''),
                'rel': a.get('rel', ''), 'type': a.get('type', '')})

    def handle_data(self, data):
        if self.anchor is not None: self.anchor['text'] += data

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None:
            self.links.append(self.anchor); self.anchor = None


def select_links(url, raw):
    parser = Links(); parser.feed(raw.decode('utf-8-sig'))
    links = [{**r, 'url': urljoin(url, r['href'])} for r in parser.links]
    selected = []
    for row in links:
        candidate = row['url']; path = urlsplit(candidate).path.lower()
        if not allowed(candidate) or any(r['url'] == candidate for r in selected): continue
        kind = None
        if url == 'https://www.wsts.org/67/Historical-Billings-Report' and path.endswith(('.xlsx', '.pdf')):
            kind = 'wsts_history_download'
        elif url == 'https://www.semiconductors.org/policies/tax/market-data/' and row['tag'] == 'a' and '/global-semiconductor-sales-' in path:
            kind = 'sia_visible_monthly_release'
        elif url.startswith('https://www.semiconductors.org/global-semiconductor-sales-') and path.endswith('.pdf') and ('chart' in row['text'].lower() or 'graph' in row['text'].lower()):
            kind = 'sia_release_chart'
        if kind: selected.append({'url': candidate, 'kind': kind, 'anchor_text': row['text']})
    return links, selected[:12]


def start():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    history_report = read_json(ROOT/'reports/aer-semiconductor-history-review.json')
    assert before['sha256'] == history_report['ledger_sha256'] == '5b637b7b98cc7b35574b76f89fa2fc3150c9599d5377906cee6f4e11624c756b'
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 111
    assert state['used']['attempts'] == old['budget']['attempts'] == 110
    assert state['used']['data_calls'] == old['budget']['data_calls'] and old['plan_allocation'] == {'engineering':92,'research':19}
    assert old['budget']['storage_bytes']-state['used']['storage_bytes'] >= CAP
    assert old['budget']['seconds']-state['used']['seconds'] >= 3600
    assert not OUT.exists() and not PREP.exists() and DIRECTION not in state['directions']
    assert file_hash(CURL) == '73d24149ff289afc49ec41f08918ef9faa727d39ad993e929757dc2ddafab805'
    history = history_report['review_ref']; manifest = read_json(store.resolve(history['sha256']))['files']
    for name in ['history-application.json', 'web-discovery.json']:
        assert file_hash(HISTORY/name) == file_hash(store.resolve(manifest[name]['sha256']))
    application = read_json(HISTORY/'history-application.json')
    seeds = [{'kind':'seed', 'url':r['url'], 'parent':None} for r in read_json(HISTORY/'web-discovery.json')['pages']]
    assert len(seeds) == 11 and all(allowed(r['url']) for r in seeds)
    preflight = ledger.preflight(); contract = ref(CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'preflight.json', preflight)
    write_json(PREP/'history-application.json', application); write_json(PREP/'seeds.json', seeds)
    write_json(PREP/'curl-runtime.json', {'path':str(CURL),'sha256':file_hash(CURL)})
    write_json(PREP/'previous-goal-turn.json', {'classification':'progress','commit':'899853842b665adfecfb5535baeff1b44daa27c9',
        'evidence':'history-v43 exact histories and two action originals recovered; source readiness remains false'})
    for path in CODE: shutil.copyfile(path, PREP/path.name)
    mandate = deepcopy(old)
    for key, delta in [('trials',1), ('attempts',1), ('data_calls',MAX_CALLS)]: mandate['budget'][key] += delta
    mandate['plan_allocation'] = {'engineering':93,'research':19}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget','plan_allocation','requirements_ref']: restored[key] = old[key]
    assert restored == old
    for key in ['seconds','storage_bytes']: assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'After history-v43 actual source discovery, add one engineering plan/attempt and32bounded public source requests. Existing time/storage sufficient; preserve111old plans, exposures, all failures and scientific criteria.'})
    after = ledger.status()
    for key in ['used','trials','directions','exposures','rounds','confirmations']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'revision-preservation.json', {'revision_sha256':revision['sha256'], 'budget_delta':{'trials':1,'attempts':1,'data_calls':32},
        'old_state_and_science_preserved':True,'other_ceilings_unchanged':True})
    prep = store.freeze_tree(PREP); refs = [history, prep, contract]; memory = application['memory_application']+' '+application['current_counterevidence']
    ledger.direction({'direction_id':DIRECTION,'mechanism':'公开半导体出货销售额原稿、修订与时点来源检查',
        'difference':'Aggregate nominal shipment billings source; distinct from corporate earnings diffusion, SHIBOR liquidity and petroleum balances. No trading formula.',
        'scope':{'assets':['512480.SH','511260.SH'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Missing original period/clock, revised current table substituted for historical release, or ambiguous three-month average blocks readiness.',
        'priority_reason':'Actual public WSTS download and dated SIA archive routes can establish or reject a complete input path before design.',
        'memory_query':'semiconductor','memory_application':memory,'history_refs':refs})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Source-only public archive and vintage inspection before A210.',
        'next_action':'Read eleven fixed official pages and bounded directly linked history downloads, visible monthly releases and PDF charts.'})
    plan = {'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-07-01','end':'2026-07-16'},
        'expected':'Actual directory, methodology, dated reports and current historical tables clarify a public input route; sparse documents remain unqualified.',
        'falsifier':'Incomplete dates, unclear public clock or revisions prevent development; no current-table backdating or economic negative conclusion.',
        'resources':{'seconds':3600.,'data_calls':MAX_CALLS,'storage_bytes':CAP},
        'diagnostic_question':'Which original SIA/WSTS sales fields, public clocks, source versions and complete historical routes can be recovered?',
        'memory_application':memory,'diagnostic_code_ref':ref(__file__),'data_refs':refs,
        'source_contract':{'seeds':seeds,'allowed_hosts':sorted(HOSTS),'max_calls':MAX_CALLS,'per_response_bytes':RESPONSE_CAP,
            'total_raw_bytes':RAW_CAP,'native_timeout_seconds':20,'retries':0,'automatic_redirects':0,
            'observed_same_host_redirect_followups':True,'links_per_parent_cap':12,
            'follow_rules':'select_links: WSTS history xlsx/pdf; current SIA category monthly release anchors; directly linked release chart PDFs. No synthetic archive paths or API requests.',
            'candidate_designed':False,'source_ready_for_development':False,'first_vintage_certified':False,
            'code_refs':{p.name:ref(p) for p in CODE}}}
    ledger.plan(plan); token = ledger.claim(TRIAL,owner='primary-agent-semiconductor-source',lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json',plan)
    write_json(OUT/'execution.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    for path in CODE: shutil.copyfile(path,OUT/path.name)
    print(json.dumps({'trial':TRIAL,'seeds':len(seeds),'max_calls':MAX_CALLS,'storage_cap':CAP}),flush=True)


def capture():
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running' and not (OUT/'capture.json').exists()
    plan = read_json(OUT/'plan.json')
    assert file_hash(__file__) == plan['diagnostic_code_ref']['sha256']
    queue = deepcopy(plan['source_contract']['seeds']); seen = set(); rows = []; received = 0
    while queue and len(rows)<MAX_CALLS and received<RAW_CAP:
        item = queue.pop(0); url = item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); i = len(rows); directory = OUT/'raw'/f'{i:03}'; directory.mkdir(parents=True)
        body = directory/'response.body'; cap = min(RESPONSE_CAP,RAW_CAP-received)
        args = [str(CURL),'--disable','--silent','--show-error','--proto','=https','--http1.1','--retry','0',
            '--connect-timeout','10','--max-time','20','--max-redirs','0','--max-filesize',str(cap),
            '--user-agent','Mozilla/5.0','--header','Accept: text/html,application/pdf,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,*/*',
            '--output',str(body),'--write-out','%{json}',url]
        started = time.perf_counter(); row = {**item,'captured_at':datetime.now(timezone.utc).isoformat(),'request_performed':True}
        try:
            process = subprocess.run(args,capture_output=True,timeout=25)
            metrics = json.loads(process.stdout.decode('utf-8'))
            row.update(returncode=process.returncode,http_status=metrics.get('http_code'),content_type=metrics.get('content_type'),
                redirect_url=metrics.get('redirect_url'),normal_TLS_verification=True,redirects=metrics.get('num_redirects'),
                native_error=process.stderr.decode('utf-8',errors='replace')[:500])
            if body.exists():
                raw = body.read_bytes(); received += len(raw)
                row.update(file=body.relative_to(OUT).as_posix(),sha256=file_hash(body),bytes=len(raw))
            else: raw = b''
            assert process.returncode == 0 and row['redirects'] == 0 and len(raw)<=cap
            if row['http_status'] in [301,302,303,307,308] and allowed(row['redirect_url'] or ''):
                queue.append({'url':row['redirect_url'],'kind':'observed_redirect','parent':{'url':url,'sha256':row.get('sha256')}})
            assert 200 <= row['http_status'] < 300 and raw
            if raw.startswith(b'%PDF-'):
                assert b'%%EOF' in raw[-2048:]; row['format'] = 'pdf'
            elif raw.startswith(b'PK\x03\x04') and urlsplit(url).path.lower().endswith('.xlsx'):
                row['format'] = 'xlsx'
            else:
                assert b'<html' in raw[:4096].lower() or b'<!doctype html' in raw[:4096].lower()
                row['format'] = 'html'; links, selected = select_links(url,raw)
                write_json(directory/'links.json',{'links':links,'selected':selected})
                for link in selected:
                    queue.append({**link,'parent':{'url':url,'sha256':row['sha256']}})
            row['status'] = 'received'
        except Exception as exc: row.update(status='unavailable',error_type=type(exc).__name__)
        row['seconds'] = time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture.json',{'sources':rows,'calls':len(rows),'received_bytes':received,'queue':queue,'complete':not queue})
        print(json.dumps({k:row.get(k) for k in ['kind','status','http_status','bytes','format','error_type']}),flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    review = read_json(OUT/'review.json'); execution = read_json(OUT/'execution.json'); plan = read_json(OUT/'plan.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] == 'blocked_qualification' and not review['source_ready_for_development'] and not review['candidate_designed']
    for path in CODE: assert file_hash(path) == plan['source_contract']['code_refs'][path.name]['sha256']
    bundle = store.freeze_tree(OUT)
    seconds = (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    size = sum(p.stat().st_size for directory in [OUT,PREP] for p in directory.rglob('*') if p.is_file())
    calls = read_json(OUT/'capture.json')['calls']; assert seconds<=3600 and size<=CAP and calls<=MAX_CALLS
    usage = {'seconds':seconds,'storage_bytes':size,'data_calls':calls}
    ledger.finish(execution['token'],outcome={'finding':review,'evidence_refs':[bundle]},usage=usage,
        reflection={k:review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id':DIRECTION,'verdict':'inconclusive','reason':review['explanation'],
        'failure_boundary':review['failure_boundary'],'reopen_condition':review['reopen_condition'],'next_action':review['next_action']})
    report = {'result':review,'evidence_ref':bundle,'preparation_ref':ref(PREP/'artifact_bundle.json'),
        'history_ref':ref(HISTORY/'artifact_bundle.json'),'usage':usage,'handoff':ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-semiconductor-source.json'; write_json(path,report)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == report
    print(json.dumps({'evidence_ref':bundle,'usage':usage,'ledger_sha256':report['handoff']['ledger_sha256']},ensure_ascii=False),flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action',choices=['start','capture','finish'])
    {'start':start,'capture':capture,'finish':finish}[ap.parse_args().action]()
