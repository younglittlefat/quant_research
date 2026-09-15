"""Source81: inspect retained USDA crop reports before economic design."""
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import argparse
import json
import re
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import decode_html, ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-source-inspection-v1'
PREP = ROOT/'artifacts/aer-crop-source-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v31'
TRIAL = 'AER-CROP-SOURCE-INSPECTION-81'
DIRECTION = 'crop-progress-publication-source-inspection'
SEEDS = [
    ('survey_guide', 'https://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/Crop_Progress_and_Condition/'),
    ('catalog', 'https://esmis.nal.usda.gov/publication/crop-progress'),
    ('api_documentation', 'https://esmis.nal.usda.gov/api-documentation'),
    ('conditions_timetable', 'https://data.nass.usda.gov/Publications/National_Crop_Progress/Conditions_Timetable/index.php'),
    ('cancellations', 'https://data.nass.usda.gov/Newsroom/Notices/2025/11-19-2025.php'),
    ('release_page', 'https://esmis.nal.usda.gov/publication/crop-progress/2021-07-06'),
    ('release_page', 'https://esmis.nal.usda.gov/publication/crop-progress/2025-11-17'),
    ('release_page', 'https://esmis.nal.usda.gov/publication/crop-progress/2026-07-13')]
HOSTS = {'www.nass.usda.gov', 'data.nass.usda.gov', 'esmis.nal.usda.gov'}
BYTE_CAP = 2*1024*1024
TOTAL_CAP = 24*1024*1024


def allowed(url):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and parsed.hostname in HOSTS and parsed.username is None and parsed.password is None


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ['href', 'src'] and value:
                self.links.append(value)


