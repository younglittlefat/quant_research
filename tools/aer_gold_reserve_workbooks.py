"""Source69: capture only the 24 actual workbook URLs omitted by source68."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref
from aer_gold_reserve_source import allowed

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-workbooks-v1'
PREP = ROOT / 'artifacts/aer-gold-reserve-workbooks-preparation-v1'
OLD = ROOT / 'artifacts/aer-gold-reserve-source-v1'
TRIAL = 'AER-GOLD-RESERVE-WORKBOOKS-69'
DIRECTION = 'official-gold-reserve-workbook-reconciliation'


def capture():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT / 'reports/aer-gold-reserve-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 68 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == old['budget']['attempts'] == 68 and old['plan_allocation'] == {'engineering': 54, 'research': 14}
    source = ref(OLD / 'artifact_bundle.json'); store.resolve(source['sha256'])
    discovery = read_json(OLD / 'attachment-discovery.json')
    urls = discovery['unique_urls']; assert len(urls) == len(set(urls)) == 24 and all(allowed(u) for u in urls)
    for row in discovery['anchors']: assert file_hash(OLD / row['parent_file']) == row['parent_sha256']
    contract = ref(ROOT / 'docs/adaptive-etf-gold-reserve-workbooks.md')
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    shutil.copyfile(__file__, PREP / Path(__file__).name); shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    write_json(PREP / 'exact-workbook-routes.json', {'source68_ref': source, 'discovery': discovery})
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['data_calls'] += 2
    mandate['plan_allocation'] = {'engineering': 55, 'research': 14}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate); restored['budget'] = old['budget']; restored['plan_allocation'] = old['plan_allocation']; restored['requirements_ref'] = old['requirements_ref']
    assert restored == old
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add exactly one engineering plan, one attempt and two data calls to capture the 24 actual source68 workbook URLs. Remaining22calls plus2 cover this fixed set. Preserve all other ceilings, prior use and scientific criteria.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert after['state'][key] == state[key], key
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP / 'preservation.json', {'revision_sha256': revision['sha256'], 'old_use_history_scientific_criteria_preserved': True,
        'budget_delta': {'trials': 1, 'attempts': 1, 'data_calls': 2}, 'all_other_ceilings_unchanged': True})
    preparation = store.freeze_tree(PREP)
    application = 'Source68 shows68monthlyHTMLstocks and24exactworkbookURLs; parseromission is not providerabsence. Preserve originalfailure, visible/emptyanchoridentity, and unprovenmonthlypublicavailability. NoA205ornewmechanism.'
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '官方黄金储备原附件、月份及版本一致性核对',
        'difference': 'Only the exact workbook URLs found in source68; separate visible anchors from title metadata and inspect retained older attachments.',
        'scope': {'assets': ['518880.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Workbook unavailable, amount mismatch, wrong period, or publication clock unresolved.',
        'priority_reason': 'Actual parser omission and 24 retained URLs permit a finite source repair.',
        'memory_query': '黄金储备', 'memory_application': application, 'history_refs': [source, preparation],
        'reopening': {'reason': 'Source68 parser omitted real workbook anchors; repair the exact identified source gap.', 'evidence_refs': [source]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Read the exact24originalworkbooks under the minimal same-ledger extension.',
        'next_action': 'Preserve all raw files and compare their actual periods and units to source68; no economic design.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Visible workbooks may agree with annual HTML, while empty anchors may retain partial older vintages or unrelated years.',
        'falsifier': 'Missing files, workbook/HTML mismatch or no actual monthly publication clocks; all block source qualification.',
        'resources': {'seconds': 1800., 'data_calls': 24, 'storage_bytes': 67108864},
        'diagnostic_question': 'Which stock months and versions do the24actualworkbooks contain, and what source timing can be proven?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [source, preparation, contract, ref(ROOT / 'tools/aer_gold_reserve_source.py'), ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'urls': urls, 'max_requests': 24, 'per_request_byte_cap': 2097152, 'total_received_byte_cap': 50331648,
            'timeout_seconds': 20, 'retries': 0, 'candidate_designed': False, 'no_new_discovery_or_url_guessing': True}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-gold-workbooks', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()}); write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_gold_reserve_source.py', 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    records = []; received = 0
    for url in urls:
        row = {'url': url, 'kind': 'workbook', 'anchors': [r for r in discovery['anchors'] if r['url'] == url],
            'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as response:
                assert allowed(response.url)
                raw = response.read(2097153)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw)
            path = OUT / 'raw' / (f'{len(records):03}'+Path(urlsplit(url).path).suffix.lower()); path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= 2097152 and received <= 50331648
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        records.append(row); write_json(OUT / 'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received})
        print(json.dumps({k: row.get(k) for k in ['file', 'status', 'bytes', 'error_type']}), flush=True)
        time.sleep(.25)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    receipt = read_json(OUT / 'capture-receipt.json'); execution = read_json(OUT / 'execution.json'); review = read_json(OUT / 'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-gold-reserve-workbooks.json', result)
    print(json.dumps({'evidence_ref': bundle, 'handoff': result['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['capture','finish']); a = p.parse_args()
    (capture if a.action == 'capture' else finish)()
