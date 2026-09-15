"""Source156 bounded official external-income/position field and vintage inventory."""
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

from aer_external_income_history import ROOT, OUT as HISTORY, BEFORE, PARENT, ref
from aer_safe_conversion_source import NoRedirect
from aer_treasury_calendar_source import Links, decode_html
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

OUT = ROOT/'artifacts/aer-external-income-source-v1'
PREP = ROOT/'artifacts/aer-external-income-preparation-v1'
TRIAL = 'AER-EXTERNAL-INCOME-SOURCE-156'
DIRECTION = 'safe-investment-income-external-position-source'
SECONDS = 720
CAP = 80*1024**2
MAX_CALLS = 13
SEEDS = ['https://www.safe.gov.cn/safe/zggjszphb/index.html', 'https://www.safe.gov.cn/safe/zggjtztcb/index.html']
CODE = ['tools/aer_external_income_source.py', 'docs/adaptive-etf-external-income-source.md',
        'tools/aer_treasury_calendar_source.py', 'tools/aer_safe_conversion_source.py']


def now(): return datetime.now(timezone.utc).isoformat()
def ledger(): return MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)


def start():
    s = CentralStore(); l = ledger(); before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and before == read_json(HISTORY/'lane-before.json')
    assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert state['used']['trials'] == old['budget']['trials'] == 155 and state['used']['attempts'] == old['budget']['attempts'] == 154
    assert old['plan_allocation'] == {'engineering': 132, 'research': 23} and h['budget_remaining']['data_calls'] == MAX_CALLS
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not OUT.exists() and not PREP.exists()
    app = read_json(HISTORY/'history-application.json'); history = ref(HISTORY/'artifact_bundle.json')
    assert app['candidate_designed'] is False and set(SEEDS) <= set(app['source_routes'])
    assert read_json(s.resolve(history['sha256']))['files']['history-application.json']['sha256'] == file_hash(HISTORY/'history-application.json')
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(ROOT/CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h); write_json(PREP/'mandate.json', mandate)
    write_json(PREP/'decoder-runtime-probe.json', {'stage': 'Before source claim, read-only dependency checks',
        'repository_python': 'D:/git/quant-research/.venv/Scripts/python.exe', 'repository_openpyxl_probe': 'ModuleNotFoundError: No module named openpyxl',
        'bundled_python': 'C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe',
        'bundled_python_version': '3.12.14', 'bundled_openpyxl_version': '3.1.5',
        'decision': 'Use existing bundled read-only workbook runtime and NAS-verified xlrd wheel if workbooks are acquired; no shared environment installation or source request.'})
    pf = {'history_ref': history, 'source_routes': app['source_routes'], 'route_proofs': app['route_proofs'],
        'previous_successful_SAFE_urls': app['previous_successful_SAFE_urls'],
        'memory_application': app['memory_application'], 'git_parent': PARENT, 'before_sha256': BEFORE,
        'code_refs': {n: ref(ROOT/n) for n in CODE},
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()}}
    write_json(PREP/'preflight.json', pf)
    for name in CODE:
        dest = PREP/'code'/name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, dest)
    prep = s.freeze_tree(PREP)
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'H63 exact income/position recall and observed H61 official routes support a bounded source inventory. Add one engineering plan/attempt only; consume existing13request/720second/80MiB reserve, preserve all old budget charges and science.'})
    revised = l.status()['state']
    for key in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert revised[key] == state[key]
    assert revised['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '外汇局国际收支投资收入与国际投资头寸的分项及版本来源核验',
        'difference': 'Actual external investment-income flows and asset/liability positions, distinct from own/client bank FX conversion or an economic strategy. No economic formula.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Missing component, incompatible stock/flow/units/signs or unproven historical versions prevent input qualification.',
        'priority_reason': 'Inspect exact primary components and vintage feasibility before selecting an independent mechanism.',
        'memory_query': '投资收益', 'memory_application': app['memory_application'], 'history_refs': [history, prep]})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'}, 'resources': {'seconds': SECONDS, 'data_calls': MAX_CALLS, 'storage_bytes': CAP},
        'expected': 'Actual official BOP/IIP catalogs may expose long component tables and their publication/revision facts; admission remains unproven.',
        'falsifier': 'Absent actual fields, signs/units/period errors or historical clock/version gaps prevent complete declared input use.',
        'diagnostic_question': 'What investment-income and external-asset/liability components and vintage evidence actually exist behind the observed official routes?',
        'diagnostic_code_ref': ref(__file__), 'memory_application': app['memory_application'], 'data_refs': [history, prep],
        'source_contract': {'seeds': SEEDS, 'max_GETs': MAX_CALLS, 'max_searches': 0, 'max_response_bytes': 8*1024**2,
            'max_received_raw_bytes': 32*1024**2, 'timeout_seconds': 30, 'automatic_retries': 0, 'automatic_redirects': False,
            'allowed_host': 'www.safe.gov.cn', 'selection': 'Freeze each batch of observed parent-linked URLs before GET; relevant catalogs, wrappers, tables and original methods/version notes only.',
            'candidate_designed': False, 'new_accounts': 0, 'full_Base_prepare_required_before_design': True}}
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Capture observed BOP/IIP routes and inspect actual components, dates, units and version feasibility.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-external-income', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': now()}); write_json(OUT/'plan.json', plan)
    write_json(OUT/'network-calls.json', {'calls': []}); shutil.copytree(PREP, OUT/'provenance/preparation'); write_json(OUT/'preparation-ref.json', prep)
    print(json.dumps({'trial': TRIAL, 'history_ref': history, 'preparation_ref': prep, 'max_GETs': MAX_CALLS}), flush=True)


