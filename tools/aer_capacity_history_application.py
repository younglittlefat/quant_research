"""Apply H67 exact definitions and observed official source routes, without design."""
import csv
import io
import json
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_history import ROOT, OUT, BEFORE, QUERIES, ref

URLS = [
    {'role': '2021Q1', 'url': 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901053.html'},
    {'role': '2021Q4', 'url': 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901343.html'},
    {'role': '2023Q4', 'url': 'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202401/t20240117_1946625.html'},
    {'role': '2026Q2', 'url': 'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202607/t20260715_1964130.html'},
    {'role': 'method', 'url': 'https://www.stats.gov.cn/zs/tjws/tjzb/202301/t20230101_1903791.html'},
]
MEMORY = ('H67 eight fresh central searches, twelve exact metadata references/eight unique hashes, one raw CSV verified and seven unique originals unregistered. '
    'All 165 current trials searched without matches; no global novelty proof and ten external gaps remain per query. '
    'I158-B02 is revenue/average-PPE turnover acceleration, diagnostic-only with return-for-risk, development/bootstrap/rolling failures; '
    'I158-B03 is revenue-growth/gross-margin confirmation, closed with negative payoff and validation failures. Four stages retain the exact formulas and 500000 yuan Base. '
    'Iter04 B02 capacity is 100m yuan turnover relative to lagged ETF traded amount, only nonprimary-cost improvement; B01 open-impact weak breadth and B03 NAV-premium smoke remain separate unresolved histories. '
    'NBS surveyed industrial production capacity is a different measured quantity, but changing data alone does not prove a new economic mechanism or repair I158. '
    'A200 supplier delivery, A212 hydro/thermal and A215 household-budget stops remain. Option source34 curve-coverage and cost/depth boundaries remain. '
    'No cross-cohort ranking, old-period OOS relabeling, sign/control/threshold retuning, or source/strategy qualification from web discovery.')
NEXT = (MEMORY+' Five observed official pages support one separately registered bounded source-only inspection: 2021Q1, 2021Q4, 2023Q4, 2026Q2 and the statistical method page. '
    'Check original percentage/percentage-point fields, quarterly versus YTD columns, value-based self-reported utilization and aggregation, survey scope wording and sample changes, '
    'unadjusted seasonality, sector noncomparability and own publication/version clocks. Latest actual Base is 2021-07-01 through 2026-07-16: the July 15 2026Q2 release is in scope. '
    'Do not substitute the English July 16 clock or URL migration date. The method page URL says 2023 but visible publication says 2025-03-20. '
    'Web text is discovery only: formally archive raw originals, establish complete required history and full 44-carrier Base readiness before any A216 hypothesis/formula. '
    'A future economic proposal must explain its transmission and exact distinction from I158 rather than rename a turnover proxy. '
    'No A216 design, targets, accounts or returns yet. Add any bounded source plan/attempt on the same ledger with old charges and thresholds preserved. '
    'At most two future confirmations, each at least 252 unoccurred trading days; no qualified replacement.')


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status()
    assert before == read_json(OUT/'lane-before.json') and before['sha256'] == BEFORE and not (OUT/'history-application.json').exists()
    exact = read_json(OUT/'exact-review.json'); full = read_json(OUT/'full-continuous-recall.json')
    assert exact['exact_documents'] == 12 and exact['raw_verified'] == 1 and not full['rows'] and full['all_trials_scanned'] == 165
    contracts = []
    for i in [0, 3, 5, 7]:
        meta = read_json(OUT/f'exact-{i:03}-metadata.json'); b = meta['body']
        selected = [r for r in b['items'] if r['item_id'] in ['I158-B02', 'I158-B03']]; assert len(selected) == 2
        contracts.append({'index': i, 'stage': b['stage'], 'sha256': meta['sha256'], 'items': selected})
    for c in contracts[1:]: assert c['items'] == contracts[0]['items']
    cards = list(csv.DictReader(io.StringIO((OUT/'exact-002-original.bin').read_text(encoding='utf-8-sig'))))
    selected_cards = [r for r in cards if r['item_id'] in ['I158-B02', 'I158-B03']]; assert len(selected_cards) == 2
    assert all(r['machine_gate_label'] == 'closed_failed_frozen_replacement_gates' and r['budget_action'] == 'close' for r in selected_cards)
    selected = contracts[0]['items']; assert selected[0]['formula'] == 's=R(dy(REV/AvgPPE)); gate dy(PPE_turn)>0'
    assert selected[1]['formula'] == 's=.5R(gREV)+.5R(dy(1-COST/REV)); gate gREV>0 and dGM>0'
    assert all(r['initial_capital_cny'] == 500000. for r in selected) and not selected[0]['promotion_rankable']
    micro = []
    for i in [9, 10, 11]:
        meta = read_json(OUT/f'exact-{i:03}-metadata.json'); b = meta['body']
        keys = ['method_id', 'purpose', 'conclusion', 'research_context', 'comparison_policy', 'params', 'primary_5bps_scenario']
        micro.append({'index': i, 'sha256': meta['sha256'], 'definition': {k: b.get(k) for k in keys}})
    b02 = micro[-1]['definition']; assert b02['params']['account_notional_rmb'] == 1e8 and b02['params']['amount_unit_rmb'] == 1000
    assert b02['conclusion']['verdict'] == 'etf_capacity_utilization_only_nonprimary_cost_candidate'
    assert b02['primary_5bps_scenario']['same_risk_candidate_count'] == 0
    write_json(OUT/'legacy-application.json', {'contracts': contracts, 'cards': selected_cards, 'microstructure': micro,
        'capacity_is_not_trading_capacity': True, 'direct_survey_is_not_PPE_turnover': True,
        'new_economic_mechanism_proven': False, 'cross_cohort_ranking_permitted': False})
    rows = []
    for label, tid, names in [
        ('Source34', 'AER-EVIDENCE-FEASIBILITY-34', ['result.json', 'power-envelope.json']),
        ('Source164', 'AER-HOUSEHOLD-INPUT-RECOVERY-164', ['market-validation.json', 'input-qualification.json']),
        ('A200', 'AER-SUPPLIER-DELIVERY-DEVELOPMENT-46', ['design.json', 'result.json']),
        ('A212', 'AER-HYDRO-THERMAL-DEVELOPMENT-149', ['experiment.json', 'result.json']),
        ('A215', 'AER-HOUSEHOLD-BUDGET-DEVELOPMENT-165', ['experiment.json', 'result.json', 'development-review.json']),
    ]:
        bundle = before['state']['trials'][tid]['outcome']['evidence_refs'][0]; m = read_json(s.resolve(bundle['sha256']))['files']
        for name in names:
            obj = m[name]; data = s.resolve(obj['sha256']).read_bytes(); assert len(data) == obj['byte_size']
            p = OUT/'source-recall'/label/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); assert file_hash(p) == obj['sha256']
            rows.append({'trial_id': tid, 'source_bundle': bundle, 'member': name, 'ref': obj, 'destination': p.relative_to(OUT).as_posix()})
    write_json(OUT/'source-recall/copy-receipt.json', {'rows': rows, 'members': len(rows), 'bytes': sum(r['ref']['byte_size'] for r in rows)})
    text = '\n'.join(p.read_text(encoding='utf-8') for p in OUT.glob('web-*.json'))
    for page in URLS: assert page['url'] in text
    write_json(OUT/'web-discovery.json', {'search_queries': ['2021 一季度 全国工业产能利用率 国家统计局', '2026 二季度 全国工业产能利用率 国家统计局',
        '工业产能利用率 实际产出 生产能力 正常运转 统计 调查', '"2026年二季度全国规模以上工业产能利用率为73.0%"',
        '"2021年四季度" "产能利用率为77.4%"', '"产能利用率" "规模以上" "2024年四季度"'],
        'observed_urls_for_source_only_followup': URLS, 'discovery_only': True, 'source_ready_for_development': False,
        'method_limits': ['value-based respondent utilization, not physical installed output', 'quarterly unadjusted seasonality',
            'industry levels not directly comparable', '2021 sample about 90000 versus later about 110000',
            'later titles explicitly above-designated-size; earlier wording alone does not establish scope break or continuity',
            'quarter, YTD and annual fields must remain distinct', 'own Chinese, English, URL and capture clocks remain separate'],
        'not_a_source_byte_capture': True})
    write_json(OUT/'manual-inspection-notes.json', {'CSV_inspection_error': 'First read-only terminal command passed a CSV text string directly to DictReader, which iterated characters and displayed column i; it selected no rows. Corrected with io.StringIO and reread both full selected rows. No artifacts, source or ledger changed in the mistaken read.',
        'terminal_truncation': 'Combined document output exceeded display budget. Re-read selected semantic keys and both CSV rows; complete exact metadata/originals retained.',
        'temporary_cleanup': 'No browser or temporary directory created; all outputs are formal history evidence.'})
    app = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE, 'queries': read_json(OUT/'search-summary.json')['queries'],
        'exact_documents': 12, 'unique_document_hashes': len({d['sha256'] for d in exact['documents']}), 'raw_verified': 1,
        'unregistered_original_references': 11, 'unregistered_unique_originals': len({d['sha256'] for d in exact['documents'] if not d['raw_verified']}),
        'full_current_trials_scanned': 165, 'continuous_matches': 0, 'external_missing_documents_per_query': 10,
        'source_recall_members': len(rows), 'source_recall_bytes': sum(r['ref']['byte_size'] for r in rows),
        'finding': 'Exact recall separates I158 accounting-productivity/price-setting failures and iter04 ETF trading-capacity filters from surveyed industrial capacity. Five observed official pages justify bounded original-field/method inspection, not new strategy or input qualification.',
        'memory_application': MEMORY, 'source_ready_for_development': False, 'candidate_designed': False, 'new_plans': 0, 'new_attempts': 0,
        'new_accounts': 0, 'new_formal_source_GETs': 0, 'candidate_full_return': None, 'deployment_qualified': False, 'next_action': NEXT}
    assert app['unique_document_hashes'] == 8 and app['unregistered_unique_originals'] == 7
    write_json(OUT/'history-application.json', app); (OUT/'application-driver.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    print(json.dumps({k: v for k, v in app.items() if k not in ['queries', 'memory_application', 'next_action']}, ensure_ascii=False), flush=True)


if __name__ == '__main__': run()