def capture():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before == read_json(HISTORY/'lane-before.json')
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-reserve-review.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 80
    assert state['used']['attempts'] == old['budget']['attempts'] == 79
    assert old['plan_allocation'] == {'engineering': 64, 'research': 16}
    assert old['budget']['data_calls']-state['used']['data_calls'] >= 12
    assert not OUT.exists() and not PREP.exists()
    for i in range(22):
        result = read_json(HISTORY/f'{i:02}-search.json')['result']
        assert result['source'] == 'shared_mysql' and result['continuous']['ledger_sha256'] == before['sha256']
        scan = result['legacy']['external_scan']
        assert scan['searched_documents'] == 233 and scan['verified_objects'] == 209
        assert len(scan['skipped_documents']) == 10 and not result['legacy']['results_truncated']
    history = store.freeze_tree(HISTORY)
    contract = ref(ROOT/'docs/adaptive-etf-crop-source-inspection.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json', before)
    shutil.copyfile(__file__, PREP/Path(__file__).name)
    shutil.copyfile(contract['path'], PREP/'source-contract.md')
    write_json(PREP/'source-evidence.json', {'history_ref': history, 'seeds': SEEDS,
        'candidate_designed': False, 'existing_source_boundaries_preserved': ['I194-H11', 'I194-R15', 'A206']})
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 65, 'research': 16}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan and one attempt for observed NASS retained crop-report publication and cancellation routes. Use existing twelve requests; every other ceiling, previous failure and scientific rule is preserved.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'],
        'delta': {'trials': 1, 'attempts': 1, 'data_calls': 0},
        'prior_use_trials_exposures_confirmations_rounds_preserved': True,
        'other_ceilings_and_scientific_rules_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Twenty-two bounded history queries, fourteen exact legacy objects and three current NAS reports retain '
        'IPO/unlock/holder-trade/repurchase/earnings/ETF-flow failures. Thirteen original-file gaps and ten external-search gaps remain. '
        'Crop-condition source is not a repair of I194-H11 pre-report survey expectations or R15 processing profitability. '
        'No A207 economic design; no current chart, synthetic layer or QuickStats vintage substituted for an original report.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美国作物周报原值、发布时点与季节性缺失的来源核对',
        'difference': 'Inspect observed NASS/ESMIS report routes, soybean fields and cancellation evidence before defining any allocation.',
        'scope': {'assets': ['159985.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Any source/date/field ambiguity or incomplete full-Base history prevents economic-design readiness; a sample does not grant qualification.',
        'priority_reason': 'Official retained TXT releases and an explicit six-report cancellation notice provide testable source evidence beyond a nominal timetable.',
        'memory_query': 'crop', 'memory_application': application, 'history_refs': [history, prep],
        'reopening': {'reason': 'Source inspection only after actual new official publication routes; older soybean and supply-demand research stays unqualified or closed.', 'evidence_refs': [history, prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Bounded raw-source capture precedes any crop-condition economic definition.',
        'next_action': 'Inspect eight observed pages and at most four visible text/documentation links, then archive fields and timing limits.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Retained reports may support condition/progress inputs, but full coverage, actual timing and original-vintage status remain unproven.',
        'falsifier': 'Unavailable or ambiguous raw reports, fields or dates; no qualification from samples, nominal calendars or later revisions.',
        'resources': {'seconds': 2000., 'data_calls': 12, 'storage_bytes': 67108864},
        'diagnostic_question': 'Which original report fields, date boundaries, seasonal omissions and catalog routes are observable in these NASS sources?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, prep, contract, ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'seeds': SEEDS, 'max_requests': 12, 'per_request_byte_cap': BYTE_CAP, 'total_byte_cap': TOTAL_CAP,
            'timeout_seconds': 20, 'retries': 0, 'allowed_hosts': sorted(HOSTS),
            'follow_rule': 'One visibly linked TXT per selected release page plus at most one explicit OpenAPI/Swagger JSON/YAML/documentation script from the API page; no code execution or guessed file names.',
            'candidate_designed': False, 'full_history_qualification': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-crop-source', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for name in [Path(__file__).name, 'aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT/'tools'/name, OUT/name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect())
    queue = [{'kind': kind, 'url': url, 'parent': None} for kind, url in SEEDS]
    rows = []; seen = set(); received = 0
    while queue and len(rows) < 12 and received < TOTAL_CAP:
        item = queue.pop(0); url = item['url']; assert allowed(url)
        if url in seen: continue
        seen.add(url)
        row = {**item, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        started = time.perf_counter()
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,text/plain,application/json'})
            with opener.open(request, timeout=20) as response:
                raw = response.read(min(BYTE_CAP, TOTAL_CAP-received)+1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw)
            path = OUT/'raw'/f'{len(rows):03}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= BYTE_CAP and received <= TOTAL_CAP
            body, encoding = decode_html(raw, row['content_type']); row.update(status='received', encoding=encoding)
            parser = Links(); parser.feed(body); row['visible_resource_references'] = parser.links
            if item['kind'] in ['release_page', 'api_documentation']:
                children = []
                for href in parser.links:
                    child = urljoin(row['final_url'], href); parsed = urlsplit(child); lower = parsed.path.lower()
                    is_text = item['kind'] == 'release_page' and lower.endswith('.txt')
                    is_api = item['kind'] == 'api_documentation' and re.search(r'\.(?:json|ya?ml|js)$', lower) and any(v in lower for v in ['openapi', 'swagger'])
                    if allowed(child) and (is_text or is_api) and child not in seen and child not in children:
                        children.append(child)
                row['eligible_follow_references'] = children
                if children:
                    queue.append({'kind': 'report_text' if item['kind'] == 'release_page' else 'api_resource', 'url': children[0], 'parent': url})
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture-receipt.json', {'sources': rows, 'calls': len(rows), 'received_bytes': received,
            'queue': queue, 'complete': not queue})
        print(json.dumps({k: row.get(k) for k in ['kind', 'url', 'status', 'bytes', 'error_type']}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json'); receipt = read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(path.stat().st_size for path in OUT.rglob('*') if path.is_file())},
        reflection={key: review[key] for key in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    summary = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-crop-source-inspection.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj])
    assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