def parent_proof(url, parent):
    calls = read_json(OUT/'network-calls.json')['calls']
    if url in SEEDS:
        proof = next(p for p in read_json(PREP/'preflight.json')['route_proofs'] if p['url'] == url and p['parent'] == parent)
        obj = proof['parent_ref']; path = CentralStore().resolve(obj['sha256']); raw = path.read_text(encoding='utf-8')
        parser = Links(); parser.feed(raw); assert url in {urljoin(parent, r['href']) for r in parser.links}
        return obj
    rows = [c for c in calls if c['url'] == parent and c.get('status') == 200 and c.get('html_projection')]
    assert len(rows) == 1; path = OUT/rows[0]['html_projection']; assert url in {r['url'] for r in read_json(path)['links']}
    return ref(path)


def capture(selection_path):
    s = CentralStore(); l = ledger(); selected = read_json(selection_path)
    assert selected['trial_id'] == TRIAL and selected['requests'] and all(r.get('reason') for r in selected['requests'])
    log = read_json(OUT/'network-calls.json'); assert len(log['calls'])+len(selected['requests']) <= MAX_CALLS
    for row in selected['requests']:
        assert row['url'] not in {c['url'] for c in log['calls']}
        assert row['url'] not in read_json(PREP/'preflight.json')['previous_successful_SAFE_urls']
        parent_proof(row['url'], row['parent'])
    obj = s.stage_object(selection_path); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == selected
    for row in selected['requests']:
        assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
        log = read_json(OUT/'network-calls.json'); assert len(log['calls']) < MAX_CALLS and sum(c.get('byte_size', 0) for c in log['calls']) <= 24*1024**2
        url = row['url']; parts = urlsplit(url)
        assert parts.scheme == 'https' and parts.hostname == 'www.safe.gov.cn' and not parts.username and not parts.password
        assert url not in {c['url'] for c in log['calls']}
        parent = parent_proof(url, row['parent']); folder = OUT/'raw'/f"{len(log['calls']):03}"; folder.mkdir(parents=True)
        c = {'kind': 'GET', **row, 'parent_ref': parent, 'selection_ref': obj, 'started_at': now()}; log['calls'].append(c); write_json(OUT/'network-calls.json', log)
        try:
            try: response = build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
            except HTTPError as exc: response = exc
            with response:
                raw = response.read(8*1024**2+1); (folder/'response.body').write_bytes(raw); (folder/'headers.txt').write_text(str(response.headers), encoding='utf-8')
                c.update(status=response.code, final_url=response.url, byte_size=len(raw), body_ref=ref(folder/'response.body'), headers_ref=ref(folder/'headers.txt'),
                    content_type=response.headers.get('Content-Type'), http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
                assert len(raw) <= 8*1024**2
                if response.code == 200 and 'html' in (c['content_type'] or '').lower():
                    decoded, encoding = decode_html(raw, c['content_type']); parser = Links(); parser.feed(decoded); (folder/'decoded.html').write_text(decoded, encoding='utf-8')
                    write_json(folder/'html.json', {'encoding': encoding, 'text': '\n'.join(parser.text),
                        'links': [{'url': urljoin(url, r['href']), 'href': r['href'], 'text': ' '.join(r['text'].split())} for r in parser.links]})
                    c['html_projection'] = (folder/'html.json').relative_to(OUT).as_posix()
        except (URLError, TimeoutError) as exc: c.update(status='transport_failed', error_type=type(exc).__name__)
        c['finished_at'] = now(); write_json(folder/'receipt.json', c); write_json(OUT/'network-calls.json', log)
        l.heartbeat(read_json(OUT/'execution.json')['token'], lease_seconds=1800)
        print(json.dumps({k: c.get(k) for k in ['url', 'status', 'byte_size']}, ensure_ascii=False), flush=True)


def finish():
    s = CentralStore(); l = ledger(); r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed'] and not r['source_ready_for_new_design']
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) <= MAX_CALLS and all(c.get('finished_at') for c in calls)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
        'data_calls': len(calls), 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.heartbeat(e['token'], lease_seconds=1800); bundle = s.freeze_tree(OUT)
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.decide({'mode': 'waiting_data', 'reason': r['explanation'], 'next_action': r['next_action'], 'resume_condition': r['reopen_condition'], 'evidence_refs': [bundle]})
    report = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'),
        'history_ref': pf['history_ref'], 'usage': usage, 'handoff': l.handoff(compact=True)}
    path = ROOT/'reports/aer-external-income-source.json'; write_json(path, report); obj = s.stage_object(path); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start', 'capture', 'finish']); p.add_argument('--selection')
    a = p.parse_args(); {'start': start, 'capture': lambda: capture(Path(a.selection)), 'finish': finish}[a.action]()
