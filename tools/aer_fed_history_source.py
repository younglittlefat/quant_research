"""Source76: exact catalog and bounded complete retained H.4.1 releases."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import re
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_fed_balance_source import allowed

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'artifacts/aer-fed-balance-source-v1'
OUT = ROOT / 'artifacts/aer-fed-history-source-v1'
PREP = ROOT / 'artifacts/aer-fed-history-preparation-v1'
TRIAL = 'AER-FED-HISTORY-SOURCE-76'
DIRECTION = 'fed-balance-retained-history-source'
CATALOG = 'https://www.federalreserve.gov/releases/h41/releaseDates.json'
START = '20210101'; END = '20260716'
BYTE_CAP = 2 * 1024 * 1024; TOTAL_CAP = 256 * 1024 * 1024; MAX_CALLS = 300


def capture():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT / 'reports/aer-fed-balance-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 75 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == 75 and old['budget']['attempts'] == 74
    assert old['plan_allocation'] == {'engineering': 60, 'research': 15}
    assert old['budget']['data_calls'] - state['used']['data_calls'] == 4
    original = ref(OLD / 'artifact_bundle.json'); history = ref(ROOT / 'artifacts/aer-history-v29/artifact_bundle.json')
    for obj in [original, history]: store.resolve(obj['sha256'])
    inspection = read_json(OLD / 'inspection.json'); assert inspection['catalog']['resolved_url'] == CATALOG
    catalog_source = store.resolve(inspection['catalog']['source_sha256']).read_text(encoding='utf-8')
    assert '$.getJSON("releaseDates.json"' in catalog_source
    assert '/releases/h41/' in catalog_source and 'yearValue' in catalog_source
    contract = ref(ROOT / 'docs/adaptive-etf-fed-history-source.md')
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    shutil.copytree(ROOT / 'artifacts/aer-fed-history-preflight-v1', PREP / 'preflight-failure')
    shutil.copyfile(__file__, PREP / Path(__file__).name); shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['data_calls'] += 296; mandate['plan_allocation'] = {'engineering': 61, 'research': 15}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one source engineering plan, one attempt and296requests to follow observed releaseDates.json and complete retained H.4.1 history; four existing unused requests remain. No other ceilings or scientific requirements change.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions'] and len(after['state']['versions']) == len(state['versions']) + 1
    write_json(PREP / 'preservation.json', {'revision_sha256': revision['sha256'],
        'delta': {'trials': 1, 'attempts': 1, 'data_calls': 296}, 'all_prior_use_trials_exposure_confirmations_rounds_preserved': True,
        'all_other_ceilings_and_scientific_rules_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Follow the exact inline JSON reference observed in source75 and retain its extraction failures, '
        'actual delay notices and late-capture vintage limits. Sixteen bounded searches and I10/I27 exact reading '
        'do not prove global novelty; no new economic formula or repeated A205 research.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美联储逐期保留原表覆盖及版本来源检查',
        'difference': 'Use the newly observed exact catalog and all listed report dates over a fixed window, with verified source75 byte reuse.',
        'scope': {'assets': ['513100.SH', '513500.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Unparseable catalog, missing required release, conflicting date or field, or unresolved public-time qualification.',
        'priority_reason': 'Source75 recovered a concrete full-history route and four readable report examples.',
        'memory_query': 'H.4.1', 'memory_application': application, 'history_refs': [original, history, prep],
        'reopening': {'reason': 'Complete source75 sampled report evidence through its exact inline catalog; preserve all prior failures.', 'evidence_refs': [original, prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Capture the exact catalog and its full fixed-window report list.',
        'next_action': 'Verify catalog dates, preserve every response and reuse original sample bytes; separately inspect full source eligibility.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The complete retained report set may be readable; current download does not establish immutable first release or exact historical publication clocks.',
        'falsifier': 'Catalog date schema conflicts, missing responses, wrong report dates or fields, or information-time gaps prevent readiness.',
        'resources': {'seconds': 6000., 'data_calls': MAX_CALLS, 'storage_bytes': 536870912},
        'diagnostic_question': 'Can every officially listed H.4.1 release from2021-01-01through2026-07-16 be retained for complete source validation?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [original, history, prep, contract, ref(ROOT / 'tools/aer_fed_balance_source.py'), ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'catalog_url': CATALOG, 'source_window': [START, END],
            'follow_rule': 'Read explicit yearValue/Months/Dates list, preserve all dates, filter fixed window, freeze queue before body requests; request /releases/h41/YYYYMMDD/h41.htm only.',
            'reuse_rule': 'Same exact URL from source75 only, hash and NAS bytes verified, original capture time retained.',
            'max_requests': MAX_CALLS, 'per_request_byte_cap': BYTE_CAP, 'total_byte_cap': TOTAL_CAP,
            'timeout_seconds': 20, 'retries': 0, 'candidate_designed': False, 'automatic_readiness_grant': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-fed-history', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_fed_balance_source.py', 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect())
    receipts = []; calls = 0; received = 0; errors = []
    def persist(complete=False):
        write_json(OUT / 'capture-receipt.json', {'sources': receipts, 'calls': calls, 'received_bytes': received, 'errors': errors, 'complete': complete})
    def fetch(url, kind, day=None):
        nonlocal calls, received
        assert allowed(url) and calls < MAX_CALLS and received < TOTAL_CAP
        calls += 1; row = {'url': url, 'kind': kind, 'catalog_date': day, 'request_performed': True,
            'captured_at': datetime.now(timezone.utc).isoformat()}; started = time.perf_counter(); raw = None
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,application/json'}), timeout=20) as response:
                raw = response.read(min(BYTE_CAP, TOTAL_CAP - received) + 1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw); p = OUT / 'raw' / ('catalog.json' if kind == 'catalog' else f'{day}.html')
            p.parent.mkdir(exist_ok=True); p.write_bytes(raw)
            row.update(file=p.relative_to(OUT).as_posix(), bytes=len(raw), sha256=file_hash(p))
            assert len(raw) <= BYTE_CAP and received <= TOTAL_CAP
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500]); raw = None
        row['seconds'] = time.perf_counter() - started; receipts.append(row); persist()
        if kind == 'catalog' or calls % 20 == 0 or row['status'] != 'received':
            print(json.dumps({'calls': calls, 'date': day, 'status': row['status'], 'error_type': row.get('error_type'), 'received_bytes': received}), flush=True)
        time.sleep(.25); return raw
    raw = fetch(CATALOG, 'catalog')
    if raw is None:
        errors.append('Exact catalog unavailable; no guessed date enumeration performed'); persist(True); return
    try:
        data = json.loads(raw); assert isinstance(data, list)
        dates = []
        for year in data:
            for month in year['Months']:
                for day in month['Dates']:
                    assert isinstance(day, str) and re.fullmatch(r'\d{8}', day)
                    assert str(year['yearValue']) == day[:4]
                    datetime.strptime(day, '%Y%m%d'); dates.append(day)
        assert len(dates) == len(set(dates))
        selected = sorted(d for d in dates if START <= d <= END)
        assert selected and len(selected) + 1 <= MAX_CALLS
        queue = [{'date': d, 'url': f'https://www.federalreserve.gov/releases/h41/{d}/h41.htm'} for d in selected]
        write_json(OUT / 'frozen-queue.json', {'catalog_sha256': receipts[0]['sha256'], 'total_catalog_dates': len(dates), 'source_window': [START, END], 'queue': queue})
    except Exception as exc:
        errors.append({'stage': 'catalog_parse', 'error_type': type(exc).__name__, 'error': str(exc)[:500]}); persist(True); return
    previous = {r['url']: r for r in read_json(OLD / 'capture-receipt.json')['sources'] if r['kind'] == 'dated_report'}
    for item in queue:
        if item['url'] in previous:
            prior = previous[item['url']]; p = store.resolve(prior['sha256'])
            assert p.read_bytes() == (OLD / prior['file']).read_bytes()
            target = OUT / 'raw' / f"{item['date']}.html"; target.parent.mkdir(exist_ok=True); shutil.copyfile(p, target)
            receipts.append({**prior, 'kind': 'dated_report', 'catalog_date': item['date'], 'request_performed': False,
                'reused_from': original, 'original_file': prior['file'], 'file': target.relative_to(OUT).as_posix()}); persist()
        else:
            fetch(item['url'], 'dated_report', item['date'])
    persist(True)
    print(json.dumps({'complete': True, 'calls': calls, 'report_dates': len(queue), 'reused_reports': sum(not r['request_performed'] for r in receipts),
        'unavailable_responses': sum(r['status'] != 'received' for r in receipts), 'received_bytes': received}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT / 'execution.json'); receipt = read_json(OUT / 'capture-receipt.json'); review = read_json(OUT / 'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running' and receipt['complete']
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc) - datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-fed-history-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'ledger_sha256': result['handoff']['ledger_sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
