"""Source146: exact June2023 monthly power types; no economic design."""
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
from aer_energy_output_source import inspect

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT/'artifacts/aer-power-month-preparation-v1'
OUT = ROOT/'artifacts/aer-power-month-source-v1'
TRIAL = 'AER-POWER-MONTH-SOURCE-146'
DIRECTION = 'nbs-june2023-monthly-power-type-originals'
BEFORE = '798454cc097f252157bb16ae83b62289773bd8ec2f0971b0f11b36693312070e'
PARENT = '6d12e7654f95b51e5365047732f8df5a12b69e94'
SECONDS = 1800
CAP = 64*1024**2
DOMAINS = ['stats.gov.cn', 'cec.org.cn', 'nea.gov.cn']
QUERIES = ['2023年6月 火电 水电 核电 风电 太阳能 发电 同比',
           'Energy production June 2023 China thermal hydro nuclear wind solar monthly']
CODE = [Path(__file__), ROOT/'docs/adaptive-etf-power-month-source.md', ROOT/'tools/aer_energy_output_source.py']


def ref(p):
    return {'path': str(p), 'sha256': file_hash(p)}


def now():
    return datetime.now(timezone.utc).isoformat()


def start():
    s = CentralStore()
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True)
    old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 212
    assert state['used']['trials'] == old['budget']['trials'] == 145
    assert state['used']['attempts'] == old['budget']['attempts'] == 144
    assert old['plan_allocation'] == {'engineering': 124, 'research': 21}
    assert h['budget_remaining']['data_calls'] == 4 and h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not PREP.exists() and not OUT.exists() and DIRECTION not in state['directions']
    history = read_json(ROOT/'reports/aer-energy-history-review.json')['central_body']['history_ref']
    hm = read_json(s.resolve(history['sha256']))
    application = read_json(s.resolve(hm['files']['history-application.json']['sha256']))
    assert application['queries'] == 16 and not application['A212_selected']
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    selection = {}
    sources = {}
    for number in (130, 131):
        trial = next(t for k, t in state['trials'].items() if k.endswith('-'+str(number)))
        source = trial['outcome']['evidence_refs'][0]; sources[str(number)] = source
        m = read_json(s.resolve(source['sha256']))['files']
        for name, obj in m.items():
            if (number == 130 and (name in ['fields-v3.json', 'field-summary-v3.json'] or name.startswith('raw/2023-06/'))) or (number == 131 and name in ['clock-inventory.json', 'daily-input.json', 'market-validation.json', 'input-qualification.json']):
                target = PREP/f'source{number}'/name
                target.parent.mkdir(parents=True, exist_ok=True)
                raw = s.resolve(obj['sha256']).read_bytes(); assert len(raw) == obj['byte_size']
                target.write_bytes(raw); assert file_hash(target) == obj['sha256']
                selection[f'source{number}/'+name] = obj
    summary = read_json(PREP/'source130/field-summary-v3.json')
    assert summary['metrics']['current_power_growth_unique'] == 335
    market = read_json(PREP/'source131/market-validation.json')
    assert market['carriers'] == 44 and market['formation_dates'] == 1222
    assert market['source_preflight']['execution_inputs_ready'] and all(x['points'] <= 8000 for x in market['permission_receipts'])
    assert read_json(PREP/'source131/input-qualification.json')['source_ready_for_development']
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(CODE[1])
    write_json(PREP/'mandate.json', mandate)
    pf = {'sources': sources, 'selection': selection, 'history_ref': history, 'git_parent': PARENT,
          'code_refs': {p.name: ref(p) for p in CODE}, 'evaluator_ref': ref(ROOT/'tools/aer_development_evaluation.py'),
          'previous_goal_turn': 'Progress: history55 exact definitions, PMI status reconciliation and five June2023 monthly gaps archived, center/Git/post verified; no new economic formula.'}
    write_json(PREP/'preflight.json', pf)
    for p in CODE: shutil.copyfile(p, PREP/p.name)
    prep = s.freeze_tree(PREP)
    memory = ('history55 reopens I167 zero-intervention, I158 operating-leverage closure, I194 headline PMI and H02 later source42/45 plus A200 target stop. No proxy substitution or adjacent retuning. Source130 June2023 power prose is half-year; source131 core readiness does not admit subtypes.')
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': 4, 'storage_bytes': CAP},
        'expected': 'Obtain primary June2023 monthly power-type observations with actual own-publication clocks, or preserve a precise source gap.',
        'falsifier': 'No monthly figures, incompatible scope, incomplete primary body or later/ambiguous clock prevents the claimed admission.',
        'diagnostic_question': 'Can five June2023 monthly power-type growth fields be supported by primary published content?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [prep, history, *sources.values(), mandate['requirements_ref']],
        'source_contract': {'queries': QUERIES, 'domains': DOMAINS, 'maximum_searches': 2, 'maximum_GETs': 2,
            'maximum_total_requests': 4, 'max_response_bytes': 8*1024**2, 'request_seconds': 30,
            'automatic_retries': 0, 'automatic_redirects': False,
            'required_period': '2023-06', 'required_types': ['火电', '水电', '核电', '风电', '太阳能发电'],
            'required_measure': 'official comparable monthly YoY percent, NBS above-designated-size industry scope',
            'discovery': 'Only actual search results or links in read allowed primary documents. Do not guess URLs or recapture already verified130/131 originals.',
            'clock': 'Keep own publication time; day-only publication available next midnight Shanghai. Do not backdate later primary content; current file/HTTP metadata separate.',
            'source_ready_for_development': False, 'candidate_designed': False, 'new_accounts': 0}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
              'reason': 'Five exact monthly-scope gaps after history55 justify one engineering plan/attempt. Use existing four requests; retain all other ceilings, failures and scientific rules.'})
    changed = l.status()['state']
    for key in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']:
        assert changed[key] == state[key]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '2023年6月发电分项原始月度口径与刊载时钟补证',
        'difference': 'Exact missing source fields only; no economic hypothesis or candidate.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': '水电', 'memory_application': memory, 'history_refs': [history, prep]})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'],
              'next_action': 'Bounded primary monthly source retrieval and exact clock/value inspection before any A212 design.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-power-month', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()})
    shutil.copytree(PREP, OUT/'provenance'); write_json(OUT/'network-calls.json', {'calls': []})
    print(json.dumps({'trial': TRIAL, 'maximum_requests': 4, 'preparation_ref': prep}), flush=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def capture():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    selection = read_json(OUT/'capture-selection.json')
    log = read_json(OUT/'network-calls.json')
    observed = '\n'.join(p.read_text(encoding='utf-8') for p in OUT.glob('web-search-*.json'))
    for item in selection['urls']:
        url = item['url']; host = urlsplit(url).hostname
        assert host and any(host == d or host.endswith('.'+d) for d in DOMAINS)
        assert urlsplit(url).scheme in ['https', 'http'] and not urlsplit(url).username and not urlsplit(url).password
        assert url in observed or url in item.get('observed_primary_link_evidence', '')
        assert url != 'https://www.stats.gov.cn/sj/zxfb/202307/t20230715_1941272.html'
        assert len(log['calls']) < 4 and sum(x['kind'] == 'GET' for x in log['calls']) < 2
        assert not any(x.get('url') == url for x in log['calls'])
        index = sum(x['kind'] == 'GET' for x in log['calls'])
        d = OUT/'raw'/f'{index:03}'; assert not d.exists(); d.mkdir(parents=True)
        row = {'kind': 'GET', 'url': url, 'started_at': now()}
        log['calls'].append(row); write_json(OUT/'network-calls.json', log)
        try:
            try:
                response = build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
            except HTTPError as exc: response = exc
            with response:
                raw = response.read(8*1024**2+1)
                (d/'response.body').write_bytes(raw)
                (d/'headers.txt').write_text(str(response.headers), encoding='utf-8')
                row.update(status=response.code, final_url=response.url, byte_size=len(raw),
                           body_ref=ref(d/'response.body'), headers_ref=ref(d/'headers.txt'))
                assert len(raw) <= 8*1024**2
        except (URLError, TimeoutError) as exc:
            row.update(status='transport_failed', error_type=type(exc).__name__)
        row['finished_at'] = now(); write_json(d/'receipt.json', row); write_json(OUT/'network-calls.json', log)
        print(json.dumps(row), flush=True)


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed']
    for p in CODE: assert file_hash(p) == pf['code_refs'][p.name]['sha256']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    calls = read_json(OUT/'network-calls.json')['calls']
    assert len(calls) <= 4 and all(c.get('finished_at') for c in calls)
    l.heartbeat(e['token'], lease_seconds=3600)
    bundle = s.freeze_tree(OUT)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
             'data_calls': len(calls), 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
             reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': r['explanation'],
                'failure_boundary': r['failure_boundary'], 'reopen_condition': r['reopen_condition'], 'next_action': r['next_action']})
    report = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'),
              'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-power-month-source.json'; write_json(p, report)
    obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start', 'capture', 'finish'])
    {'start': start, 'capture': capture, 'finish': finish}[p.parse_args().action]()
