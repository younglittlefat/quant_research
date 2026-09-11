"""Source68: SAFE annual reserve tables and stock-unit/publication evidence."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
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
from aer_treasury_calendar_source import Links, decode_html, ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-gold-reserve-source-v1'
PREP = ROOT / 'artifacts/aer-gold-reserve-preparation-v1'
HISTORY = ROOT / 'artifacts/aer-history-v26'
TRIAL = 'AER-GOLD-RESERVE-SOURCE-68'
DIRECTION = 'official-gold-reserve-quantity-source'
MAX_CALLS = 24
BYTE_CAP = 4 * 1024 * 1024
TOTAL_CAP = 48 * 1024 * 1024
SEEDS = [
    {'kind': 'table_catalog', 'url': 'https://www.safe.gov.cn/safe/gfcbzc/'},
    {'kind': 'wrapper_catalog', 'url': 'https://www.safe.gov.cn/safe/whcb/'},
    {'kind': 'wrapper', 'year': 2021, 'url': 'https://www.safe.gov.cn/safe/2020/0207/22232.html'},
]


def allowed(url):
    p = urlsplit(url)
    return p.scheme in ['http', 'https'] and p.hostname == 'www.safe.gov.cn' and p.username is None and p.password is None


def capture():
    assert Path(central_module.__file__).resolve() == ROOT / 'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == '8a1e30710d25052ac6317401ff6fe54a27e100c9248fbe830586201596fe2424'
    assert state['lease'] is None and state['used']['trials'] == 67 and not OUT.exists() and not PREP.exists()
    assert old['budget']['trials'] == old['budget']['attempts'] == 68
    assert old['plan_allocation'] == {'engineering': 53, 'research': 15}
    assert len(list(HISTORY.glob('*-search.json'))) == 15
    history = store.freeze_tree(HISTORY)
    contract = ref(ROOT / 'docs/adaptive-etf-gold-reserve-source.md')
    PREP.mkdir(); write_json(PREP / 'lane-before.json', before)
    shutil.copyfile(__file__, PREP / Path(__file__).name)
    shutil.copyfile(contract['path'], PREP / 'source-contract.md')
    write_json(PREP / 'discovered-routes.json', {'seeds': SEEDS, 'history_ref': history,
        'candidate_designed': False, 'candidate_returns': None,
        'evidence_value': 'Official annual tables and directly linked workbooks separately report ounces and valuation; publication timing is unresolved.'})
    mandate = deepcopy(old); mandate['plan_allocation'] = {'engineering': 54, 'research': 14}
    mandate['requirements_ref'] = contract
    restored = deepcopy(mandate); restored['plan_allocation'] = old['plan_allocation']; restored['requirements_ref'] = old['requirements_ref']
    assert restored == old
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Transfer the final unused research slot to a bounded check of newly identified official gold reserve stock tables. All total resource ceilings, prior use and scientific criteria remain unchanged.'})
    after = ledger.status(); write_json(PREP / 'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert after['state'][key] == state[key], key
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP / 'preservation.json', {'revision_sha256': revision['sha256'],
        'old_use_trials_exposures_confirmations_rounds_preserved': True,
        'all_resource_ceilings_and_scientific_criteria_unchanged': True, 'plan_allocation': mandate['plan_allocation']})
    preparation = store.freeze_tree(PREP)
    application = ('Fifteen new serial central queries and exact NAS contracts reject old I194-R09 real yield and I140 unlock definitions. '
        'Bounded gold quantity queries do not prove global novelty; ten external history documents remain missing. '
        'Official reserve ounce stock is distinct from price valuation and market net purchases; no A205 design.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '官方黄金储备数量及原始公布信息来源检查',
        'difference': 'Directly reported ounce stocks and linked annual workbooks permit source reconciliation before any economic formula.',
        'scope': {'assets': ['518880.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Missing months, units or publication evidence prevent source qualification.',
        'priority_reason': 'Observed official tables and annual workbook links give a specific bounded source route.',
        'memory_query': '黄金储备', 'memory_application': application, 'history_refs': [history, preparation]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Inspect annual gold stock source units, coverage and timing under the same ledger.',
        'next_action': 'Capture bounded official catalogs, six annual tables and linked workbooks; no economic design.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Reported quantity and valuation may be recoverable and consistent across formats; annual update dates may not establish monthly availability.',
        'falsifier': 'Missing or conflicting quantities, incomplete time evidence or no immutable first vintages.',
        'resources': {'seconds': 1800., 'data_calls': MAX_CALLS, 'storage_bytes': 67108864},
        'diagnostic_question': 'Are monthly official ounce stocks complete and consistent, and which actual publication/vintage facts are established?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, preparation, contract, ref(ROOT / 'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'seeds': SEEDS, 'max_requests': MAX_CALLS, 'per_request_byte_cap': BYTE_CAP,
            'total_received_byte_cap': TOTAL_CAP, 'timeout_seconds': 20, 'retries': 0,
            'follow_rule': 'Only official reserve asset titles for 2021..2026 from catalogs; only html/xlsx/xls body links from resulting wrappers. Deduplicate exact URLs. No PDF or news fetch.',
            'prior_annual_html_values_seen': True, 'candidate_designed': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-gold-reserve-source', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT / 'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT / 'plan.json', plan)
    for name in [Path(__file__).name, 'aer_treasury_calendar_source.py']: shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    queue = [dict(s, parent=None) for s in SEEDS]; seen = set(); records = []; received = 0
    while queue and len(records) < MAX_CALLS and received < TOTAL_CAP:
        item = queue.pop(0); url = item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url)
        row = {**item, 'captured_at': datetime.now(timezone.utc).isoformat(), 'request_performed': True}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as response:
                assert allowed(response.url)
                raw = response.read(min(BYTE_CAP, TOTAL_CAP-received)+1)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_last_modified=response.headers.get('Last-Modified'), http_date=response.headers.get('Date'))
            received += len(raw)
            suffix = Path(urlsplit(url).path).suffix.lower() if item['kind'] == 'workbook' else '.html'
            path = OUT / 'raw' / (f'{len(records):03}' + suffix); path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= BYTE_CAP and received <= TOTAL_CAP, 'Received byte cap exceeded'
            row['status'] = 'received'
            if item['kind'] != 'workbook':
                html, encoding = decode_html(raw, row['content_type']); page = Links(); page.feed(html)
                row.update(encoding=encoding, links=page.links)
                decoded = OUT / 'decoded' / (f'{len(records):03}.txt'); decoded.parent.mkdir(exist_ok=True); decoded.write_text(''.join(page.text), encoding='utf-8')
                for link in page.links:
                    child = urldefrag(urljoin(row['final_url'], link['href']))[0]
                    if not allowed(child): continue
                    label = re.sub(r'\s+', '', link['text'])
                    annual = re.search(r'官方储备资产[（(](202[1-6])年?[）)]', label)
                    if item['kind'] in ['table_catalog', 'wrapper_catalog'] and annual:
                        queue.append({'kind': 'annual_table' if item['kind'] == 'table_catalog' else 'wrapper',
                            'year': int(annual.group(1)), 'url': child, 'parent': url, 'link_text': link['text']})
                    elif item['kind'] == 'wrapper' and re.fullmatch(r'(?:html|xlsx|xls){1,2}', label, re.I):
                        queue.append({'kind': 'annual_table' if 'html' in label.lower() else 'workbook',
                            'year': item['year'], 'url': child, 'parent': url, 'link_text': link['text']})
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        records.append(row)
        write_json(OUT / 'capture-receipt.json', {'sources': records, 'calls': len(records), 'received_bytes': received,
            'queue': queue, 'complete': not any(x['url'] not in seen for x in queue)})
        print(json.dumps({k: row.get(k) for k in ['kind', 'year', 'status', 'bytes', 'error_type']}, ensure_ascii=False), flush=True)
        time.sleep(.25)


def finish():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    execution = read_json(OUT / 'execution.json'); review = read_json(OUT / 'review.json'); receipt = read_json(OUT / 'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert review['status'] in ['inconclusive', 'blocked_qualification'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT / 'reports/aer-gold-reserve-source.json', result)
    print(json.dumps({'evidence_ref': bundle, 'handoff': result['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
