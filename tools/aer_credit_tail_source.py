"""Source150 bounded primary June2026 common-loan tail and actual-input check."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import argparse
import json
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-credit-tail-source-v1'
PREP = ROOT/'artifacts/aer-credit-tail-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v57'
TRIAL = 'AER-CREDIT-TAIL-SOURCE-150'
DIRECTION = 'pboc-june2026-common-loans-actual-input'
BEFORE = '9fad65c2d2447f2f54b1708264383ab5b0dee67bd12a36c61d9971e79fabd019'
PARENT = '6e2dc33c58986a5ced0d3d7cd8f419fd05f9b893'
SECONDS = 1200
CAP = 320*1024**2
QUERIES = ['2026年上半年金融统计数据报告', '2026年6月金融统计数据报告 住户贷款']
DOMAINS = ['pbc.gov.cn']
CODE = [Path(__file__), ROOT/'docs/adaptive-etf-credit-tail-source.md', ROOT/'tools/aer_credit_common_source.py',
    ROOT/'tools/aer_credit_composition_source.py', ROOT/'tools/aer_pmi_components_source.py']


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}
def now(): return datetime.now(timezone.utc).isoformat()


def start():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 213
    assert state['used']['trials'] == old['budget']['trials'] == 149 and state['used']['attempts'] == old['budget']['attempts'] == 148
    assert old['plan_allocation'] == {'engineering': 127, 'research': 22} and h['budget_remaining']['data_calls'] == 0
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes']+256*1024**2 >= CAP
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists() and read_json(HISTORY/'lane-before.json') == before
    history = ref(HISTORY/'artifact_bundle.json'); hm = read_json(s.resolve(history['sha256']))['files']
    app = read_json(s.resolve(hm['history-application.json']['sha256']))
    assert len(app['queries']) == 15 and not app['source_ready_for_new_design'] and not app['candidate_designed']
    inventory = read_json(s.resolve(hm['source-inventory/inventory.json']['sha256']))
    sources = {'48': app['source48_ref'], '49': app['old_A201_ref'], '148': app['market148_ref']}
    manifests = {k: read_json(s.resolve(r['sha256']))['files'] for k, r in sources.items()}
    market_selection = {n: r for n, r in manifests['148'].items() if n.startswith('inputs/market131/market127/')}
    assert len(market_selection) == 565 and len(manifests['48']) == 70
    market = read_json(s.resolve(manifests['148']['market-validation.json']['sha256']))
    assert market['source_preflight']['execution_inputs_ready'] and market['base_target_cells_equal'] == 53768
    assert all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    assert file_hash(CODE[2]) == manifests['48']['aer_credit_common_source.py']['sha256']
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['data_calls'] += 4; mandate['budget']['storage_bytes'] += 256*1024**2
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    write_json(PREP/'mandate.json', mandate)
    source_names = subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()
    pf = {'sources': sources, 'history_ref': history, 'inventory': inventory, 'source48_selection': manifests['48'],
        'market_selection': market_selection, 'market': market,
        'code_refs': {p.name: ref(p) for p in CODE}, 'tracked_source_hashes': {n: file_hash(ROOT/n) for n in source_names},
        'evaluator_ref': ref(ROOT/'tools/aer_development_evaluation.py'), 'git_parent': PARENT,
        'previous_goal_turn': app['previous_goal_turn']}
    write_json(PREP/'preflight.json', pf)
    for p in CODE: shutil.copyfile(p, PREP/p.name)
    prep = s.freeze_tree(PREP); memory = app['memory_application']+' '+' '.join(app['limits'])
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': 4, 'storage_bytes': CAP},
        'expected': 'Inspect actualJune2026PBOC financial-statistics original/clock; if admitted, extend sixcommon loan fields and verify original values plus actual1222day/full565market preparation before any A213formula.',
        'falsifier': 'Absent primary report, incompatible period/field or unbounded ownclock prevents declared new input admission; preserve old48scope and no stale carry completeness claim.',
        'diagnostic_question': 'Does the actual later release resolve the stored May2026 tail boundary, with unchanged oldcommon fields and actual full Base dependencies?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, *sources.values(), prep, mandate['requirements_ref']],
        'source_contract': {'queries': QUERIES, 'domains': DOMAINS, 'maximum_searches': 2, 'maximum_GETs': 2, 'maximum_total_requests': 4,
            'max_response_bytes': 8*1024**2, 'request_seconds': 30, 'automatic_retries': 0, 'automatic_redirects': False,
            'required_period': '2026-06', 'required_fields': ['household_total', 'corporate_total', 'corporate_short', 'corporate_long', 'corporate_bills', 'nonbank'],
            'units': 'CNY100million', 'old_printed_periods': 63, 'old_monthly_rows': 62, 'market_members': 565,
            'discovery': 'Only actually observed search links or links in captured primary originals; no guessed URLs, no repeat63old original URLs.',
            'clock': 'Preserve ownprecise timestamp with old>=20:00Shanghai bound; dateonly=>nextShanghai midnight. CurrentHTTP/versions separate. No backdating.',
            'validation': 'Only after newprimary field/clock admission: preserve allold sixfield monthly changes anddependencies; run actual44carrier/1222date Baseprepare withfull565copied members andexact targets/observed masks, then daily latestknown-report selection. Newrelease aftercutoff remains excluded.',
            'candidate_designed': False, 'new_accounts': 0, 'first_vintage_or_deployment_certified': False}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Freshhistory57 and actual source48inventory reveal storedMay2026tail versusJuly16Base. Addone bounded engineeringplan/attempt,4requests and256MiB for originalJune andfullactual dependency check; time and alloldcosts/results/exposure/confirmations/science unchanged.'})
    changed = l.status()['state']
    for k in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[k] == state[k]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '2026年6月共同信贷分项及真实Base尾部来源核验',
        'difference': 'Source-only extension after actualstoredMaytail boundary; no new economicformula or proxy-substitution claim.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': 'household_total', 'memory_application': memory, 'history_refs': [history, prep, sources['48']]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'],
        'next_action': 'Bounded primaryJune release and clock inspection; if admitted, originalfield andfullactualmarket/day input validation. No A213design.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-credit-tail', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()})
    shutil.copytree(PREP, OUT/'provenance/preparation'); write_json(OUT/'network-calls.json', {'calls': []})
    print(json.dumps({'trial': TRIAL, 'maximum_requests': 4, 'preparation_ref': prep}), flush=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None


def capture():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    selected = read_json(OUT/'capture-selection.json'); log = read_json(OUT/'network-calls.json')
    observed = '\n'.join(p.read_text(encoding='utf-8') for p in OUT.glob('web-search-*.json'))
    old_urls = {r['url'] for r in read_json(HISTORY/'source-inventory/48/source-proofs.json')}
    for row in selected['urls']:
        url = row['url']; host = urlsplit(url).hostname
        assert host and (host == 'pbc.gov.cn' or host.endswith('.pbc.gov.cn')) and urlsplit(url).scheme in ['https', 'http']
        assert not urlsplit(url).username and not urlsplit(url).password and url not in old_urls
        assert url in observed or url in row.get('observed_primary_link_evidence', '')
        assert len(log['calls']) < 4 and sum(c['kind'] == 'GET' for c in log['calls']) < 2 and not any(c.get('url') == url for c in log['calls'])
        d = OUT/'raw'/f"{sum(c['kind'] == 'GET' for c in log['calls']):03}"; assert not d.exists(); d.mkdir(parents=True)
        call = {'kind': 'GET', 'url': url, 'started_at': now()}; log['calls'].append(call); write_json(OUT/'network-calls.json', log)
        try:
            try: response = build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
            except HTTPError as exc: response = exc
            with response:
                raw = response.read(8*1024**2+1); (d/'response.body').write_bytes(raw)
                (d/'headers.txt').write_text(str(response.headers), encoding='utf-8')
                call.update(status=response.code, final_url=response.url, byte_size=len(raw), body_ref=ref(d/'response.body'), headers_ref=ref(d/'headers.txt'))
                assert len(raw) <= 8*1024**2
        except (URLError, TimeoutError) as exc: call.update(status='transport_failed', error_type=type(exc).__name__)
        call['finished_at'] = now(); write_json(d/'receipt.json', call); write_json(OUT/'network-calls.json', log)
        print(json.dumps(call), flush=True)


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed']
    for p in CODE: assert file_hash(p) == pf['code_refs'][p.name]['sha256']
    for n, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n) == sha
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) <= 4 and all(c.get('finished_at') for c in calls)
    l.heartbeat(e['token'], lease_seconds=1800); bundle = s.freeze_tree(OUT)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(), 'data_calls': len(calls),
        'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': r['explanation'], 'failure_boundary': r['failure_boundary'],
        'reopen_condition': r['reopen_condition'], 'next_action': r['next_action'], 'status': r['status']})
    report = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'), 'history_ref': ref(HISTORY/'artifact_bundle.json'),
        'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-credit-tail-source.json'; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start', 'capture', 'finish']); {'start': start, 'capture': capture, 'finish': finish}[p.parse_args().action]()
