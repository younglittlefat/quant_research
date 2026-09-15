"""Apply history57 exact source and old mechanism boundaries before new source work."""
from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_credit_history import ROOT, OUT, BEFORE, ref


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before['sha256'] == BEFORE and not (OUT/'history-application.json').exists()
    searches = []; continuous = {}; documents = []
    for folder in [OUT, OUT/'broad-aliases']:
        assert read_json(folder/'lane-before.json') == before
        searches += read_json(folder/'search-summary.json')['queries']
        exact = read_json(folder/'exact-review.json'); documents += exact['documents']
        for r in exact['continuous']: continuous[r['trial_id']] = r
    assert len(searches) == 15 and not any(r['truncated'] for r in searches)
    assert all(len(r['external_scan']['skipped_documents']) == 10 for r in searches)
    assert len(documents) == 3 and not any(r['raw_verified'] for r in documents) and len(continuous) == 43
    inventory = read_json(OUT/'source-inventory/inventory.json'); assert not inventory['current_full_input_qualified']
    source = ref(ROOT/'artifacts/aer-history-v15/artifact_bundle.json')
    m = read_json(s.resolve(source['sha256']))['files']; proofs = []; dest = OUT/'old-exact-credit'; dest.mkdir()
    names = ['review.json', 'iter95-strategy-contracts.json', '20260629_adaptive_etf_rotation_iter124_domestic_liquidity_cycle_batch-reference.json', 'A196-06.md']
    for name in names:
        item = m[name]; raw = s.resolve(item['sha256']).read_bytes(); (dest/name).write_bytes(raw)
        assert file_hash(dest/name) == item['sha256']; proofs.append({'bundle_ref': source, 'member': name, 'ref': item})
    i95 = read_json(dest/names[1])['contracts']; i124 = read_json(dest/names[2])['body']['contracts']
    old_contracts = [r for r in i95 if r['item_id'] in ['I95-A01', 'I95-A02', 'I95-A04']]+[r for r in i124 if r['item_id'] in ['I124-B03', 'I124-C03']]
    assert len(old_contracts) == 5
    i27 = read_json(OUT/'broad-aliases/exact-000-metadata.json')['body']
    blocked = next(r for r in i27['replacement_decisions'] if r['blocked_idea'] == 'raw_mortgage_loan_level_prepayment_model')
    proxy = next(r for r in i27['candidate_source_gate'] if r['item_id'] == 'I27-D03')
    h01 = next(r for r in read_json(OUT/'broad-aliases/exact-001-metadata.json')['body']['items'] if r['item_id'] == 'I194-H01')
    h01b = next(r for r in read_json(OUT/'broad-aliases/exact-002-metadata.json')['body']['items'] if r['item_id'] == 'I194-H01'); assert h01 == h01b
    write_json(OUT/'exact-credit-boundaries.json', {'I27_mortgage_source_gap': blocked, 'I27_ETF_flow_proxy': proxy, 'I194_H01': h01,
        'old_broad_money_credit_contracts': old_contracts, 'old_A201_experiment': inventory['old_A201_experiment'],
        'related_reference_readback': proofs,
        'limits': 'Three fresh old document references are authoritativeMySQL inline bodies, not verified originalbytes. Supplemental history15 files are verified archived retrievals; do not relabel their wrapped I124body as an independently registered old raworiginal. Preserve each oldscope and source status.'})
    next_action = ('Before any A213design, register a bounded source-only plan for the actual June2026 financial-statistics release and ownclock, '
        'then revalidate all retained sixcommon loan fields and source dependencies through the full1222actualBase dates. '
        'Restore full565market members and realprovider preparation within the explicit run; May2026last-record carry is not current-release completeness. '
        'Do not use householdtotal as mortgage, consumption or maturity detail; do not revive I27mortgage-loan-level gap, H01aggregate-social-financing gap, I95/I124money-credit proxies or retune A201/A212. '
        'New bounded resources must be revised in the same globalledger, retaining all old costs/results/exposure and scientific rules. '
        'Only after actual input admission may a materially distinct household mechanism be considered; no economicformula or qualifiedreplacement yet.')
    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256': BEFORE,
        'queries': [{k: r[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for r in searches],
        'exact_document_references': 3, 'exact_original_documents': 0, 'continuous_trials': 43,
        'supplemental_history15_objects': 4, 'source48_original_pages': 63, 'source48_members': 70,
        'finding': 'Household aliases reopen a loan-level mortgage source gap and ETFflow replacement, plus H01aggregatecredit missingfirstvintage. ExactI95/I124money/socialfinance and A201corporatecomposition prevent proxy-renaming novelty. Source48endsMay2026/June12publication; fullBase extendsJuly16, so24taildates carry the last stored report without proof of current-release completeness.',
        'memory_application': 'I27 lacked China mortgage loan-level, refinancing/prepayment and pool histories and replaced those with ETFshareflow; a householdtotal series does not repair that gap. I194-H01 requires aggregate socialfinancing firstrelease and cannot be replaced by sixbankloan components. I95/I124 already use M1/M2/socialfinance slopes and quorum riskbudgets. A201 uses three-month corporate maturity/bill composition, nothousehold debt, and failed its originalfourpower/MDE gates; do not retune its ratio/frequency/commoncap. A212hydro condition stopped at13/6activity and cannot be revived by easier control. An aggregate household balance-sheet hypothesis would still require its own distinct mechanism after fullactual input qualification.',
        'source48_ref': inventory['sources']['48'], 'old_A201_ref': inventory['sources']['49'], 'market148_ref': inventory['actual_market148_ref'],
        'tail_inventory': {k: inventory[k] for k in ['last_stored_month', 'last_stored_release_at', 'last_stored_available_at', 'actual_base_end', 'last_stored_record_used_days', 'last_day_stored_record_age_days']},
        'limits': ['15untruncatedlexical searches stillretain10externalmissingdocuments each; no global novelty/exhaustiveness.',
            'Threeold documentreferences/twouniquehashes have MySQL bodies but no registeredoriginalbytes. Relatedhistory15retrievalwrappers keep their own provenance.',
            '37old monthlychanges use YTDdifferences and can reflect revisions; household maturity gaps in2022-04/06 persist. No exactmonthly, mortgagepurpose or causalshock identity.',
            'Tailinventory proves storedcoverage boundary only, not the existence, date or values of an unseen June2026release.',
            'OldA201file-layout lookup failure preserved; actualdesign.plan.experiment readback changes no source or economicresult.'],
        'source_ready_for_new_design': False, 'candidate_designed': False, 'new_accounts': 0, 'new_provider_requests': 0,
        'previous_goal_turn': 'Progress: source148actualpreparation and A212fixedcontrol activitystop finalized inNAS/Git with freshprocess acceptance.',
        'next_action': next_action}
    write_json(OUT/'history-application.json', application); (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    bundle = s.freeze_tree(OUT)
    print(json.dumps({'history_ref': bundle, 'queries': 15, 'exact_documents': 3, 'continuous_trials': 43, 'current_full_input_qualified': False}), flush=True)


if __name__ == '__main__': main()
