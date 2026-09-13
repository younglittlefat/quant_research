"""Apply H65 exact evidence and bound the next household-survey source inquiry."""
from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_dividend_history import occurrences
from aer_household_demand_history import ROOT, OUT, BEFORE, ref

URLS = [
    {'role': 'early_quarter', 'url': 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901052.html', 'title': '2021年一季度居民收入和消费支出情况'},
    {'role': 'annual_boundary', 'url': 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901342.html', 'title': '2021年居民收入和消费支出情况'},
    {'role': 'latest_quarter_inside_market_window', 'url': 'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202604/t20260416_1963323.html', 'title': '2026年一季度居民收入和消费支出情况'},
    {'role': 'survey_method', 'url': 'https://www.stats.gov.cn/zs/tjws/zytjzbqs/jmrj/202501/t20250121_1958392.html', 'title': '居民人均可支配收入的基础数据来源'}]
NEXT = ('Register one bounded source-only inquiry of NBS household income and consumption survey originals, starting with the four observed URLs in H65: '
    '2021Q1,2021annual,2026Q1 andsurvey-methodpage. Verify actual national/urban/rural per-capita income, nominal/real growth, income sources, consumption categories, reporting/YTD periods, annual self-produced/self-consumed scope, own publication clocks and revision/sample definitions. '
    'These household survey quantities may support a distinct household-demand/cashflow question, but no A215 mechanism/formula/control/carrier is selected and no source input is yet admitted. '
    'Do not treat household borrowing or retail industry names as measured spending, ratios of aggregate means as microeconomic marginal propensity, or annual-minusYTD as a comparable quarter without source proof. '
    'The observed2026H1release lies after the current2026-06-30market tail; do not backdate it. Complete every required period/field/clock and full44carrier1222date actual Base preparation before any economic design. '
    'Preserve H02 orders/inventory,A200activitystop,H60I181/I158closures andR05/H03sourcegaps; do not copy aggregate PPI to rebrand oldprice-transmission failures. '
    'KeepA213fourpowerfailures,A214fixedcontrol10/12activitystop with0accounts/returns/power,all159plans/158attempts and135engineering/24researchcharges, allhistoricalexposure andmax2futureconfirmations each>=252unoccurredtradingdays. '
    'Any new source plan uses the same central ledger, bounded to actual existing time/request/storage resources; no empty ledger or permission upgrade. Noqualifiedreplacement.')


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    assert not (OUT/'history-application.json').exists()
    d = OUT/'source-recall'; assert d.exists()
    failure = read_json(OUT/'source-schema-inspection-failure.json')
    assert file_hash(OUT/'application-before-source-schema-fix.py') == failure['code_sha256']
    assert read_json(d/'plan.json') == read_json(d/'plan-before-source-schema-fix.json')
    evidence = []; total = 0
    history60 = read_json(ROOT/'reports/aer-price-transmission-review.json')
    sources = {'history60': history60['central_body']['history_ref']}
    for number, trial in [('source150', 'AER-CREDIT-TAIL-SOURCE-150'), ('source158', 'AER-EXTERNAL-INPUT-SOURCE-158'),
            ('A200', 'AER-SUPPLIER-DELIVERY-DEVELOPMENT-46'), ('A213', 'AER-HOUSEHOLD-MIX-DEVELOPMENT-151'), ('A214', 'AER-EXTERNAL-BUFFER-DEVELOPMENT-159')]:
        sources[number] = before['state']['trials'][trial]['outcome']['evidence_refs'][0]
    members = {k: read_json(s.resolve(v['sha256']))['files'] for k, v in sources.items()}
    selected = {'history60': ['history-application.json', 'existing-input-inventory/inventory.json'],
        'source150': ['input-qualification.json', 'field-validation.json', 'release_based_monthly_changes.parquet'],
        'source158': ['input-qualification.json', 'market-validation.json', 'original-quarter-input.parquet'],
        'A200': ['design.json', 'result.json'], 'A213': ['experiment.json', 'selection.json', 'result.json'],
        'A214': ['experiment.json', 'selection.json', 'result.json', 'target-activity.json']}
    assert read_json(d/'plan-v2.json')['selection'] == selected
    assert file_hash(OUT/'application-before-hit-classification-fix.py') == read_json(OUT/'continuous-classification-inspection-failure.json')['code_sha256']
    write_json(d/'plan-v3.json', {'source_refs': sources, 'selection': selected, 'max_bytes': 16*1024**2,
        'purpose': 'Resume completed NAS recall and classify full trial/direction memory fields; no new source or candidate.', 'driver_ref': ref(__file__)})
    for key, names in selected.items():
        for name in names:
            item = members[key][name]; raw = s.resolve(item['sha256']).read_bytes(); assert len(raw) == item['byte_size']
            total += len(raw); assert total <= 16*1024**2
            p = d/key/name; p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists(): assert p.read_bytes() == raw
            else: p.write_bytes(raw)
            assert file_hash(p) == item['sha256']
            evidence.append({'source_key': key, 'source_bundle': sources[key], 'member': name, 'ref': item, 'destination': p.relative_to(OUT).as_posix()})
    write_json(d/'copy-receipt.json', {'rows': evidence, 'members': len(evidence), 'bytes': total})
    import pandas as pd
    fields = {}
    for key, name in [('source150', 'release_based_monthly_changes.parquet'), ('source158', 'original-quarter-input.parquet')]:
        panel = pd.read_parquet(d/key/name); fields[key] = {'member': name, 'columns': list(panel.columns), 'rows': len(panel)}
    write_json(d/'panel-inventory.json', {'panels': fields,
        'scope': 'Existing six common household/enterprise loan flows and external BOP/IIP stocks are not household-survey disposable income or expenditure. This selected inventory does not prove every old source globally absent.',
        'new_household_survey_fields_admitted': False})
    exact = read_json(OUT/'exact-review.json'); assert exact['exact_documents'] == 3 and exact['raw_verified'] == 0 and len(exact['continuous']) == 36
    checks = []
    for record in read_json(OUT/'full-trial-occurrence-review.json')['rows']:
        trial = before['state']['trials'][record['trial_id']]; direction = before['state']['directions'][trial['direction_id']]
        for query, old_hits in record['hits'].items():
            hits = occurrences({'trial': trial, 'direction': direction}, query); assert hits == old_hits and hits
            assert all(x['path'].endswith('.memory_application') for x in hits)
            checks.append({'trial_id': record['trial_id'], 'query': query, 'occurrences': len(hits), 'classification': 'historical_memory_application_only'})
    write_json(OUT/'continuous-classification.json', {'rows': checks, 'unique_trials': 36, 'actual_new_economic_tests_for_queries': 0})
    old = read_json(OUT/'exact-000-metadata.json')['body']; h02 = old['items'][1]
    assert '订单' in json.dumps(h02, ensure_ascii=False) and '库存' in json.dumps(h02, ensure_ascii=False)
    retail = read_json(OUT/'exact-002-metadata.json')['body']
    assert retail['research_item_id'] == 'P0-03-GAP' and retail['quant_method']['diagnostic_exemption_reason'].startswith('coverage audit only')
    write_json(OUT/'legacy-classification.json', {'H02': h02, 'retail_run': retail['run_dir'], 'retail_item': retail['research_item_id'],
        'retail_actual_objective': retail['objective'], 'retail_conclusion': retail['conclusion'],
        'retail_keyword_locations': exact['documents'][2]['occurrences'], 'retail_is_household_demand_strategy': False,
        'metadata_reference_count': 3, 'unique_run_name_hash_identities': 3, 'unique_original_hashes': 2, 'registered_originals': 0})
    a200 = read_json(d/'A200/result.json'); a213 = read_json(d/'A213/result.json'); a214 = read_json(d/'A214/result.json')
    assert a200['stop_stage'] == 'target_activity' and a200['development_accounts'] == 0
    assert a213['development_accounts'] == 6 and len(a213['gates']) == 4 and all(not v['passed'] for v in a213['gates'].values())
    assert a214['stop_stage'] == 'target_activity' and a214['target_activity']['fixed_bank']['interventions'] == 10 and a214['development_accounts'] == 0
    write_json(OUT/'web-discovery.json', {'observed_urls_for_source_only_followup': URLS,
        'search_queries': ['site:stats.gov.cn 2021年一季度 居民收入和消费支出情况', 'site:stats.gov.cn 2026年上半年 居民收入和消费支出情况',
            'site:stats.gov.cn 居民人均可支配收入 消费支出 住户收支与生活状况调查 口径', 'site:stats.gov.cn 2026年一季度 居民收入和消费支出情况'],
        'other_observed_urls': ['https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901160.html',
            'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901246.html', 'https://www.stats.gov.cn/sj/zxfb/202601/t20260119_1962321.html',
            'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202607/t20260715_1964129.html'],
        'scope': 'Web search discovery only, not the formal raw HTTP capture, vintage qualification or consumed input. Four search queries, zero formal source GETs or new source trials in this history step.',
        'observed_definition_warning': 'The2021annual original search text states quarterly data exclude household self-produced/self-consumed income and consumption, whereas annual data include them. Actual originals across all periods must be read before deriving quarters or asserting comparable basis.',
        'income_boundary': 'Official overview describes disposable income as resources for final consumption and saving and includes cash/in-kind. Survey totals, retail transactions, loan flows and ETF-constituent profits are different populations; no marginal propensity or causal income shock is identified.',
        'future_tail_boundary': 'Observed2026H1 publication is2026-07-15, after current market tail2026-06-30; it cannot become a pre-July feature.',
        'source_ready_for_development': False, 'A215_selected': False})
    queries = [r for name in ['search-summary.json', 'supplement-search-summary.json'] for r in read_json(OUT/name)['queries']]
    assert len(queries) == 12 and not any(r['truncated'] for r in queries) and all(len(r['external_scan']['skipped_documents']) == 10 for r in queries)
    app = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE,
        'queries': [{k:v for k,v in r.items() if k != 'external_scan'} for r in queries],
        'exact_metadata_reads': 3, 'unique_original_hashes': 2, 'registered_originals': 0, 'continuous_trials': 36,
        'continuous_trial_query_matches': len(checks), 'external_missing_documents_per_query': 10,
        'finding': 'No exact household survey income/spending strategy appears in this bounded recall. Retail is an industry-mapping coverage diagnostic; industrial profit is H02 PMI orders/inventory; all36continuoushits are inherited lesson prose. Official income/expenditure originals are observed with a material annual/quarterly self-consumption definition boundary. Proceed only to bounded source qualification, not A215 design.',
        'memory_application': 'Twelve untruncated central searches andthree exactMySQL metadata references preserve two unregistered original hashes. The retailP0-03-GAP document is industrycoverage,not spending. I194-H02 remains orders/inventory; actual source42/45 andA200activitystop replace outdated source-pending assumptions. Thirty-six continuous matches occur only in historicalmemory_application fields oftrials,directions,reflections andinheritedlessons; none is a newlyidentified household-survey economic experiment. H60closed I181price-spreads/I158operating-leverage andR05/H03first-visible product-cost gaps remain; directhousehold income/expenditure mustnotbe a renamed PPI/credit orbank-buffer proxy. A213fourpowerfailures andA214fixedcontrol10/12targetstopremain. Household-survey source values,timing,YTD/annualscope andallactualBase dependencies mustbe completebeforea formula. Webdiscovery isnot sourceadmission; no globalnovelty claim.',
        'source_recall_members': len(evidence), 'source_recall_bytes': total, 'A213_power_failures_preserved': 4, 'A214_stop_preserved': 'fixedcontrol10/12targetactivity;0accounts/returns/power',
        'new_plans': 0, 'new_attempts': 0, 'new_accounts': 0, 'new_formal_source_GETs': 0, 'web_discovery_queries': 4,
        'candidate_designed': False, 'A215_selected': False, 'candidate_full_return': None, 'source_ready_for_development': False, 'deployment_qualified': False,
        'failures_preserved': ['manual H60reportreadbackKeyError', 'terminalMySQLWinError10048 on firstexactread;reconnectedunchanged andreadonlylookupcompleted', 'A200oldsourcehasdesign.jsonratherthanexperiment.json;oldplan/driverandpartialcopiespreserved', 'initialhitclassificationassumedonlydirectionlessons;actualtrial/direction/reflectionmemory_applicationcontextsalsoreadandpreserved'],
        'limits': ['Twelve bounded terms cannot prove exhaustive history or global novelty.', 'Three metadata identities sharetwo rawhashes,neitherregistered;10externalscopegapsremain.',
            'Quarterlyandannual household self-consumption scope may differ; no subtraction/aliasing admitted.', 'No household-survey fields, complete history, strictvintage or actualnewinputpreparation yet.',
            'Latest external IIP or householdloan sources do not qualify consumer survey income, spending, marginal propensity or ETFprofit transmission.'],
        'next_action': NEXT, 'temporary_cleanup': 'No temporary test directory created. Formal history/source evidence and four failures retained.'}
    write_json(OUT/'history-application.json', app); (OUT/'application-driver.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    print(json.dumps({k:v for k,v in app.items() if k not in ['queries','memory_application','next_action','limits']},ensure_ascii=False),flush=True)


if __name__ == '__main__': main()
