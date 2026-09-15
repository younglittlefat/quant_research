"""Keep company-income recall separate and restore observed official source routes."""
from pathlib import Path
import json
from aer_external_income_history import ROOT, OUT, BEFORE, ref
from aer_treasury_calendar_source import Links
from urllib.parse import urljoin
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    searches = read_json(OUT/'search-summary.json')['queries']; exact = read_json(OUT/'exact-review.json')
    assert len(searches) == 8 and all(not r['truncated'] for r in searches) and len(exact['documents']) == 1 and not exact['continuous'] and exact['raw_verified'] == 0
    doc = read_json(OUT/'exact-000-metadata.json'); b = doc['body']
    assert doc['run_id'] == '20260527_adaptive_etf_rotation_forecast_diffusion_source_gate'
    assert b['conclusion']['verdict'] == 'forecast_diffusion_source_gate_ready_for_smoke'
    assert len(exact['documents'][0]['occurrences']['投资收益']) == 6
    refs = {'history61': {'sha256': 'c15b7589b528c4a41e9500439090463de35ed5a216a46d0a010f8d5982a7830f'},
        'history62': read_json(ROOT/'reports/aer-conversion-history-review.json')['central_body']['history_ref'],
        'source154': before['state']['trials']['AER-SAFE-HISTORY-SOURCE-154']['outcome']['evidence_refs'][0]}
    manifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in refs.items()}; proofs = []
    def restore(label, name):
        obj = manifests[label][name]; dest = OUT/'source-recall'/label/name; dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(s.resolve(obj['sha256']).read_bytes()); assert file_hash(dest) == obj['sha256']
        proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()}); return dest
    oldapp = read_json(restore('history61', 'history-application.json'))
    previous = read_json(restore('history62', 'history-application.json'))
    routes = [r for r in oldapp['source_inventory']['observed_routes'] if r['parent'] == 'https://www.safe.gov.cn/safe/gfcbzc/'
        and r['url'] in ['https://www.safe.gov.cn/safe/zggjszphb/index.html', 'https://www.safe.gov.cn/safe/zggjtztcb/index.html']]
    assert len(routes) == 2
    parent = restore('history61', 'source-inventory/AER-GOLD-RESERVE-SOURCE-68/raw/000.html')
    parser = Links(); parser.feed(parent.read_text(encoding='utf-8'))
    route_proofs = []
    for route in routes:
        assert route['parent_sha256'] == file_hash(parent) and route['url'] in {urljoin(route['parent'], r['href']) for r in parser.links}
        route_proofs.append({**route, 'parent_ref': ref(parent)})
    oldurls = set()
    for name in ['network-calls.json', 'inputs/source153/network-calls.json', 'inputs/source153/inputs/source152/network-calls.json']:
        path = restore('source154', name)
        oldurls.update(c['url'] for c in read_json(path)['calls'] if c.get('url') and c.get('status') == 200)
    assert not set(r['url'] for r in routes) & oldurls
    write_json(OUT/'source-recall-proofs.json', {'source_refs': refs, 'references': proofs})
    memory = ('Eight fresh central searches returned one exact unregistered-original reference with authoritative MySQL body. '
        'Its six investment-income occurrences are issuer earnings-forecast accounting explanations, not national external investment-income or IIP mechanisms; preserve that dated source gate and its subsequent history. '
        'H62 exact R08 remains watch_data/unconfirmed and A203fourpowerfailures remain; mismatched bank own/client/RMB/nonresident/cash populations cannot measure settlement propensity or base-money creation. '
        'H61 observed actual SAFE BOP/IIP catalog hrefs, which support source inspection only. Income, transactions, stocks and valuations must remain distinct; no original-vintage or economic qualification yet. '
        'Eight bounded searches still have10 external missing documents; no global novelty or exhaustive history claim.')
    app = {'queries': [{k: r[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for r in searches],
        'exact_legacy_documents': 1, 'registered_legacy_originals': 0, 'continuous_trial_hits': 0,
        'old_company_income_scope': {'objective': b['objective'], 'conclusion': b['conclusion'],
            'occurrence_paths': [v['path'] for v in exact['documents'][0]['occurrences']['投资收益']]},
        'history62_ref': refs['history62'], 'history62_limits': previous['limits'],
        'source_routes': [r['url'] for r in routes], 'route_proofs': route_proofs, 'previous_successful_SAFE_urls': sorted(oldurls),
        'memory_application': memory, 'candidate_designed': False, 'source_ready_for_new_design': False,
        'new_provider_requests': 0, 'next_action': 'Bounded actual BOP/IIP catalog/table/version inventory, using only observed links; no formula until complete actual field/clock and Base input qualification.'}
    write_json(OUT/'history-application.json', app); (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before; bundle = s.freeze_tree(OUT)
    print(json.dumps({'history_ref': bundle, 'exact_legacy_documents': 1, 'route_proofs': route_proofs, 'old_successful_urls': len(oldurls)}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
