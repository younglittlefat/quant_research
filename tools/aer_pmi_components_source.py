"""Recover two PMI components from previously archived original release pages."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import shutil
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/git/quant-research/artifacts/snapshots-v3/etf')
ORIGINAL = Path('D:/bt_shared_data/agent_reviews/aer193-allocation/expanded193/r01_formal_source_pack_v2')
OUT = ROOT/'artifacts/aer-pmi-components-source-v1'
HISTORY = ROOT/'artifacts/aer-history-v11'
TRIAL = 'AER-PMI-COMPONENTS-SOURCE-42'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(re.sub(r'\s+', '', ''.join(self.cell)))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
            self.cell = None

    def handle_data(self, data):
        self.text.append(data)
        if self.cell is not None:
            self.cell.append(data)


def extract(raw, month, old):
    page = Page()
    page.feed(raw)
    text = re.sub(r'\s+', '', ''.join(page.text))
    year, mon = map(int, month.split('-'))
    assert f'{year}年{mon}月中国采购经理指数运行情况' in text, 'release month title mismatch'
    # A page has manufacturing and non-manufacturing sections, plus duplicate mobile markup.
    # Read only the manufacturing narrative; the release table is checked independently below.
    sections = re.findall(r'一、中国制造业采购经理指数运行情况(.*?)(?=二、|$)', text)
    assert sections, 'manufacturing section absent'
    components = []
    for section in sections:
        orders = re.findall(r'新订单指数为([0-9]+(?:\.[0-9]+)?)%', section)
        inventory = re.findall(r'原材料库存指数为([0-9]+(?:\.[0-9]+)?)%', section)
        assert orders and inventory, 'component narrative absent'
        assert len(set(orders)) == len(set(inventory)) == 1, 'conflicting duplicated narrative'
        components.append((float(orders[0]), float(inventory[0])))
    assert len(set(components)) == 1, 'desktop/mobile component conflict'
    orders, inventory = components[0]
    target = f'{year}年{mon}月'
    # Manufacturing table: month, PMI, production, orders, input inventory, employment, delivery.
    rows = [row for row in page.rows if len(row) == 7 and row[0] == target]
    assert rows, 'current-month six-component row absent'
    matches = []
    for row in rows:
        try:
            values = tuple(float(x) for x in row[1:])
        except ValueError:
            continue
        if values[0] == float(old['pmi']) and values[2] == orders and values[3] == inventory:
            matches.append(values)
    assert matches and len(set(matches)) == 1, 'table/narrative/old headline mismatch'
    release = pd.Timestamp(old['release_at'])
    actual_timestamps = set(pd.Timestamp(x.replace('/', '-')) for x in
                            re.findall(r'20[0-9]{2}[/-][01][0-9][/-][0-3][0-9]\s+[0-2][0-9]:[0-5][0-9]', raw))
    assert release in actual_timestamps, 'old release timestamp not present in original page'
    available = pd.Timestamp(old['available_at'])
    assert available >= release and available.date() == release.date(), 'inconsistent information clock'
    assert all(0 <= x <= 100 for x in matches[0]), 'invalid diffusion index'
    return {'month': month, 'pmi': float(old['pmi']), 'new_orders': orders,
            'raw_material_inventory': inventory, 'release_at': release,
            'available_at': available, 'table_matches': len(matches),
            'timing_basis': 'Original monthly page timestamp; same-date 20:00 Asia/Shanghai availability.'}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    m = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert m['plan_allocation'] == {'engineering': 32, 'research': 16}
    m['plan_allocation'] = {'engineering': 33, 'research': 15}
    ledger.revise({'mandate': m,
        'reason': 'Transfer one unused research plan to a zero-call source recovery; total48 and all statistical/resource limits remain unchanged.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert state[key] == revised[key], key
    store = CentralStore()
    history_bundle = store.freeze_tree(HISTORY)
    direction = 'pmi-orders-inventory-original-release-recovery'
    ledger.direction({'direction_id': direction,
        'mechanism': '从已存国家统计局原始月报恢复制造业新订单与原材料库存分项的来源检查',
        'difference': 'Source recovery for old H02 pending input, not a new alpha mechanism or headline-PMI rerun. Exact old consumed panel contains only headline PMI.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Any required month lacks same-page component narrative, matching table, original publication timestamp or verified archived bytes.',
        'priority_reason': 'Read-only spot checks found both previously unextracted fields in the already archived official pages. Full coverage is still unproven.',
        'memory_query': 'PMI',
        'memory_application': 'I194-H02 remained source/history pending for missing first-release components; A196-05 headline PMI is closed exact design. Orders/inventory history requires separate exact-definition review after data readiness.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Validate all63 monthly source pages and the actual old/new consumed column difference before designing any strategy.',
        'next_action': 'Extract headline, new orders and input inventory from each current-month release; compare narrative, table and original headline panel.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-04-01', 'end': '2026-06-30'},
        'expected': 'The original official page bodies may recover two missing inputs without external requests; availability is not strategy profitability.',
        'falsifier': 'Missing month, semantic/table conflict, timestamp mismatch or unverified source hash prevents complete source admission.',
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 134217728},
        'memory_application': 'Retain old H02 source-pending status historically, record exact new consumed fields, and do not treat current provider revision or later table rows as original release values.',
        'diagnostic_question': 'Do all63 original monthly NBS release pages contain consistent first-release orders and input-inventory values?',
        'diagnostic_code_ref': ref(__file__),
        'data_refs': [history_bundle, ref(SOURCE/'proof_index.json'), ref(SOURCE/'pmi_initial.parquet'),
                      ref(ORIGINAL/'documents.json'), ref(ORIGINAL/'source_contract.json')],
        'source_contract': {'months': ['2021-04', '2026-06'], 'required_months': 63,
            'fields': ['new_orders', 'raw_material_inventory'], 'new_market_calls': 0,
            'original_value_rule': 'Select current observation month from its own original release narrative and matching manufacturing table, never later retrospective rows.',
            'permission': 'Existing official public release bytes; ETF market inputs remain from the previously admitted <=8000-point bundle.',
            'forbidden': 'No candidate formula, target, return, power calculation or macro surprise interpretation.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-pmi-components', lease_seconds=900)['token']
    started = time.perf_counter()
    finished = False
    OUT.mkdir()
    try:
        old = pd.read_parquet(SOURCE/'pmi_initial.parquet').set_index('month')
        index = read_json(SOURCE/'proof_index.json')
        documents = {r['observation_month']: r for r in read_json(ORIGINAL/'documents.json')['rows']
                     if r['series_id'] == 'official_manufacturing_pmi'}
        expected = [str(x) for x in pd.period_range('2021-04', '2026-06', freq='M')]
        rows, proofs, errors = [], [], []
        (OUT/'raw').mkdir()
        for month in expected:
            try:
                r = next(x for x in index if 'official_manufacturing_pmi' in x['original'] and x['original'].endswith(month+'.html'))
                p = SOURCE/r['file']
                assert file_hash(p) == r['sha256'] == documents[month]['sha256']
                archived = store.resolve(r['sha256'])
                assert file_hash(archived) == r['sha256']
                dest = OUT/'raw'/f'{month}.html'
                shutil.copy2(archived, dest)
                row = extract(dest.read_text(encoding='utf-8'), month, old.loc[month])
                rows.append(row)
                proofs.append({'month': month, 'url': documents[month]['url'], 'original_sha256': r['sha256'],
                               'raw_file': str(dest.relative_to(OUT)), 'nas_verified': True})
            except (AssertionError, StopIteration, KeyError, ValueError) as exc:
                errors.append({'month': month, 'error': type(exc).__name__+': '+str(exc)})
        frame = pd.DataFrame(rows)
        frame.to_parquet(OUT/'pmi_components.parquet', index=False)
        ready = len(rows) == 63 and not errors and frame.month.tolist() == expected
        result = {'status': 'inconclusive' if ready else 'blocked_qualification',
            'source_ready_for_development': ready, 'required_months': 63, 'recovered_months': len(rows),
            'errors': errors, 'candidate_designed': False, 'candidate_returns': None,
            'new_market_calls': 0, 'reused_original_release_pages': len(proofs),
            'source_increment': 'No new raw document. Two previously unconsumed columns recovered from each verified original monthly release.',
            'old_columns': ['month', 'pmi', 'release_at', 'available_at'],
            'new_columns': list(frame.columns), 'old_panel_ref': ref(SOURCE/'pmi_initial.parquet'),
            'new_panel_ref': ref(OUT/'pmi_components.parquet'),
            'history_boundary': 'Old H02 was a source/history-pending draft, not a completed negative strategy. Macro headline-PMI and other PMI component mechanisms remain subject to exact history review.',
            'limitations': ['Official original-month publication pages retrieved later; archive hashes prove captured byte identity, not an independently timestamped collection made in2021.',
                'No new macro surprise, inventory-level or realized restocking series has been certified; these are seasonally adjusted diffusion indices.',
                'No ETF constituent exposure, full candidate evaluation, future confirmation or deployment execution qualification is implied.'],
            'next_action': 'Review exact old PMI component formulas and the original H02 draft; only then decide whether a distinct economic definition with ready ETF inputs is admissible.' if ready else 'Resolve only the recorded source extraction gaps before any economic design.'}
        write_json(OUT/'result.json', result)
        write_json(OUT/'source-proofs.json', proofs)
        write_json(OUT/'allocation-preservation.json', {'old': {'engineering':32,'research':16}, 'new':m['plan_allocation'], 'total':m['budget']['trials'], 'prior_state_preserved':True})
        shutil.copy2(__file__, OUT/Path(__file__).name)
        bundle = store.freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': f'Recovered{len(rows)}/63 original-month component pairs; source_ready={ready}.',
                'explanation': result['source_increment'],
                'memory_application': result['history_boundary'], 'failure_boundary': '; '.join(result['limitations']),
                'next_action': result['next_action']})
        finished = True
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive',
            'reason': 'Source-only recovery completed; economic significance has not been evaluated.',
            'failure_boundary': 'Original-month NBS source extraction only; no candidate qualification.',
            'reopen_condition': 'A specific unresolved input gap or independently reviewed economic definition, with original history and source difference retained.',
            'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-pmi-components-source.json', {'result': result, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        if not finished:
            ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
