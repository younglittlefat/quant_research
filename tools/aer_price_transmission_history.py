"""Recall producer/input-price and margin mechanisms before any new formula."""
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
import aer_energy_demand_history as helper

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v60'
PREP = ROOT/'artifacts/aer-history-v60-preparation'
BEFORE = '793ebe2b6eb29fccac9007e8dadd8aec42248d84fccb54c6286e376a269ddb14'
PARENT = 'bed1d5ab2d58e7750d25f674a40a975fdb7fed67'
QUERIES = ['购进价格', '出厂价格', '购销价差', '价格传导', '工业利润', 'input cost',
           'producer price', 'pass-through', 'PPI', '经营杠杆']


def ref(path): return {'path': str(path), 'sha256': file_hash(path)}


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not OUT.exists() and not PREP.exists()
    prior = read_json(ROOT/'reports/aer-rebalance-friction-review.json')
    assert prior['ledger_sha256'] == BEFORE
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'git_parent': PARENT,
        'prior_history59_ref': prior['central_body']['history_ref'],
        'purpose': 'Fresh exact recall of industrial output/input price transmission, producer prices and margins before deciding whether new source qualification is justified. No A214 economic formula, target or candidate return.',
        'limits': 'Existing energy output, PMI, credit or market inputs do not qualify PPI/purchase price levels, matched sector input weights, actual firm margins, first-vintage publication clocks or delivery. Retain I158 operating-leverage and H03 input-cost source failures; no proxy substitution or nearby retune.',
        'previous_goal_turn': 'Progress: history59 changed authoritative next action; actual Base fee components and old exact cost mechanisms audited,128reference/98object readbacks,Gitbed1d5a and fresh-process post accepted. No live process.',
        'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__)})
    for p in [Path(__file__), Path(helper.__file__), ROOT/'tools/aer_dividend_history.py']:
        shutil.copyfile(p, PREP/p.name)
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', h)
    rows = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(p.stdout); (OUT/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode})
        assert p.returncode == 0
        body = json.loads(p.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        rows.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    write_json(OUT/'search-summary.json', {'queries': rows, 'central_unchanged': True, 'candidate_designed': False})
    assert l.status() == before


def exact():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status() == read_json(OUT/'lane-before.json')
    assert not (OUT/'exact-review.json').exists()
    specs = {(m['run_id'], e['logical_name'], e['sha256']) for p in OUT.glob('*-search.json')
             for m in read_json(p)['result']['legacy']['matches'] for e in m['evidence']}
    assert len(specs) == 102
    write_json(OUT/'exact-bound-extension.json', {'original_preparation_ref': read_json(OUT/'preparation-ref.json'),
        'old_max_exact_documents': 100, 'observed_exact_document_references': 102, 'new_max_exact_documents': 128,
        'raw_byte_limit_unchanged': 64*1024**2, 'ledger_unchanged_sha256': BEFORE,
        'reason': 'Observed ten-search union contains102 references, including aliases and substring PPI hits; preserve and inspect all returned evidence. Administrative metadata/NAS recall only, no research/source plan or budget reset.',
        'truncation': 'PPI query reached50 legacy and50 continuous hits and legacy is explicitly truncated. Exact returned-hit review cannot restore omitted hits or certify complete coverage.'})
    shutil.copyfile(helper.__file__, OUT/'exact-helper.py')
    helper.OUT = OUT; helper.PREP = PREP; helper.BEFORE = BEFORE; helper.PARENT = PARENT; helper.QUERIES = QUERIES
    helper.exact(max_documents=128)
    write_json(OUT/'exact-driver.json', {'driver_ref': ref(__file__), 'helper_ref': ref(helper.__file__),
        'recorded_overrides': {'OUT': str(OUT), 'PREP': str(PREP), 'BEFORE': BEFORE, 'PARENT': PARENT, 'QUERIES': QUERIES}})


def inventory():
    import pandas as pd
    from aer_pmi_components_source import Page
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    d = OUT/'existing-input-inventory'; assert not d.exists(); d.mkdir()
    names = ['AER-PMI-COMPONENTS-SOURCE-42', 'AER-PMI-DELIVERY-SOURCE-43', 'AER-PMI-RELEASE-VINTAGES-REPAIR-45']
    manifests = {}; source_refs = {}; panels = []; evidence = []
    terms = ['购进价格指数', '出厂价格指数', '工业生产者', '投入品价格指数', '销售价格指数']
    for name in names:
        trial = before['state']['trials'][name]; source = trial['outcome']['evidence_refs'][0]
        source_refs[name] = source; manifests[name] = read_json(s.resolve(source['sha256']))['files']
    raw_members = {n: o for n, o in manifests[names[0]].items() if n.startswith('raw/') and n.endswith('.html')}
    assert len(raw_members) == 63
    write_json(d/'plan.json', {'source_refs': source_refs, 'existing_monthly_originals': 63, 'max_original_bytes': 64*1024**2,
        'terms': terms, 'purpose': 'Read actual existing panel columns and original manufacturing sections for field availability only. No new economic field extraction, source qualification, candidate or provider request.',
        'driver_ref': ref(__file__), 'parser_ref': ref(ROOT/'tools/aer_pmi_components_source.py')})
    for name in names:
        finding = before['state']['trials'][name]['outcome']['finding']; obj = finding['new_panel_ref']
        matches = [n for n, r in manifests[name].items() if r['sha256'] == obj['sha256']]
        assert len(matches) == 1
        p = d/(name+'.parquet'); p.write_bytes(s.resolve(obj['sha256']).read_bytes()); assert file_hash(p) == obj['sha256']
        frame = pd.read_parquet(p)
        panels.append({'trial_id': name, 'member': matches[0], 'ref': obj, 'columns': list(frame.columns), 'rows': len(frame),
                       'source_limitations': finding.get('limitations'), 'new_price_fields_admitted': False})
    total = 0
    for name, obj in raw_members.items():
        p = s.resolve(obj['sha256']); assert file_hash(p) == obj['sha256'] and p.stat().st_size == obj['byte_size']
        total += p.stat().st_size; assert total <= 64*1024**2
        raw = p.read_text(encoding='utf-8-sig'); page = Page(); page.feed(raw)
        text = re.sub(r'\s+', '', ''.join(page.text))
        sections = re.findall(r'一、中国制造业采购经理指数运行情况(.*?)(?=二、|$)', text); assert sections
        manufacturing = '\n'.join(sections)
        hit = {term: {'whole_page_count': text.count(term), 'manufacturing_count': manufacturing.count(term),
            'contexts': [text[max(0, m.start()-90):m.end()+130] for m in list(re.finditer(re.escape(term), text))[:2]]} for term in terms}
        evidence.append({'member': name, 'ref': obj, 'manufacturing_sections': len(sections), 'hits': hit})
    write_json(d/'inventory.json', {'panels': panels, 'original_pages': evidence, 'verified_original_bytes': total,
        'months_with_manufacturing_hits': {term: sum(r['hits'][term]['manufacturing_count'] > 0 for r in evidence) for term in terms},
        'months_with_whole_page_hits': {term: sum(r['hits'][term]['whole_page_count'] > 0 for r in evidence) for term in terms},
        'limits': 'Exact term presence is only an inventory. Nonmanufacturing input/selling prices are not manufacturing PPI. Narrative absence does not prove all synonyms or other original publications absent. New matched price fields and their full clocked history remain unqualified.',
        'candidate_designed': False, 'new_accounts': 0, 'new_provider_requests': 0})
    (d/'inventory-driver.py').write_bytes(Path(__file__).read_bytes()); assert l.status() == before
    result = read_json(d/'inventory.json')
    print(json.dumps({k: result[k] for k in ['panels', 'verified_original_bytes', 'months_with_manufacturing_hits', 'months_with_whole_page_hits']}, ensure_ascii=False))


def aliases():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before
    d = OUT/'precise-aliases'; prep = OUT/'precise-aliases-preparation'; assert not d.exists() and not prep.exists()
    queries = ['macro_cn_ppi', 'ppi_', 'input-output', 'I158-B04']
    d.mkdir(); prep.mkdir()
    write_json(prep/'plan.json', {'queries': queries, 'limit_per_query': 50, 'max_exact_documents': 100,
        'max_exact_raw_bytes': 64*1024**2, 'before_sha256': BEFORE, 'driver_ref': ref(__file__),
        'purpose': 'Resolve observed short-PPI substring noise and truncation using actual I181 dependency id, PPI field prefix, directed input-output identity and prior I158 item. Preserve original truncation; no claim that aliases restore all omitted matches.',
        'new_provider_requests': 0, 'candidate_designed': False})
    shutil.copyfile(__file__, prep/Path(__file__).name)
    write_json(d/'preparation-ref.json', s.freeze_tree(prep)); write_json(d/'lane-before.json', before)
    rows = []
    for i, query in enumerate(queries):
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        start = datetime.now(timezone.utc).isoformat(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (d/f'{i:02}-stdout.txt').write_bytes(p.stdout); (d/f'{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(d/f'{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': start,
            'finished_at': datetime.now(timezone.utc).isoformat(), 'returncode': p.returncode})
        assert p.returncode == 0
        body = json.loads(p.stdout.decode('utf-8-sig')); assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(d/f'{i:02}-search.json', {'query': query, 'result': body})
        row = {'query': query, 'legacy_matches': len(body['legacy']['matches']), 'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'], 'external_scan': body['legacy']['external_scan']}
        rows.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
        assert l.status() == before
    write_json(d/'search-summary.json', {'queries': rows, 'central_unchanged': True, 'candidate_designed': False})
    helper.OUT = d; helper.PREP = prep; helper.BEFORE = BEFORE; helper.PARENT = PARENT; helper.QUERIES = queries
    helper.exact()


if __name__ == '__main__': {'collect': collect, 'exact': exact, 'inventory': inventory, 'aliases': aliases}[sys.argv[1]]()
