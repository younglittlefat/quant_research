"""Source75: inspect observed H.4.1 publication, field and catalog evidence."""
from copy import deepcopy
from datetime import datetime, timezone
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
OUT = ROOT / 'artifacts/aer-fed-balance-source-v1'
PREP = ROOT / 'artifacts/aer-fed-balance-preparation-v1'
HISTORY = ROOT / 'artifacts/aer-history-v29'
TRIAL = 'AER-FED-BALANCE-SOURCE-75'
DIRECTION = 'fed-balance-publication-source-inspection'
SEEDS = [('catalog', 'https://www.federalreserve.gov/releases/h41/default.htm'),
    ('about', 'https://www.federalreserve.gov/releases/h41/about.htm'),
    ('qa', 'https://www.federalreserve.gov/releases/h41/h41_technical_qa.htm'),
    ('announcements', 'https://www.federalreserve.gov/feeds/h41.html'),
    *[('dated_report', f'https://www.federalreserve.gov/releases/h41/{day}/h41.htm')
      for day in ['20210513', '20210701', '20250102', '20250417']]]
BYTE_CAP = 2 * 1024 * 1024
TOTAL_CAP = 24 * 1024 * 1024


def allowed(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname == 'www.federalreserve.gov' and p.username is None and p.password is None


def capture():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before == read_json(HISTORY / 'lane-before.json')
    assert state['lease'] is None and state['used']['trials'] == 74
    assert not ledger.handoff(compact=True)['pending_trials']
    assert not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == 74 and old['budget']['attempts'] == 73
    assert old['budget']['attempts'] == state['used']['attempts']
    assert old['plan_allocation'] == {'engineering': 59, 'research': 15}
    for i in range(16):
        r = read_json(HISTORY / f'{i:02}-search.json')['result']
        assert r['source'] == 'shared_mysql' and r['continuous']['ledger_sha256'] == before['sha256']
    history = store.freeze_tree(HISTORY)
    contract = ref(ROOT / 'docs/adaptive-etf-fed-balance-source.md')
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    shutil.copyfile(__file__, PREP / Path(__file__).name)
    shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    write_json(PREP / 'source-evidence.json', {'history_ref': history, 'seeds': SEEDS,
        'candidate_designed': False, 'evidence_value': 'Dated retained releases plus actual delay notices can distinguish report date from public availability; raw catalog routing and selected fields are not yet verified.'})
    mandate = deepcopy(old)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 12
    mandate['plan_allocation'] = {'engineering': 60, 'research': 15}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan, one attempt and twelve requests for observed Fed H.4.1 dated reports, actual delay notices and catalog routing before economic design; all other ceilings and prior scientific state preserved.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions'] and len(after['state']['versions']) == len(state['versions']) + 1
    write_json(PREP / 'preservation.json', {'revision_sha256': revision['sha256'],
        'delta': {'trials': 1, 'attempts': 1, 'data_calls': 12}, 'prior_use_trials_exposure_confirmations_rounds_preserved': True,
        'other_ceilings_and_scientific_rules_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Sixteen bounded central history queries retain ten external gaps and dividend truncation. '
        'Exact I10 has zero defensive dividend events despite field readiness; I27 TGA hit is mortgage substring. '
        'I196 funding and HKMA65-67 failures remain distinct unclosed identification limits. '
        'Fed source inspection is not an economic mechanism or a CFTC/SFC timing repair; no A206 formula.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美联储周度会计余额与实际公布时间来源核对',
        'difference': 'Inspect explicitly dated official H.4.1 pages and delay notices before any economic mapping; this is source engineering only.',
        'scope': {'assets': ['513100.SH', '513500.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Unretrievable pages, ambiguous table fields, no actual publication clock or unavailable catalog; no full-history grant from sample data.',
        'priority_reason': 'Official observed dated releases and actual delay notices provide a bounded way to inspect timing beyond nominal schedules.',
        'memory_query': 'H.4.1', 'memory_application': application, 'history_refs': [history, prep],
        'reopening': {'reason': 'Source-only check of concrete new official routes while preserving earlier funding and currency-board failures.', 'evidence_refs': [history, prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Inspect eight observed Fed pages and at most four visibly referenced catalog resources.',
        'next_action': 'Capture bounded sources, inspect publication delays and row semantics, then archive qualification limits.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Dated pages and delay notices may support retained-publication data; complete catalog, vintage and full-Base qualifications remain unproven.',
        'falsifier': 'Missing raw source, absent clock, wrong field or unusable catalog route; samples cannot grant full-Base readiness.',
        'resources': {'seconds': 2000., 'data_calls': 12, 'storage_bytes': 67108864},
        'diagnostic_question': 'What exact H.4.1 catalog, fields and publication-time evidence are present in the observed official sources?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, prep, contract, ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'seeds': SEEDS, 'max_requests': 12, 'per_request_byte_cap': BYTE_CAP, 'total_byte_cap': TOTAL_CAP,
            'timeout_seconds': 20, 'retries': 0, 'allowed_host': 'www.federalreserve.gov',
            'follow_rule': 'At most four exact JS/JSON/XML script/resource references visibly present in catalog HTML, on same Fed host with h41 or release-date path; do not execute scripts or recursively follow resources.',
            'candidate_designed': False, 'full_history_qualification': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-fed-source', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect())
    queue = [{'kind': k, 'url': u, 'parent': None} for k, u in SEEDS]
    records = []; seen = set(); received = 0
    while queue and len(records) < 12 and received < TOTAL_CAP:
        item = queue.pop(0); url = item['url']; assert allowed(url)
        if url in seen: continue
        seen.add(url); row = {**item, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        started = time.perf_counter()
        try:
            with opener.open(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,application/json,text/javascript'}), timeout=20) as response:
                raw = response.read(min(BYTE_CAP, TOTAL_CAP - received) + 1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw)
            p = OUT / 'raw' / f'{len(records):03}.bin'; p.parent.mkdir(exist_ok=True); p.write_bytes(raw)
            row.update(file=p.relative_to(OUT).as_posix(), sha256=file_hash(p), bytes=len(raw))
            assert len(raw) <= BYTE_CAP and received <= TOTAL_CAP
            body, encoding = decode_html(raw, row['content_type']); row.update(status='received', encoding=encoding)
            if item['kind'] == 'catalog':
                refs = re.findall(r'(?:src|href)\s*=\s*[\"\']([^\"\']+)[\"\']', body, re.I)
                row['visible_resource_references'] = refs
                for href in refs:
                    child = urljoin(url, href); part = urlsplit(child); path = part.path.lower()
                    if (allowed(child) and re.search(r'\.(?:js|json|xml)$', path)
                            and ('h41' in path or 'releasedate' in path or 'release-date' in path)
                            and child not in seen and child not in [v['url'] for v in queue]):
                        if sum(v['kind'] == 'catalog_resource' for v in queue) >= 4: break
                        queue.append({'kind': 'catalog_resource', 'url': child, 'parent': url})
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter() - started; records.append(row)
        write_json(OUT / 'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received, 'queue': queue, 'complete': not queue})
        print(json.dumps({k: row.get(k) for k in ['kind', 'url', 'status', 'bytes', 'error_type']}), flush=True)
        time.sleep(.25)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT / 'execution.json'); review = read_json(OUT / 'review.json'); receipt = read_json(OUT / 'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc) - datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-fed-balance-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'ledger_sha256': result['handoff']['ledger_sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
