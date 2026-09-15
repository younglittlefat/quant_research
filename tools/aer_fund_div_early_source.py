"""Bounded originalNov16announcement retrieval; no new economic definition."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, shutil, subprocess, sys, time
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_unit_source import ROOT, ref, git, PDF_PYTHON, PDFTOPPM

PREP = ROOT/'artifacts/aer-fund-div-early-preparation-v1'
OUT = ROOT/'artifacts/aer-fund-div-early-v1'
TRIAL = 'AER-FUND-DIV-EARLY-144'; DIRECTION = 'fund-dividend-original-announcement-share-basis'
BEFORE = '24d5a383b9ffe088071a3941a66ccb44b56fc0841a6338445a1c71d1c93b91f7'
PARENT = '8395b503c99985a79b4cb2c4862eaca2f548add2'
CAP = 96*1024**2; SECONDS = 1200
DOMAINS = ['jsfund.cn', 'szse.cn', 'cninfo.com.cn', 'cnstock.com']
QUERIES = ['关于嘉实中证500ETF实施基金份额拆分 收益分配 最小申购 赎回单位 2024年11月16日',
           '159922 2024-11-16 1.2920 2.5 公告']
CODE = [Path(__file__), ROOT/'docs/adaptive-etf-fund-div-early-source.md', ROOT/'tools/aer_fund_div_unit_source.py']


def prepare():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 211
    assert not PREP.exists() and not OUT.exists() and git('rev-parse', 'HEAD') == PARENT
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    for i, q in enumerate(['20241116', '2024-11-16']):
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', q, '--limit', '50']
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (PREP/f'history-{i}.json').write_bytes(p.stdout); (PREP/f'history-{i}-stderr.txt').write_bytes(p.stderr)
        write_json(PREP/f'history-{i}-process.json', {'command': cmd, 'returncode': p.returncode}); assert p.returncode == 0
        result = json.loads(p.stdout.decode('utf-8-sig')); assert result['continuous']['ledger_sha256'] == BEFORE
        print(json.dumps({'query': q, 'legacy_matches': len(result['legacy']['matches']), 'truncated': result['legacy']['results_truncated']}), flush=True)
    r = read_json(ROOT/'reports/aer-fund-div-unit-review.json'); source = r['source_ref']
    m = read_json(s.resolve(source['sha256']))['files']; s.resolve(r['review_ref']['sha256'])
    names = ['review.json', 'input-qualification.json', 'primary-visual-review.json',
        'active-share-unit-input-v2.parquet', 'share-unit-inventory.json',
        'inputs/source142/daily-schedule-input.parquet', 'inputs/source142/retained-schedules.json']
    write_json(PREP/'discovery.json', {'source143_ref': source, 'source143_review_ref': r['review_ref'],
        'selection': {name: m[name] for name in names}, 'queries': QUERIES, 'allowed_domains': DOMAINS,
        'previous_goal_turn': 'Progress:143verifiedprimaryfivepages andexactcash/shareunits,10earlyclockgaps;source/reflection/Git/postaccepted. EarlierNov16original is now an explicit bounded source target.'})
    assert l.status() == before


def start():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); state = before['state']; h = l.handoff(compact=True); old = deepcopy(l.mandate(state))
    assert before == read_json(PREP/'lane-before.json') and before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 143 and state['used']['attempts'] == old['budget']['attempts'] == 142
    assert old['plan_allocation'] == {'engineering': 123, 'research': 20} and h['budget_remaining']['data_calls'] == 1
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert not OUT.exists() and git('rev-parse', 'HEAD') == PARENT
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 5
    mandate['plan_allocation']['engineering'] += 1; mandate['requirements_ref'] = ref(CODE[1])
    write_json(PREP/'mandate.json', mandate)
    pf = {**read_json(PREP/'discovery.json'), 'code_refs': {p.name: ref(p) for p in CODE},
        'git_parent': PARENT, 'tracked_source_hashes': {n: file_hash(ROOT/n) for n in git('ls-files', 'src').splitlines()},
        'evaluator_ref': ref(ROOT/'tools/aer_development_evaluation.py'), 'pdf_python': PDF_PYTHON, 'pdftoppm': PDFTOPPM}
    write_json(PREP/'preflight.json', pf)
    for p in CODE: shutil.copyfile(p, PREP/p.name)
    prep = s.freeze_tree(PREP)
    memory = '143primaryreminder andissuerexplanation confirmNov16original andpostsplitcashunits,but10formationinputs remainunqualified; do notretrofilllateknownbasis. 142retainedschedule scope andhistory52/53mechanisms remain. Originalretrieval is source repair,notA211ornewsample.'
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': 6, 'storage_bytes': CAP},
        'expected': 'Retrieve originalNov16notice supporting simultaneoussplit andcashbasis earlyenough for10actualmissingformationinputs.',
        'falsifier': 'Originalnotfound, later/self-conflicting dates, wrongfund, missingratio/postsplitcashbasis, or incompleteactualinputreadback keepsderivedsourceunqualified.',
        'diagnostic_question': 'Can the exactearlieroriginal identifiedby143justify conditionalsharebasis atalltenformationcutoffs?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [pf['source143_ref'], pf['source143_review_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'queries': QUERIES, 'allowed_domains': DOMAINS, 'maximum_searches': 2, 'maximum_GETs': 4,
            'max_response_bytes': 8*1024**2, 'timeout_seconds': 30, 'automatic_retries': 0, 'automatic_redirects': False,
            'discovery': 'Only actualsearchresults orlinksseeninreadprimarydocuments; noURLguessing. Reuseknownoldreminder andexplanatoryoriginals.',
            'clock': 'Latestownpublication/signedday+1calendar day00:00Shanghai, plusawarefilemetadata iflater; neverusecitedearlierdate asownclock.',
            'required_values': {'code': '159922', 'ratio': '2.5', 'cash_per_10_post_split_shares': '1.2920'},
            'candidate_designed': False, 'new_accounts': 0, 'immutable_first_vintage_claim': False}}
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': '143identifies exactNov16original and10unitclockgaps. Add1engineeringplan/attempt and5requests forboundedprimaryretrieval; otherceilings,oldconsumption,failures,exposure andscientificrulesunchanged.'})
    changed = l.status()['state']
    for key in ['used', 'trials', 'directions', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    assert changed['versions'][:-1] == state['versions']
    l.direction({'direction_id': DIRECTION, 'mechanism': '早期原实施公告的现金份额基准与条件时钟补证',
        'difference': 'Exactearlyoriginal neededfor143derivedinput,not economicretuning.',
        'scope': {'assets': old['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'],
        'memory_query': '159922', 'memory_application': memory, 'history_refs': plan['data_refs'],
        'reopening': {'reason': memory, 'evidence_refs': [pf['source143_ref']]}})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Locateandreadactualearlyprimaryoriginal;allunits,clocksandactualinputchecks precedeanycandidate.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-fund-div-early', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    shutil.copytree(PREP, OUT/'provenance'); write_json(OUT/'network-calls.json', {'calls': []})
    for name, item in pf['selection'].items():
        p = OUT/'source143'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(s.resolve(item['sha256']).read_bytes()); assert file_hash(p) == item['sha256']
    print(json.dumps({'trial': TRIAL, 'maximum_network_calls': 6}), flush=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None


def capture():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    chosen = read_json(OUT/'capture-selection.json'); log = read_json(OUT/'network-calls.json')
    search_text = '\n'.join(p.read_text(encoding='utf-8') for p in OUT.glob('web-search-*.json'))
    for index, item in enumerate(chosen['urls']):
        url = item['url']; host = urlsplit(url).hostname
        assert any(host == d or host.endswith('.'+d) for d in DOMAINS) and urlsplit(url).scheme in ['http', 'https']
        assert url in search_text or url in item.get('observed_primary_link_evidence', '')
        assert sum(c['kind'] == 'GET' for c in log['calls']) < 4 and len(log['calls']) < 6
        assert not any(c.get('url') == url for c in log['calls'])
        dest = OUT/'raw'/f'{index:03}'; assert not dest.exists(); dest.mkdir(parents=True)
        row = {'kind': 'GET', 'url': url, 'started_at': datetime.now(timezone.utc).isoformat()}; log['calls'].append(row); write_json(OUT/'network-calls.json', log)
        try:
            response = build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)
        except HTTPError as exc: response = exc
        except (URLError, TimeoutError) as exc:
            row.update(status='transport_failed', error_type=type(exc).__name__, finished_at=datetime.now(timezone.utc).isoformat()); write_json(OUT/'network-calls.json', log); continue
        with response:
            body = response.read(8*1024**2+1); assert len(body) <= 8*1024**2
            (dest/'response.body').write_bytes(body); (dest/'headers.txt').write_text(str(response.headers), encoding='utf-8')
            row.update(status=response.code, final_url=response.url, byte_size=len(body), sha256=file_hash(dest/'response.body'),
                headers_sha256=file_hash(dest/'headers.txt'), finished_at=datetime.now(timezone.utc).isoformat(), file=str(dest/'response.body'))
        write_json(OUT/'network-calls.json', log); write_json(dest/'receipt.json', row)
        print(json.dumps(row), flush=True)


def finish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    r = read_json(OUT/'review.json'); e = read_json(OUT/'execution.json'); pf = read_json(PREP/'preflight.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed']
    for p in CODE: assert file_hash(p) == pf['code_refs'][p.name]['sha256']
    assert all(file_hash(ROOT/n) == sha for n, sha in pf['tracked_source_hashes'].items())
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == pf['evaluator_ref']['sha256']
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) <= 6 and all(c.get('finished_at') for c in calls)
    l.heartbeat(e['token'], lease_seconds=3600); bundle = s.freeze_tree(OUT)
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
        'data_calls': len(calls), 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'status': 'inconclusive', 'reason': r['explanation'],
        'failure_boundary': r['failure_boundary'], 'reopen_condition': r['reopen_condition'], 'next_action': r['next_action']})
    result = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'), 'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-fund-div-early.json'; write_json(p, result); obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == result
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': result['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['prepare', 'start', 'capture', 'finish'])
    {'prepare': prepare, 'start': start, 'capture': capture, 'finish': finish}[p.parse_args().action]()
