"""Capture publicly listed index-state records before any R07 strategy reopen."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
import argparse
import json
import re
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-commodity-public-state-v1'
PRIOR = ROOT/'artifacts/aer-commodity-method-source-v1'
TRIAL = 'AER-COMMODITY-STATE-38'
DIRECTION = 'commodity-index-actual-public-state-check'
SEEDS = [
    ('shfe_2023_method.pdf', 'https://www.shfe.com.cn/services/indexopt/indexcompile/202107/P020240320696390069485.pdf'),
    ('esunny_ecia_method.pdf', 'https://www.esunny.com.cn/profile/upload/2019/0830/1567159839123402.pdf'),
    ('esunny_rule_list.html', 'https://www.esunny.com.cn/exchange/handbook/rule/1'),
    *[(f'esunny_notice_list_{i}.html', f'https://www.esunny.com.cn/exchange/notice/{i}') for i in range(1, 5)],
    *[(f'esunny_weight_list_{i}.html', f'https://www.esunny.com.cn/exchange/weight/{i}') for i in range(1, 3)],
]


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def capture_one(name, url, provenance):
    path = OUT/name; assert not path.exists()
    receipt_path = OUT/'capture-receipt.json'
    receipt = read_json(receipt_path) if receipt_path.exists() else {'sources': [], 'new_calls': 0}
    assert receipt['new_calls'] < 128 and url not in [x['url'] for x in receipt['sources']]
    assert urlparse(url).hostname in ['www.esunny.com.cn', 'www.shfe.com.cn']
    record = {'url': url, 'file': name, 'provenance': provenance,
              'captured_at': datetime.now(timezone.utc).isoformat()}
    started = time.perf_counter()
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(request, timeout=25) as response:
            data = response.read(8388609)
            record.update({'http_status': response.status, 'content_type': response.headers.get('Content-Type'), 'final_url': response.url})
        assert len(data) <= 8388608, 'source exceeds byte cap'
        assert sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())+len(data) <= 67108864
        assert not name.endswith('.pdf') or data.startswith(b'%PDF'), 'non-PDF response'
        path.write_bytes(data)
        record.update({'status': 'received', 'bytes': len(data), 'sha256': file_hash(path)})
    except Exception as exc:
        record.update({'status': 'unavailable', 'error_type': type(exc).__name__})
    record['seconds'] = time.perf_counter()-started
    receipt['sources'].append(record); receipt['new_calls'] += 1
    write_json(receipt_path, receipt)
    return record


def begin():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': 'Historical commodity index method and actual roll-state source certification; engineering only',
        'difference': 'Actual Esunny UI exposes in-sample dated roll notices and quarterly weights;37covered partial SHFE methods and identified this next independent source path.',
        'scope': {'assets': ['159985.SZ', '159980.SZ', '159981.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'data_status_scope': 'Public source pages available for auditing, not complete strategy inputs.',
        'first_falsifier': 'A necessary dated actual constituent/roll state or effective method remains uncertified.',
        'priority_reason': 'Recover exact source states before designing any strategy.',
        'memory_query': 'I193-R07',
        'memory_application': 'Reopen source preparation with actual public-state documents; retain37 and all original R07 failures and definitions.',
        'reopening': {'reason': 'Follow the specific next source path in37using observed official Esunny navigation and SHFE modern mirror; no formula or outcome changes.',
                      'evidence_refs': [ref(PRIOR/'artifact_bundle.json')]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': '37 added partial primary methods. Actual public navigation now reveals Esunny historical roll notices and quarterly weights, an independent state source beyond old aggregate bars.',
        'next_action': 'Capture known primary2023mirror, ECIA2019method, rules and fixed notice/weight listings; follow only source-grounded in-sample detail/attachment links within the frozen cap.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Actual roll announcements can add state evidence unavailable in aggregate index bars, but their completeness and applicability must be checked.',
        'falsifier': 'A necessary version, dated constituent/roll state, weight or quote input remains unreconstructible.',
        'resources': {'seconds': 3000., 'data_calls': 128, 'storage_bytes': 67108864},
        'diagnostic_question': 'Can actual public index-state notices and effective methods repair the old R07 source gate without fitting exposures to index returns?',
        'memory_application': 'Preserve37 transport failures and date anomalies. This is source preparation, no candidate formula/target/return. Quarterly weights are parameter observations, not daily exposure proxies.',
        'diagnostic_code_ref': ref(__file__), 'data_refs': [ref(PRIOR/'artifact_bundle.json')],
        'source_contract': {'seeds': [{'file': n, 'url': u} for n, u in SEEDS],
            'seed_provenance': 'OfficialSHFE2023mirror from publicsearch. ActualEsunny UI routes observed via indexintro->handbook->ECIAmethod; noticepagination1/4/7and weightpagination1/2/3 verified.',
            'allowed_followups': 'Only links actually parsed from captured Esunny listings/details. Include dated notices2021-01-01..2026-07-16 and quarterlyweights2021-03-01..2026-07-16; include ECIA-relevant method/rule pages and their PDF/image attachments. Do not enumerate unlisted detailIDs.',
            'max_calls': 128, 'max_total_bytes': 67108864, 'max_each_bytes': 8388608,
            'retries': 0, 'readiness_rule': 'Source identity, applicability, effective state and all actual price/expiry fields must be complete; a directory of notices does not itself certify coverage.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-commodity-state', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    for name, url in SEEDS:
        print(json.dumps(capture_one(name, url, 'fixed_preregistered_seed'), ensure_ascii=True), flush=True)


def follow():
    requests = read_json(OUT/'followup-requests.json')['requests']
    receipt = read_json(OUT/'capture-receipt.json')
    previous = {x['url'] for x in receipt['sources']}
    for r in requests:
        if r['url'] in previous:
            continue
        source = OUT/r['parent_file']; assert file_hash(source) == r['parent_sha256']
        # Every follow-up must be an actual source reference, not a guessed endpoint.
        assert r['literal_reference'] in source.read_text(encoding='utf-8')
        assert urljoin(r['parent_url'], r['literal_reference']) == r['url']
        print(json.dumps(capture_one(r['file'], r['url'], r), ensure_ascii=True), flush=True)


def finish():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json')
    receipt = read_json(OUT/'capture-receipt.json')
    assert review['candidate_returns'] is None and review['candidate_targets_computed'] is False
    bundle = CentralStore().freeze_tree(OUT)
    elapsed = (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds()
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': elapsed, 'data_calls': receipt['new_calls'],
               'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={'observed': review['observed'], 'explanation': review['explanation'],
                    'memory_application': review['memory_application'], 'next_action': review['next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive',
        'reason': review['explanation'], 'failure_boundary': review['failure_boundary'],
        'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    write_json(ROOT/'reports/aer-commodity-public-state-v1.json', {'result': review, 'evidence_ref': bundle,
                                                             'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'bundle': bundle, 'handoff': ledger.handoff(compact=True)}, ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['begin', 'follow', 'finish'])
    args = parser.parse_args(); {'begin': begin, 'follow': follow, 'finish': finish}[args.action]()
