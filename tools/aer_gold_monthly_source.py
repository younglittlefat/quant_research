"""Source72: capture a frozen, complete monthly gold publication shortlist."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref, decode_html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-monthly-source-v1'
PREP = ROOT / 'artifacts/aer-gold-monthly-preparation-v1'
DISCOVERY = ROOT / 'artifacts/aer-gold-monthly-discovery-v1'
TRIAL = 'AER-GOLD-MONTHLY-SOURCE-72'
DIRECTION = 'gold-reserve-retained-monthly-publication'


def source_queue():
    found = read_json(DISCOVERY / 'provisional-sources.json')
    queue = [{**r, 'role': 'monthly_primary'} for r in found['rows']]
    assert len(queue) == len({r['expected_month'] for r in queue}) == 62
    queue.append({'expected_month': '2024-05', 'url': found['diagnostic_url'], 'role': 'unit_anomaly_diagnostic'})
    queue += [{'expected_month': '2022-05', 'url': u, 'role': 'alternate'} for u in found['alternate_2022_05']]
    queue += [{'expected_month': month, 'url': found[key], 'role': 'alternate'}
              for month, key in [('2022-07', 'alternate_2022_07'), ('2024-05', 'alternate_2024_05')]]
    assert len(queue) == len({r['url'] for r in queue}) == 67
    discovery_text = '\n'.join(p.read_text(encoding='utf-8') for p in DISCOVERY.glob('*.json')
                              if p.name.startswith(('search-', 'open-')) or p.name == 'web-discovery.json')
    for row in queue:
        assert row['url'] in discovery_text, row
    return queue


def capture():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before == read_json(DISCOVERY / 'lane-before.json')
    assert before['sha256'] == read_json(ROOT / 'reports/aer-gold-publication-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 71 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == old['budget']['attempts'] == 71
    assert old['plan_allocation'] == {'engineering': 57, 'research': 14}
    queue = source_queue(); contract = ref(ROOT / 'docs/adaptive-etf-gold-monthly-source.md')
    prior = [ref(ROOT / 'artifacts' / name / 'artifact_bundle.json') for name in
             ['aer-gold-reserve-source-v1', 'aer-gold-reserve-workbooks-v1', 'aer-gold-publication-review-v1']]
    for item in prior: store.resolve(item['sha256'])
    discovery_bundle = store.freeze_tree(DISCOVERY)
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    write_json(PREP / 'source-queue.json', queue)
    write_json(PREP / 'reopening-evidence.json', {'discovery_bundle': discovery_bundle, 'prior_refs': prior,
        'already_exposed': 'All official quantities already read in source68/69. News search excerpts and occasional unrelated market commentary exposed; not candidate performance or independent future data.'})
    shutil.copyfile(__file__, PREP / Path(__file__).name)
    shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 66
    mandate['plan_allocation'] = {'engineering': 58, 'research': 14}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan, one attempt and 66 calls to inspect the fixed 67 observed monthly publication pages. Preserve all other ceilings, prior use and scientific requirements.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert after['state'][key] == state[key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP / 'preservation.json', {'revision_sha256': revision['sha256'],
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 66},
        'all_other_ceilings_and_scientific_criteria_preserved': True, 'prior_use_trials_exposures_confirmations_rounds_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Official source68/69 stocks agree but regional wrappers70/71 do not establish complete monthly clocks. '
        'Inspect 62 separate dated news reports, all fixed alternatives and one unit anomaly; keep reprint identity, '
        'own publication time and late-capture vintage limits. Existing history query and ten external-document gaps persist; no A205 design.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '黄金储备逐月保留报道的数值、单位及刊载时间核对',
        'difference': 'Separate dated monthly reports can test conditional historical availability without inferring clocks from mutable annual wrappers.',
        'scope': {'assets': ['518880.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any month lacks readable period, explicit gold quantity unit, reliable own publication date, or has conflicting source values.',
        'priority_reason': 'Complete observed 62-month shortlist plus unit counterexample supports a finite falsifiable check.',
        'memory_query': '黄金储备', 'memory_application': application, 'history_refs': [discovery_bundle, prep, *prior],
        'reopening': {'reason': 'Actual distinct monthly publication routes are observed after annual-wrapper clocks failed.', 'evidence_refs': [discovery_bundle, prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Capture and inspect the fixed 67 monthly news pages before economic design.',
        'next_action': 'Compare all raw report values, units and own dates; preserve conflicts and separately gate conditional daily availability.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Retained monthly reports may support complete conditional dated stocks; an observed unit anomaly or inaccessible reports may prevent qualification.',
        'falsifier': 'Missing month, conflicting period/value/unit/date or failed complete-prefix availability.',
        'resources': {'seconds': 3000., 'data_calls': 67, 'storage_bytes': 134217728},
        'diagnostic_question': 'Can every required monthly stock be independently read with an explicit unit and conservative own publication clock over the actual Base interval?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [contract, discovery_bundle, prep, *prior, ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'queue': queue, 'max_requests': 67, 'per_request_byte_cap': 2097152, 'total_byte_cap': 67108864,
            'timeout_seconds': 20, 'retries': 0, 'candidate_designed': False,
            'redirects': 'HTTP(S) on explicitly queued hosts only; no recursive page or media requests.',
            'vintage_boundary': 'Current retained news pages, not immutable first releases or deployment certification.'}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-gold-monthly', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    hosts = {urlsplit(r['url']).hostname for r in queue}
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert urlsplit(newurl).scheme in ['http', 'https'] and urlsplit(newurl).hostname in hosts
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect())
    records = []; received = 0
    for item in queue:
        row = {**item, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        try:
            assert received < 67108864
            with opener.open(urllib.request.Request(item['url'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as response:
                raw = response.read(min(2097152, 67108864-received)+1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw); path = OUT / 'raw' / f'{len(records):03}.html'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= 2097152 and received <= 67108864
            html, encoding = decode_html(raw, row['content_type']); row['encoding'] = encoding
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        records.append(row); write_json(OUT / 'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received})
        print(json.dumps({k: row.get(k) for k in ['expected_month', 'role', 'file', 'status', 'bytes', 'error_type']}), flush=True)
        time.sleep(.15)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    receipt = read_json(OUT / 'capture-receipt.json'); execution = read_json(OUT / 'execution.json'); review = read_json(OUT / 'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    assert review['status'] in ['blocked_qualification', 'inconclusive', 'source_verified']
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-gold-monthly-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'handoff': result['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
