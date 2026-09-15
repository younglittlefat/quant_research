"""Source77: capture the observed official RSS directory and H.4.1 XML."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_balance_source import allowed
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
START = ROOT / 'artifacts/aer-fed-clock-start-v1'
PREP = ROOT / 'artifacts/aer-fed-clock-preparation-v1'
OUT = ROOT / 'artifacts/aer-fed-clock-source-v1'
TRIAL = 'AER-FED-CLOCK-SOURCE-77'
DIRECTION = 'fed-balance-notice-timestamp-source'
SEEDS = [('directory', 'https://www.federalreserve.gov/feeds/feeds.htm'),
    ('announcement_xml', 'https://www.federalreserve.gov/feeds/h41.xml')]


def capture():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before == read_json(START/'lane-before.json')
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-balance-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 76 and state['used']['attempts'] == 75
    assert old['budget']['trials'] == 76 and old['budget']['attempts'] == 75
    assert old['plan_allocation'] == {'engineering': 61, 'research': 15}
    assert not OUT.exists() and not PREP.exists() and not ledger.handoff(compact=True)['pending_trials']
    refs = [ref(ROOT/'artifacts'/name/'artifact_bundle.json') for name in ['aer-fed-clock-discovery-v1',
        'aer-fed-balance-source-v1', 'aer-fed-history-source-v1', 'aer-history-v29']]
    for obj in refs: store.resolve(obj['sha256'])
    contract = ref(ROOT/'docs/adaptive-etf-fed-clock-source.md')
    start = store.freeze_tree(START)
    PREP.mkdir(); shutil.copyfile(__file__, PREP/Path(__file__).name)
    shutil.copyfile(contract['path'], PREP/'source-contract.md')
    write_json(PREP/'lane-before.json', before)
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 62, 'research': 15}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old and mandate['budget']['data_calls'] == old['budget']['data_calls']
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan and one attempt to inspect the exact official RSS XML linked by the Fed directory; existing14requests cover two fixed fetches. Preserve all other ceilings, prior use and scientific rules.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions'] and len(after['state']['versions']) == len(state['versions']) + 1
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'], 'budget_delta': {'trials': 1, 'attempts': 1},
        'all_prior_use_trials_exposure_rounds_confirmations_and_scientific_rules_preserved': True,
        'other_resource_ceilings_unchanged': True})
    prep = store.freeze_tree(PREP)
    application = ('Source75/76 preserve289retained reports but actual delay clocks and immutable vintages remain unqualified. '
        'The official RSS directory now supplies an exact XML link; web tool unsupported media type is not source absence. '
        'Sixteen prior history queries and all old failures remain; source engineering is not an economic mechanism or A206 design.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美联储历史延迟公告时间戳来源核对',
        'difference': 'Inspect the exact official RDF/XML feed and its parent directory for event timing beyond date-only HTML notices.',
        'scope': {'assets': ['513100.SH', '513500.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Unreadable XML, no timestamps, only update times, absent restoration notice or mismatch with retained HTML prevents time qualification.',
        'priority_reason': 'A concrete official XML link may supply finer timestamps for the observed2025delay events.',
        'memory_query': 'H.4.1', 'memory_application': application, 'history_refs': [*refs, start, prep],
        'reopening': {'reason': 'Exact new official XML route can resolve part of the75/76clock boundary without returns.', 'evidence_refs': [refs[0], prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Capture two fixed official source URLs for timestamp inspection.',
        'next_action': 'Compare actual XML timestamps and notice meanings with HTML; do not infer a data release from a delay notice.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'The official feed may contain exact notice timestamps, while absence of a data-available event or first-vintage record may retain qualification gaps.',
        'falsifier': 'No source, no suitable time metadata or ambiguous notice meaning; announcement time alone does not establish data availability.',
        'resources': {'seconds': 1800., 'data_calls': 2, 'storage_bytes': 67108864},
        'diagnostic_question': 'Which actual timestamp and data-availability facts do the official RSS entries establish for the observed H.4.1 delays?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [*refs, start, prep, contract, ref(ROOT/'tools/aer_fed_balance_source.py'), ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'seeds': SEEDS, 'max_requests': 2, 'per_request_byte_cap': 2097152, 'total_byte_cap': 4194304,
            'timeout_seconds': 20, 'retries': 0, 'no_script_execution_or_recursive_fetch': True,
            'candidate_designed': False, 'automatic_time_or_vintage_qualification': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-fed-clock', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for name in [Path(__file__).name, 'aer_fed_balance_source.py', 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT/'tools'/name, OUT/name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl)
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect()); records = []; received = 0
    for kind, url in SEEDS:
        assert allowed(url)
        row = {'kind': kind, 'url': url, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        started = time.perf_counter()
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/xml,text/xml,text/html'}), timeout=20) as response:
                raw = response.read(2097153)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            p = OUT/('directory.html' if kind == 'directory' else 'h41.xml'); p.write_bytes(raw)
            received += len(raw); row.update(file=p.name, sha256=file_hash(p), bytes=len(raw))
            assert len(raw) <= 2097152 and received <= 4194304
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter()-started; records.append(row)
        write_json(OUT/'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received, 'complete': len(records) == 2})
        print(json.dumps({k: row.get(k) for k in ['kind', 'status', 'bytes', 'error_type']}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); receipt = read_json(OUT/'capture-receipt.json'); review = read_json(OUT/'review.json')
    assert receipt['complete'] and ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-fed-clock-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'ledger_sha256': result['handoff']['ledger_sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
