"""Bounded primary-method capture for the already source-blocked I193-R07."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time
import urllib.request

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-commodity-method-source-v1'
HISTORY = ROOT/'artifacts/aer-history-v7'
TRIAL = 'AER-COMMODITY-METHOD-37'
DIRECTION = 'commodity-index-historical-method-source-check'
SOURCES = [
    ('shfe_2023_method.pdf', 'https://tsite.shfe.com.cn/upload/20230713/1689236804376.pdf'),
    ('shfe_2024_method.pdf', 'https://www.shfe.com.cn/services/indexopt/indexcompile/202107/P020240725400373665908.pdf'),
    ('shfe_2021_tin_notice.pdf', 'https://www.shfe.com.cn/services/indexopt/notification/202107/P020240320696973574907.pdf'),
    ('shfe_2019_nickel_notice.pdf', 'https://tsite.shfe.com.cn/upload/20210803/1627953694720.pdf'),
    ('dce_2019_method.pdf', 'https://www.dfitc.com.cn/zhishu/resource/cms/article/365701/365915/2019070316303520537.pdf'),
    ('shfe_current_method_page.html', 'https://www.shfe.com.cn/services/indexopt/indexcompile/202107/t20210701_797543.html'),
]


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def capture():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; old = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and state['used']['trials'] == 36
    assert TRIAL not in state['trials'] and not OUT.exists()
    assert old['plan_allocation'] == {'engineering': 28, 'research': 20}
    history_bundle = CentralStore().freeze_tree(HISTORY)
    OUT.mkdir()
    write_json(OUT/'handoff-before.json', ledger.handoff(compact=True))
    mandate = deepcopy(old)
    mandate['plan_allocation'] = {'engineering': 32, 'research': 16}
    write_json(OUT/'revision.json', ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Standing user authorization requires actual inputs before design. Reallocate four unused research slots to bounded source checks, retaining the same48plan total, all other budgets, failures and scientific gates.'}))
    after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'trials', 'last_round']:
        assert after[key] == state[key], key
    assert mandate['budget'] == old['budget'] and mandate['statistics'] == old['statistics']
    assert mandate['criteria'] == old['criteria']
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': 'Historical commodity index method and actual roll-state source certification; engineering only',
        'difference': 'I193-R07 already restored720provisional price requirements but never certified actual exposures. Capture primary2023/2024method tables and historical change notices; inspect their precise historical scope before any economic reopen.',
        'scope': {'assets': ['159985.SZ', '159980.SZ', '159981.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'data_status_scope': 'Existing frozen historical diagnostics plus discovered public documents for source inspection, not a ready candidate feature panel.',
        'first_falsifier': 'An indispensable historical method version, actual near/roll state or next eligible far selection remains uncertified.',
        'priority_reason': 'Actual price coverage was previously repaired; a method-source difference could resolve the remaining source gate without inventing a proxy.',
        'memory_query': 'I193-R07',
        'memory_application': 'Reopened exact I193-R07 plan, source manifest and mapping review. Preserve7two-contract mealPCFs, SHFEfund/index distinction and Esunny aggregate non-identification. No old market query or return rerun.',
        'history_refs': [history_bundle]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Inspect known primary method sources and preserve source-vintage boundaries.',
        'next_action': 'Capture six fixed public sources and verify selected old source bytes, then inspect complete relevant PDF tables before closing source qualification.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Primary method documents may add historical contract-table coverage but may still leave actual state and other years unresolved.',
        'falsifier': 'Any indispensable method/state/eligible-far input remains uncertified across the fixed original sample.',
        'resources': {'seconds': 2400., 'data_calls': 6, 'storage_bytes': 33554432},
        'diagnostic_question': 'Do newly captured official documents change the exact old R07 source projection enough to establish complete actual index state?',
        'memory_application': 'Source audit only: no new formula, target, candidate return, economic ranking or proxy substitution.',
        'diagnostic_code_ref': ref(__file__), 'data_refs': [history_bundle],
        'source_contract': {'requests': [{'file': n, 'url': u} for n, u in SOURCES],
            'per_request_byte_cap': 8388608, 'timeout_seconds': 25, 'retry_count': 0,
            'readiness_rule': 'Version-effective rules, actual roll exceptions, exposure weights and next-eligible far must all be independently reconstructible before candidate design.',
            'prohibited_inference': 'Current URL path year is not document vintage; largestOI, fundholdings, quarterlyweights or aggregate index levels do not independently certify actual index state.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-commodity-source', lease_seconds=3000)['token']
    write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    records = []
    try:
        manifest = read_json(HISTORY/'20260906_adaptive_etf_rotation_iter193_three_studies_20260907_v1-evidence_resumed_source_archive_manifest.json')['body']
        selected = ['public_r07_v2/gtja_2022_method_tables.pdf', 'public_r07_v1/shfe_2021q4_report.pdf']
        for relative in selected:
            item = next(x for x in manifest['files'] if x['relative'].replace('\\', '/') == relative)
            source = Path(item['path']); assert file_hash(source) == item['sha256']
            target = OUT/'reused'/Path(relative).name; target.parent.mkdir(exist_ok=True)
            shutil.copy2(source, target); assert file_hash(target) == item['sha256']
            records.append({'kind': 'reused_verified_bytes', 'original': item, 'local': ref(target)})
        for name, url in SOURCES:
            started = time.perf_counter()
            record = {'kind': 'new_public_request', 'url': url, 'file': name,
                      'captured_at': datetime.now(timezone.utc).isoformat()}
            try:
                request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(request, timeout=25) as response:
                    data = response.read(8388609)
                    record.update({'http_status': response.status, 'content_type': response.headers.get('Content-Type'),
                                   'final_url': response.url})
                assert len(data) <= 8388608, 'source exceeds preregistered byte cap'
                assert not name.endswith('.pdf') or data.startswith(b'%PDF'), 'source is not PDF bytes'
                (OUT/name).write_bytes(data)
                record.update({'status': 'received', 'bytes': len(data), 'sha256': file_hash(OUT/name)})
            except Exception as exc:
                record.update({'status': 'unavailable', 'error_type': type(exc).__name__})
            record['seconds'] = time.perf_counter()-started
            records.append(record)
            write_json(OUT/'capture-receipt.json', {'sources': records, 'new_calls': sum(r['kind']=='new_public_request' for r in records)})
        print(json.dumps({'trial': TRIAL, 'stage': 'captured_awaiting_review', 'sources': records}, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


def finish():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json')
    assert review['source_ready_for_new_strategy'] is False and review['candidate_returns'] is None
    receipt = read_json(OUT/'capture-receipt.json')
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
    write_json(ROOT/'reports/aer-commodity-method-source-v1.json', {'result': review, 'evidence_ref': bundle,
                                                               'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}, ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish'])
    args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
