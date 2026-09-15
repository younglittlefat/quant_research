"""Read existing SAFE catalog routes and exact A203 boundaries, without requests."""
from pathlib import Path
from urllib.parse import urljoin
import json

from aer_external_balance_history import ROOT, OUT, BEFORE, ref
from aer_treasury_calendar_source import Links
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    d = OUT/'source-inventory'; assert not d.exists(); d.mkdir()
    state = before['state']; keys = ['AER-GOLD-RESERVE-SOURCE-68', 'AER-FOREIGN-CURRENCY-REOPEN-53', 'AER-FX-QUANTITY-DEVELOPMENT-54']
    sources = {k: state['trials'][k]['outcome']['evidence_refs'][0] for k in keys}
    write_json(d/'plan.json', {'source_refs': sources, 'max_member_bytes': 16*1024**2, 'driver_ref': ref(__file__),
        'purpose': 'Read observed old official catalog links, exact FX quantity schema and A203 original outcome before choosing source acquisition. No new formula, fields, accounts or network calls.'})
    objects = []; size = 0
    def copy(k, name):
        nonlocal size
        m = read_json(s.resolve(sources[k]['sha256']))['files']; obj = m[name]
        p = d/k/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(s.resolve(obj['sha256']).read_bytes())
        assert file_hash(p) == obj['sha256'] and p.stat().st_size == obj['byte_size']
        size += p.stat().st_size; assert size <= 16*1024**2
        objects.append({'source_trial': k, 'member': name, 'ref': obj, 'destination': p.relative_to(OUT).as_posix()}); return p
    receipt = read_json(copy(keys[0], 'capture-receipt.json'))
    wanted = ['中国国际收支平衡表', '中国国际投资头寸表', '中国对外证券投资资产', '银行结售汇', '银行代客涉外收付款']
    routes = []
    for entry in receipt['sources']:
        if entry['kind'] not in ['table_catalog', 'wrapper_catalog']: continue
        p = copy(keys[0], entry['file']); assert file_hash(p) == entry['sha256']
        raw = p.read_text(encoding=entry['encoding']); parser = Links(); parser.feed(raw)
        # The old receipt preserves parser-discovered links; verify href/text against actual bytes.
        for link in entry['links']:
            title = ' '.join(link['text'].split())
            if title in wanted:
                assert link['href'] in raw and title in raw
                routes.append({'title': title, 'url': urljoin(entry['url'], link['href']),
                               'parent': entry['url'], 'parent_sha256': entry['sha256'], 'href': link['href']})
    assert set(r['title'] for r in routes) == set(wanted)
    fx_result = read_json(copy(keys[1], 'result.json')); copy(keys[1], 'release_based_fx_quantities.parquet')
    result = read_json(copy(keys[2], 'result.json')); copy(keys[2], 'development-review.json')
    trial = state['trials'][keys[2]]; assert result == trial['outcome']['finding']
    assert result['status'] == 'insufficient_effective_sample' and result['candidate_full_return'] is None
    assert len(result['gates']) == 4 and all(not r['passed'] for r in result['gates'].values())
    write_json(d/'A203-exact.json', {'trial': trial, 'source53_result': fx_result,
        'application': 'Published bank FX loan/deposit quantities are not bank conversions, international capital flows or investment income. Preserve four power failures and exact mechanism; no renaming, sign/window/geography retune.'})
    write_json(d/'inventory.json', {'sources': sources, 'members': objects, 'copied_bytes': size, 'observed_routes': routes,
        'unique_routes': sorted({r['url'] for r in routes}), 'source_ready_for_new_design': False,
        'limits': 'Catalog href presence certifies a bounded acquisition route, not present accessibility, data completeness, economic identity, monthly first-visible clocks or Tushare permission. Old SAFE annual attachment update conflicts remain relevant.',
        'new_provider_requests': 0, 'new_accounts': 0, 'candidate_designed': False})
    (d/'inventory-driver.py').write_bytes(Path(__file__).read_bytes()); assert l.status() == before
    print(json.dumps({'routes': routes, 'copied_members': len(objects), 'copied_bytes': size}, ensure_ascii=False))


if __name__ == '__main__': main()
