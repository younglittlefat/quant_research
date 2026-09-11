"""Source82: follow observed crop-report month forms and retained TXT links."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, parse_qs, urlencode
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
from aer_crop_source_inspection import Links
from aer_treasury_calendar_source import decode_html, ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-history-source-v1'
PREP = ROOT/'artifacts/aer-crop-history-preparation-v1'
PRIOR = ROOT/'artifacts/aer-crop-source-inspection-v1'
TRIAL = 'AER-CROP-HISTORY-SOURCE-82'
DIRECTION = 'crop-progress-retained-history-source'
MAX_CALLS = 500
MAX_BYTES = 128*1024*1024
ONE_BYTES = 2*1024*1024
HOST = 'esmis.nal.usda.gov'


def allowed(url):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and parsed.hostname == HOST and parsed.username is None and parsed.password is None


def capture():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    prior_summary = read_json(ROOT/'reports/aer-crop-source-inspection.json')
    assert before['sha256'] == prior_summary['handoff']['ledger_sha256']
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 81
    assert state['used']['attempts'] == old['budget']['attempts'] == 80
    assert old['plan_allocation'] == {'engineering': 65, 'research': 16}
    assert old['budget']['data_calls']-state['used']['data_calls'] == 1
    assert not OUT.exists() and not PREP.exists()
    prior_manifest = read_json(store.resolve(prior_summary['evidence_ref']['sha256']))
    inspection_obj = prior_manifest['files']['inspection.json']
    inspection = read_json(store.resolve(inspection_obj['sha256']))
    assert inspection == read_json(PRIOR/'inspection.json')
    months = sorted(m for m in inspection['monthly_catalog_values'] if '2021-01' <= m <= '2026-07')
    assert len(months) == 43 and months[0] == '2021-04' and months[-1] == '2026-07'
    api = inspection['explicit_static_config_api_url']; assert allowed(api)
    seeds = [{'kind': 'api_schema', 'url': api, 'parent': 'https://esmis.nal.usda.gov/api-documentation'}]
    seeds += [{'kind': 'month_catalog', 'url': f'https://{HOST}/publication/crop-progress?'+urlencode({'date': month}),
        'parent': 'https://esmis.nal.usda.gov/publication/crop-progress', 'month': month} for month in months]
    PREP.mkdir(); write_json(PREP/'lane-before.json', before)
    shutil.copyfile(__file__, PREP/Path(__file__).name)
    contract = ref(ROOT/'docs/adaptive-etf-crop-history-source.md')
    shutil.copyfile(contract['path'], PREP/'source-contract.md')
    write_json(PREP/'observed-input.json', {'prior_source_ref': prior_summary['evidence_ref'],
        'inspection_ref': inspection_obj, 'months': months, 'seeds': seeds})
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 499
    mandate['plan_allocation'] = {'engineering': 66, 'research': 16}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'One engineering plan, one attempt and 499 added requests for 43 observed monthly catalog forms and their visible retained TXT reports. Preserve every prior failure/use and all other resource and scientific ceilings.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'],
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 499},
        'all_prior_use_trials_exposures_rounds_confirmations_preserved': True,
        'all_other_ceilings_and_scientific_rules_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Source81 and history v31 retain the exact IPO, unlock, holder-trade, repurchase, earnings, '
        'ETF-flow and USDA boundaries. The observed month form and static YAML URL are a concrete source reopening; '
        'no A207 definition, market-survey expectation, processing-profit claim or first-vintage certification.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '作物周报完整目录、原文版本与明确停刊的来源重建',
        'difference': 'Enumerate observed month forms and every visible dated report/TXT before any economic design.',
        'scope': {'assets': ['159985.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Incomplete month/report/attachment coverage, ambiguous versions or unknown dates prevent qualification; no inferred source availability.',
        'priority_reason': 'Actual source81 bytes expose 43 historical month options, retained TXT reports, six cancellations and next-week revision policy.',
        'memory_query': 'crop', 'memory_application': application, 'history_refs': [prior_summary['evidence_ref'], prep],
        'reopening': {'reason': 'Observed official month-form route, retained report links and explicit version limitations justify bounded complete capture only.',
            'evidence_refs': [prior_summary['evidence_ref'], prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Source82 captures complete observed catalog and report links before qualification or economic design.',
        'next_action': 'Fetch explicit YAML, 43 month forms and visible dated report/TXT references within the bounded queue.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The observed monthly catalog may enumerate all retained crop reports, while date, correction and daily-input eligibility still require validation.',
        'falsifier': 'Any unvisited queue, missing report/file, ambiguous dates or versions prevents complete historical-input qualification.',
        'resources': {'seconds': 6000., 'data_calls': MAX_CALLS, 'storage_bytes': 536870912},
        'diagnostic_question': 'Which complete observed dated reports, retained TXT versions, calendar gaps and source metadata exist for the full Base history?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [prior_summary['evidence_ref'], prep, contract, ref(ROOT/'tools/aer_crop_source_inspection.py'), ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'seeds': seeds, 'max_requests': MAX_CALLS, 'max_bytes': MAX_BYTES,
            'single_response_bytes': ONE_BYTES, 'timeout_seconds': 20, 'retries': 0,
            'follow_rule': 'Only observed same-month catalog pagination, dated crop-progress release pages through 2026-07-16, and every explicit release-files TXT link. No inferred file names or API execution.',
            'reuse': 'Three release pages and three TXT files from source81 after actual NAS-byte verification.',
            'candidate_designed': False, 'source_ready_for_development': False}}
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner='primary-agent-crop-history', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for name in [Path(__file__).name, 'aer_crop_source_inspection.py', 'aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT/'tools'/name, OUT/name)
    prior_receipt = read_json(store.resolve(prior_manifest['files']['capture-receipt.json']['sha256']))
    reused = {}
    for source in prior_receipt['sources']:
        if source['kind'] not in ['release_page', 'report_text']: continue
        obj = prior_manifest['files'][source['file']]; actual = store.resolve(obj['sha256'])
        assert file_hash(actual) == source['sha256'] and actual.stat().st_size == source['bytes']
        reused[source['url']] = (source, actual)
    assert len(reused) == 6
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect())
    queue = seeds.copy(); seen = set(); rows = []; references = []; calls = 0; received = 0
    while queue and calls < MAX_CALLS and received < MAX_BYTES:
        item = queue.pop(0); url = item['url']; assert allowed(url)
        if url in seen: continue
        seen.add(url)
        row = {**item, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': url not in reused}
        started = time.perf_counter()
        try:
            if url in reused:
                prior_source, actual = reused[url]; raw = actual.read_bytes()
                row.update({key: prior_source.get(key) for key in ['final_url', 'http_status', 'content_type', 'http_date', 'http_last_modified']})
                row.update(prior_source_ref=prior_summary['evidence_ref'], prior_capture_time=prior_source['captured_at'])
            else:
                calls += 1
                request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,text/plain,application/yaml'})
                with opener.open(request, timeout=20) as response:
                    raw = response.read(min(ONE_BYTES, MAX_BYTES-received)+1)
                    row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                        http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
                received += len(raw)
            path = OUT/'raw'/f'{len(rows):03}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= ONE_BYTES and received <= MAX_BYTES
            text, encoding = decode_html(raw, row['content_type']); row.update(status='received', encoding=encoding)
            if item['kind'] in ['month_catalog', 'release_page']:
                parser = Links(); parser.feed(text); row['visible_resource_references'] = parser.links
                children = []
                for href in parser.links:
                    child = urljoin(row['final_url'], href); parsed = urlsplit(child)
                    if not allowed(child): continue
                    match = re.fullmatch(r'/publication/crop-progress/(\d{4}-\d{2}-\d{2})', parsed.path)
                    candidate = None
                    if item['kind'] == 'month_catalog' and match and '2021-01-01' <= match[1] <= '2026-07-16':
                        candidate = {'kind': 'release_page', 'url': child, 'parent': url, 'declared_path_date': match[1]}
                    elif item['kind'] == 'month_catalog' and parsed.path == '/publication/crop-progress':
                        params = parse_qs(parsed.query)
                        if params.get('date') == [item['month']] and 'page' in params:
                            candidate = {'kind': 'month_catalog', 'url': child, 'parent': url, 'month': item['month']}
                    elif item['kind'] == 'release_page' and parsed.path.startswith('/sites/default/release-files/') and parsed.path.lower().endswith('.txt'):
                        candidate = {'kind': 'report_text', 'url': child, 'parent': url, 'declared_path_date': item['declared_path_date']}
                    if candidate and child not in [c['url'] for c in children]:
                        children.append(candidate); references.append(candidate)
                row['eligible_follow_references'] = children
                queued = {v['url'] for v in queue}
                queue += [c for c in children if c['url'] not in seen and c['url'] not in queued]
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture-receipt.json', {'sources': rows, 'references': references, 'calls': calls,
            'received_bytes': received, 'queue': queue, 'complete': not queue})
        print(json.dumps({'index': len(rows)-1, 'kind': item['kind'], 'url': url, 'status': row['status'],
            'new_calls': calls, 'queue': len(queue), 'error_type': row.get('error_type')}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json'); receipt = read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification']
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    summary = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-crop-history-source.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
