"""Apply exact FX history and actual source populations without forcing a new rule."""
from pathlib import Path
import csv
import io
import json
import re
from aer_conversion_history import ROOT, OUT, BEFORE, ref
from aer_safe_monthly_verify import Visible
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

TERMS = ['为客户及其自身', '包括远期结售汇履约和期权行权数据', '不包括银行间外汇市场交易数据',
         '不包括现钞收付和银行自身涉外收付款', '包括外汇和人民币', '发生的境内收付款']
NEXT = ('Keep Source155 complete actual44carrier/1222day latest8field conditional input qualification and its zero-day captured-version view. '
        'Do not turn aggregate bank conversion/nonresident receipt ratios into measured client settlement propensity, '
        'pure capital/trade flows, bank fee margins or PBOC base-money creation; populations and missing components prevent those identities. '
        'A203 already tests RMB-exposure information from foreign-currency balance sheets; replacing its signal with net conversion '
        'or changing signs/carriers is not by itself a distinct economic mechanism or a justified power-failure reopening. '
        'R08 remains watch_data/historical_point_improvement_unconfirmed, not a qualified currency-timing winner. '
        'Next recall exact primary-investment-income/portfolio-asset-liability mechanisms in central storage, using H61 as context; '
        'then inspect the actually observed official SAFE balance-of-payments/international-investment-position catalogs '
        'for original component scope and publication-vintage feasibility in a bounded source plan before any formula. '
        'Only genuine new components with complete fields/clocks/fullBase dependencies may support A214. '
        'Do not recapture the completed67 monthly originals or weaken source, risk, fee, activity,80%power or future-confirmation gates. '
        'All history is exposed; max2 future confirmations each need >=252 unoccurred tradingdays. No qualified replacement.')


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    assert not (OUT/'history-application.json').exists()
    exact = read_json(OUT/'exact-review.json'); searches = read_json(OUT/'search-summary.json')['queries']
    assert len(searches) == 10 and all(not r['truncated'] for r in searches)
    assert len(exact['documents']) == 2 and exact['raw_verified'] == 1 and len(exact['continuous']) == 12
    metadata = read_json(OUT/'exact-000-metadata.json'); original = OUT/'exact-000-original.bin'
    assert file_hash(original) == metadata['sha256'] == 'd75901373e8e3ba3c8150799da778a3ed395d6a424e786f6e51ff5cf0a764f79'
    cards = list(csv.DictReader(io.StringIO(original.read_text(encoding='utf-8-sig'))))
    matched = [r for r in cards if r['item_id'] == 'R08']; assert len(matched) == 1; r08 = matched[0]
    assert r08['budget_action'] == 'watch_data' and r08['economic_label'] == 'historical_point_improvement_unconfirmed'
    assert 'USDCNH' in r08['hypothesis'] and float(r08['training_matched_analytic_validation_gap_pp']) < 0
    summary = read_json(OUT/'exact-001-metadata.json')['body']
    assert summary['conclusion']['verdict'] == 'local_external_state_sources_partially_ready'
    sources = {'source155': before['state']['trials']['AER-SAFE-INPUT-SOURCE-155']['outcome']['evidence_refs'][0],
        'A203': before['state']['trials']['AER-FX-QUANTITY-DEVELOPMENT-54']['outcome']['evidence_refs'][0],
        'history61': {'sha256': 'c15b7589b528c4a41e9500439090463de35ed5a216a46d0a010f8d5982a7830f'}}
    manifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in sources.items()}
    selections = {'source155': {n: manifests['source155'][n] for n in
        ['input-qualification.json', 'source-validation.json', 'daily-input-review.json',
         'inputs/source154/common-field-inventory.json', 'inputs/source154/full-monthly-inventory.json']},
        'A203': {n: manifests['A203'][n] for n in ['experiment.json', 'selection.json', 'result.json', 'development-review.json']},
        'history61': {n: manifests['history61'][n] for n in ['history-application.json', 'exact-review.json']}}
    inventory = read_json(s.resolve(selections['source155']['inputs/source154/full-monthly-inventory.json']['sha256']))['articles']
    raw_selection = {}
    for article in inventory:
        names = [n for n, o in manifests['source155'].items() if o['sha256'] == article['original_ref']['sha256']]
        assert names
        name = min(names, key=lambda n: (len(n), n)); raw_selection[name] = manifests['source155'][name]
    assert len(raw_selection) == 67; selections['source155'].update(raw_selection)
    proofs = []
    for label, selection in selections.items():
        for name, obj in selection.items():
            dest = OUT/'source-recall'/label/name; dest.parent.mkdir(parents=True, exist_ok=True)
            raw = s.resolve(obj['sha256']).read_bytes(); assert len(raw) == obj['byte_size']; dest.write_bytes(raw)
            assert file_hash(dest) == obj['sha256']
            proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()})
    assert sum(p['ref']['byte_size'] for p in proofs) < 16*1024**2
    raw_by_sha = {p['ref']['sha256']: OUT/p['destination'] for p in proofs if p['source'] == 'source155'}
    definition_proofs = []
    for article in inventory:
        original = raw_by_sha[article['original_ref']['sha256']]; reader = Visible(); reader.feed(original.read_text(encoding='utf-8'))
        visible = re.sub(r'\s+', '', ''.join(reader.parts))
        for term in TERMS: assert term in visible and term in article['definitions']
        definition_proofs.append({'month': article['month'], 'original_ref': ref(original),
            'definition_markers': {term: True for term in TERMS}, 'definition': article['definitions']})
    q = read_json(OUT/'source-recall/source155/input-qualification.json')
    assert q['source_ready_for_development'] and q['qualification_kind'] == 'conditional_retained_page_version_only'
    assert q['page_clock_usable_days'] == 1222 and q['captured_version_usable_days'] == 0 and not q['strict_historical_PIT_qualified']
    common = read_json(OUT/'source-recall/source155/inputs/source154/common-field-inventory.json')
    assert common['direct_common_fields'] == 8 and common['printed_common_values'] == 536
    a203 = read_json(OUT/'source-recall/A203/experiment.json')
    assert a203['formula_key'] == 'a203_fx_bank_quantity_geography_v1' and a203['round_number'] == 203
    write_json(OUT/'old-economic-definitions.json', {'R08': r08, 'R08_original_ref': ref(OUT/'exact-000-original.bin'),
        'A203': a203, 'A203_result_ref': ref(OUT/'source-recall/A203/result.json'),
        'source_audit_20260524': {'objective': summary['objective'], 'conclusion': summary['conclusion'],
            'original_registered': False, 'application': 'RMB-adjusted ETF benchmark wording inside a dated source audit, not another currency-conversion strategy. Later source restorations remain valid.'},
        'classification': {'legacy_exact_references': 2, 'legacy_registered_originals': 1, 'continuous_hits': 12,
            'actual_economic_experiments_among_12': [x['trial_id'] for x in exact['continuous'] if x['experiment'] is not None],
            'explicitly_reopened_A203_outside_query_union': True},
        'no_new_return_comparison': True})
    write_json(OUT/'source-population-review.json', {'original_reports': 67, 'marker_checks': 67*len(TERMS),
        'originals': definition_proofs, 'actual_common_fields': sorted(common['records'][0]['fields']),
        'inferences': [
            {'claim_not_identified': 'Measured client conversion propensity',
             'reason': 'Conversion totals include banks own business and derivative settlement; nonresident receipts exclude banks own business and cash, include RMB plus foreign currency and specified domestic transactions. Their quotient is not a matched client FX-receipt conversion rate.'},
            {'claim_not_identified': 'Pure trade/capital-flow or bank fee-revenue signal',
             'reason': 'Eight common totals lack transaction-purpose and own/client components, actual fee rates and net revenues. Cashflow totals do not identify these proposed economic quantities.'},
            {'claim_not_identified': 'Central-bank base-money injection',
             'reason': 'Commercial-bank conversion totals exclude interbank transactions and do not identify the PBOC counterparty, intervention or sterilization. Those require their own balance-sheet inputs.'}],
        'not_an_economic_negative_result': True, 'source155_qualification_unchanged': q})
    write_json(OUT/'source-recall-proofs.json', {'source_refs': sources, 'references': proofs, 'all_actual_NAS_hashes_equal': True})
    memory = ('Ten fresh lexical searches and exact originalR08/dated source audit do not establish a new economic rule. '
        'R08 is still watch_data and unconfirmed: original static and training-risk-matched validation contrasts are negative, power0.0018 and Holm1. '
        'Exact A203 is a failed4power RMB-exposure/China-US study; net conversion substituted into the same exposure story is not by itself independent mechanism evidence. '
        'All67 actual original definitions verify6 population markers; own+client currency conversion versus nonresident/RMB/cash-excluded receipts cannot measure client settlement propensity, pure capital/trade flows, bank revenues or PBOC liquidity. '
        'Source155 latest8field conditional computational readiness stays valid; it does not validate these economic identities. '
        'The proposed relabeling is not selected, not backtested, and not registered as a negative research result. '
        'Keep all R08/A203 outcomes, Source152-155 differences and versions,10 external missing documents and one unregistered exact original. '
        'Initial manual JSON decoding of the CSV mechanism-card original failed; the format correction and original are retained, with no source re-request or ledger change.')
    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE,
        'queries': [{k: r[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for r in searches],
        'exact_document_references': 2, 'exact_original_documents': 1, 'continuous_trials': 12,
        'source_recall_refs': sources, 'source_recall_members': len(proofs), 'source_recall_bytes': sum(p['ref']['byte_size'] for p in proofs),
        'original_definition_reports': 67, 'definition_marker_checks': 402, 'source155_qualification_preserved': True,
        'finding': 'Complete source availability does not establish a distinct currency strategy. R08 FX timing remains unconfirmed and A203 RMB-exposure quantity rule failed power. All67 actual definitions show unmatched populations prevent claimed client-conversion/trade-capital/fee/central-bank-money identities from latest8 totals. No A214 economic rule selected.',
        'memory_application': memory, 'new_plans': 0, 'new_attempts': 0, 'new_provider_requests': 0, 'new_accounts': 0,
        'candidate_designed': False, 'A214_selected': False, 'candidate_full_return': None, 'deployment_qualified': False,
        'limits': ['Ten external legacy documents remain missing; one of two exact metadata references has no registered original.',
            'Twelve query hits are provenance/context and one A205 experiment, not twelve independent currency strategies.',
            'No universal claim that every conversion-based hypothesis is duplicate or impossible; this review declines the unsupported identities and unestablished relabeling considered here.',
            'Source155 full actual market and page-clock readiness remains conditional; captured versions do not prove past availability.'],
        'next_action': NEXT, 'temporary_cleanup': 'No temporary/test directory created; all original, exact-format-failure and source-recall records are formal NAS evidence.'}
    write_json(OUT/'history-application.json', application); (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before; bundle = s.freeze_tree(OUT)
    print(json.dumps({'history_ref': bundle, 'exact_documents': 2, 'source_recall_members': len(proofs),
        'original_definition_reports': 67, 'definition_marker_checks': 402, 'A214_selected': False}), flush=True)


if __name__ == '__main__': main()
