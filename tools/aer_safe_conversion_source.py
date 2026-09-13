"""Bounded source152 inventory of actual SAFE conversion/cross-border tables."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import argparse
import json
import re
import shutil
import subprocess

from aer_external_balance_history import ROOT, OUT as HISTORY, BEFORE, PARENT, ref
from aer_treasury_calendar_source import Links, decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT = ROOT/'artifacts/aer-safe-conversion-source-v1'
PREP = ROOT/'artifacts/aer-safe-conversion-preparation-v1'
TRIAL = 'AER-SAFE-CONVERSION-SOURCE-152'
DIRECTION = 'safe-bank-conversion-cross-border-actual-source'
CAP = 96*1024**2
SECONDS = 1200
MAX_CALLS = 8
SEEDS = ['https://www.safe.gov.cn/safe/yhjsh/index.html', 'https://www.safe.gov.cn/safe/yhdkswsfk/index.html']
CODE = ['tools/aer_safe_conversion_source.py', 'docs/adaptive-etf-safe-conversion-source.md', 'tools/aer_treasury_calendar_source.py']


def now(): return datetime.now(timezone.utc).isoformat()


def start():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and before == read_json(HISTORY/'lane-before.json')
    assert subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert state['used']['trials'] == old['budget']['trials'] == 151
    assert state['used']['attempts'] == old['budget']['attempts'] == 150 and h['budget_remaining']['data_calls'] == 0
    assert old['plan_allocation'] == {'engineering': 128, 'research': 23}
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert not OUT.exists() and not PREP.exists()
    searches = read_json(HISTORY/'search-summary.json')['queries']; exact = read_json(HISTORY/'exact-review.json')
    inventory = read_json(HISTORY/'source-inventory/inventory.json')
    assert len(searches) == 11 and not any(r['truncated'] for r in searches)
    assert exact['exact_documents'] == 0 and len(exact['continuous']) == 21
    assert set(SEEDS) <= set(inventory['unique_routes'])
    application = {'queries': [{k:r[k] for k in ['query','legacy_matches','continuous_matches','truncated']} for r in searches],
        'continuous_trial_hits': 21, 'exact_legacy_documents': 0, 'source_inventory': inventory,
        'memory_application': 'Eleven fresh central searches have no legacy lexical hits, but not global novelty. Exact A203 original6account result retains four power failures and forbids sign/window/geography retuning. FX bank loan/deposit quantities are not actual currency conversions or cross-border receipts. Old SAFE annual attachment update/time conflicts prevent assigning catalog dates to every historical row.',
        'limits': ['Ten external legacy documents remain missing.', '21 continuous hits include provenance/context, not21 international-balance strategies.',
                   'Observed catalog links do not certify data, clocks, permissions or a new strategy. No A214 designed.'],
        'previous_goal_turn': read_json(HISTORY.parent/'aer-history-v61-preparation/plan.json')['previous_goal_turn'],
        'candidate_designed': False, 'source_ready_for_new_design': False,
        'next_action': 'Bounded source-only capture of two actually observed official catalogs and up to six linked relevant wrappers/tables; inspect coverage, scope, units and vintage evidence before any design.'}
    write_json(HISTORY/'history-application.json', application); history = s.freeze_tree(HISTORY)
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['data_calls'] += MAX_CALLS; mandate['plan_allocation']['engineering'] += 1
    mandate['requirements_ref'] = ref(ROOT/CODE[1])
    write_json(PREP/'mandate.json', mandate)
    pf = {'history_ref': history, 'inventory': inventory, 'git_parent': PARENT,
          'code_refs': {n: ref(ROOT/n) for n in CODE}, 'before_sha256': BEFORE}
    write_json(PREP/'preflight.json', pf)
    for name in CODE:
        target = PREP/'code'/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, target)
    prep = s.freeze_tree(PREP); memory = application['memory_application']+' '+' '.join(application['limits'])
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': SECONDS, 'data_calls': MAX_CALLS, 'storage_bytes': CAP},
        'expected': 'Actual SAFE bank conversion and client cross-border tables may supply long histories, but units, scope and monthly publication/vintage completeness require inspection. No economic design or return claim.',
        'falsifier': 'Missing original table, differing balance/payment/conversion identities, insufficient dates, ambiguous units or unproven historical availability prevent full input qualification.',
        'diagnostic_question': 'What actual fields, period coverage and publication facts do the observed official bank conversion and cross-border table routes provide?',
        'diagnostic_code_ref': ref(__file__), 'memory_application': memory, 'data_refs': [history, prep, mandate['requirements_ref']],
        'source_contract': {'seeds': SEEDS, 'maximum_GETs': MAX_CALLS, 'maximum_searches': 0, 'max_response_bytes': 8*1024**2,
            'timeout_seconds': 30, 'automatic_retries': 0, 'automatic_redirects': False,
            'allowed_host': 'www.safe.gov.cn', 'follow': 'Only actual relevant bank conversion/cross-border catalog links, wrappers, downloadable tables or their schema/publication notes; at most six after the two seeds. No guessed URLs or silent same-URL retry.',
            'required_inventory': ['original bytes and HTTP metadata', 'bank own/client scope', 'conversion versus cross-border receipts/payments', 'currency and units', 'monthly versus accumulated amounts', 'actual coverage including2021-2026', 'wrapper/attachment/report/first-visible clocks and revision gaps'],
            'data_ready_for_design_requires': 'All intended historical dates/fields, original versions and known clocks plus full44carrier actual Base preparation; this bounded inventory alone cannot imply those conditions.',
            'candidate_designed': False, 'new_accounts': 0}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'H61 actual archived catalog routes provide a bounded new source investigation distinct from oldFX quantities. Addone engineeringplan/attempt and8GET calls; no time/storage increase or old budget/science reset.'})
    revised = l.status()['state']
    for k in ['used','trials','directions','exposures','rounds','confirmations']: assert revised[k] == state[k]
    assert revised['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '外汇局银行结售汇与代客涉外收付款实际来源盘点',
        'difference': 'Read actual reported conversion/payment tables, not FX loan/deposit proxies, reserve stock changes or a new candidate formula.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': '结售汇', 'memory_application': memory, 'history_refs': [history, prep]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': application['next_action']})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-safe-conversion', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()})
    shutil.copytree(PREP, OUT/'provenance/preparation'); write_json(OUT/'network-calls.json', {'calls': []})
    print(json.dumps({'trial': TRIAL, 'max_GETs': MAX_CALLS, 'history_ref': history, 'preparation_ref': prep}))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None


def capture(url, parent):
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); state = l.status()['state']
    assert state['trials'][TRIAL]['status'] == 'running'
    log = read_json(OUT/'network-calls.json'); parts = urlsplit(url)
    assert parts.scheme == 'https' and parts.hostname == 'www.safe.gov.cn' and not parts.username and not parts.password
    assert len(log['calls']) < MAX_CALLS and url not in {r['url'] for r in log['calls']}
    if url not in SEEDS:
        parents = [r for r in log['calls'] if r['url'] == parent and r.get('status') == 200]
        assert len(parents) == 1
        choices = read_json(OUT/parents[0]['html_projection'])['links']; assert url in {r['url'] for r in choices}
    d = OUT/'raw'/f"{len(log['calls']):03}"; d.mkdir(parents=True)
    call = {'kind': 'GET', 'url': url, 'parent': parent, 'started_at': now()}
    log['calls'].append(call); write_json(OUT/'network-calls.json', log)
    try:
        try: response = build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
        except HTTPError as exc: response = exc
        with response:
            raw = response.read(8*1024**2+1); (d/'response.body').write_bytes(raw)
            (d/'headers.txt').write_text(str(response.headers), encoding='utf-8')
            call.update(status=response.code, final_url=response.url, byte_size=len(raw), body_ref=ref(d/'response.body'),
                headers_ref=ref(d/'headers.txt'), content_type=response.headers.get('Content-Type'),
                http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            assert len(raw) <= 8*1024**2
            if response.code == 200 and ('html' in (call['content_type'] or '').lower() or raw.lstrip().lower().startswith((b'<!doctype', b'<html'))):
                text, encoding = decode_html(raw, call['content_type']); p = Links(); p.feed(text)
                (d/'decoded.html').write_text(text, encoding='utf-8')
                links = [{'url': urljoin(url, r['href']), 'href': r['href'], 'text': ' '.join(r['text'].split())} for r in p.links]
                projection = {'encoding': encoding, 'text': '\n'.join(p.text), 'links': links}
                write_json(d/'html.json', projection); call['html_projection'] = (d/'html.json').relative_to(OUT).as_posix()
    except (URLError, TimeoutError) as exc:
        call.update(status='transport_failed', error_type=type(exc).__name__)
    call['finished_at'] = now(); write_json(d/'receipt.json', call); write_json(OUT/'network-calls.json', log)
    l.heartbeat(read_json(OUT/'execution.json')['token'], lease_seconds=1800)
    print(json.dumps(call, ensure_ascii=False))
    if 'html_projection' in call:
        links = read_json(OUT/call['html_projection'])['links']
        print(json.dumps({'relevant_observed_links': [r for r in links if re.search('结售汇|涉外收付|时间序列|统计表|\\.xlsx?$|\\.pdf$', r['text']+' '+r['url'], re.I)]}, ensure_ascii=False))


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    result = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not result['candidate_designed'] and not result['source_ready_for_new_design']
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) <= MAX_CALLS and all(r.get('finished_at') for r in calls)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
             'data_calls': len(calls), 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.heartbeat(e['token'], lease_seconds=1800); bundle = s.freeze_tree(OUT)
    l.finish(e['token'], outcome={'finding': result, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: result[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': result['explanation'],
        'failure_boundary': result['failure_boundary'], 'reopen_condition': result['reopen_condition'], 'next_action': result['next_action']})
    report = {'result': result, 'evidence_ref': bundle, 'history_ref': pf['history_ref'], 'preparation_ref': ref(PREP/'artifact_bundle.json'),
              'usage': usage, 'handoff': l.handoff(compact=True)}
    path = ROOT/'reports/aer-safe-conversion-source.json'; write_json(path, report); obj = s.stage_object(path); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start','capture','finish']); p.add_argument('--url'); p.add_argument('--parent')
    args = p.parse_args()
    if args.action == 'capture': capture(args.url, args.parent)
    else: {'start': start, 'finish': finish}[args.action]()
