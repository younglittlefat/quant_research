"""Apply exact lender recall and actual input receipts before the A213 contract."""
from pathlib import Path
import json
from aer_household_mix_history import ROOT, OUT, PREP, BEFORE, PARENT, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before['sha256'] == BEFORE and before == read_json(OUT/'lane-before.json')
    review = read_json(ROOT/'reports/aer-credit-tail-review.json'); source = review['source_ref']
    m = read_json(s.resolve(source['sha256']))['files']; hm = read_json(s.resolve(review['history_ref']['sha256']))['files']
    selected = {name: m[name] for name in ['input-qualification.json', 'market-validation.json', 'field-validation.json',
        'daily-input-review.json', 'monthly-source-lineage.json', 'inputs/market148/snapshot44/universe_selection.json']}
    proofs = []
    for label, selection in [('source150', selected), ('history57', {n: hm[n] for n in ['history-application.json', 'exact-credit-boundaries.json']})]:
        for name, item in selection.items():
            path = OUT/label/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(s.resolve(item['sha256']).read_bytes())
            assert file_hash(path) == item['sha256']; proofs.append({'source': label, 'member': name, 'ref': item, 'destination': path.relative_to(OUT).as_posix()})
    qualification = read_json(OUT/'source150/input-qualification.json'); market = read_json(OUT/'source150/market-validation.json')
    assert qualification['source_ready_for_development'] and qualification['actual_provider_prepare_completed']
    assert qualification['market_members_copied'] == 565 and qualification['actual_formation_dates'] == 1222 and qualification['base_target_cells_equal'] == 53768
    universe = read_json(OUT/'source150/inputs/market148/snapshot44/universe_selection.json')['groups']
    bank = universe['bank']; assert bank['selected'] == ['512700.SH', '512800.SH']
    eligible = sorted([r for r in bank['candidates'] if r['ts_code'] in bank['selected']], key=lambda r: (r['list_date'], r['ts_code']))
    assert eligible[0]['ts_code'] == '512700.SH' and universe['govt_10y']['selected'] == ['511260.SH']
    assert {'512700.SH', '511260.SH'} <= set(market['actual_relocated_config']['execution_codes'])
    exact = read_json(OUT/'exact-review.json'); searches = read_json(OUT/'search-summary.json')['queries']
    assert len(searches) == 8 and all(not r['truncated'] for r in searches)
    assert len(exact['documents']) == 11 and exact['raw_verified'] == 0 and len(exact['continuous']) == 4
    assert len({r['sha256'] for r in exact['documents']}) == 10
    sources = []
    for i in range(2, 11):
        data = read_json(OUT/f'exact-{i:03}-metadata.json'); body = data['body']
        sources.append({'index': i, 'run_id': data['run_id'], 'declared_original_sha256': data['sha256'],
            'objective': body['objective'], 'conclusion': body['conclusion'], 'next_step': body.get('next_step'),
            'bank_occurrences': exact['documents'][i]['occurrences']['银行'],
            'application': 'The bank occurrence is an institution/sample name, static industry count or benchmark deposit-rate wording inside this exact source diagnostic, not a household loan-composition bank allocation strategy. Preserve each original source qualification and later updates separately.'})
    old = {}
    for item in exact['continuous']:
        trial = before['state']['trials'][item['trial_id']]
        old[item['trial_id']] = trial
    write_json(OUT/'old-bank-contracts-and-outcomes.json', old)
    write_json(OUT/'old-bank-wording-review.json', {'source_diagnostics': sources,
        'H17': next(r for r in read_json(OUT/'exact-000-metadata.json')['body']['items'] if r['item_id'] == 'I194-H17')})
    memory = ('A213 may examine RMB borrower-sector allocation and domestic bank-equity exposure, distinct from A201corporate maturity/bill investment quality, A203foreign-currency loan-minus-deposit geography, A206USsettlement reserves and H17HKcurrency-board/OIS liquidity. '
        'A203/A206 eachran6accounts andfailedall4originalpower/MDEcontrasts; H17stillfails fullsource/OIS qualification. '
        'Nineolder bankword matches are exactsource diagnostics containing names/counts/deposit benchmarks, not bankretailcomposition strategies. Their original statuses and revisions remain;11refs/10hashes have authoritativeMySQL bodies butno registeredoriginals. '
        'History57 preserves I27mortgage-loan-level data gap andETFflow substitute, I194-H01TSF firstrelease gap, I95/I124money/credit rules, A201fourpowerfailures and A21213/6activitystop. '
        'New borrower composition must be an explicit unproven bank-cashflow prediction, not a claim to observe retail pricing, loan quality, mortgage purpose or consumption. No coefficient, lag, seasonality, carrier or control retuning after target examination.')
    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256': BEFORE,
        'queries': [{k: r[k] for k in ['query', 'legacy_matches', 'continuous_matches', 'truncated']} for r in searches],
        'exact_document_references': 11, 'exact_original_documents': 0, 'unique_declared_original_hashes': 10,
        'continuous_trials': 4, 'input_and_history_objects': proofs, 'source150_ref': source,
        'source150_review_ref': review['review_ref'], 'history57_ref': review['history_ref'],
        'finding': 'Fresh8queries and exact11documents/4trials distinguish domestic borrower-sector allocation from oldcurrency/reserve/maturity rules. Source150latesthousehold/corporate totals andfullactualBaseinputs already qualified; bank399986carrier512700 is earliest-listed amongprequalified bank ETFs, not return-selected.',
        'memory_application': memory, 'actual_input_qualified_before_design': True, 'source_qualification': qualification,
        'carrier_selection': {'bank': eligible[0], 'all_prequalified_banks': eligible, 'bond': universe['govt_10y']['candidates'][0],
            'rule': 'Earliest listing date among already qualified selected bank399986 ETFs, ts_code tie-break; sole qualified10year governmentbond. No price/return/capacity ranking.'},
        'limits': ['Eightboundedlexicalsearches eachretain10missingexternaldocuments; no global novelty or exhaustivehistory.',
            'All11legacydocumentreferences/10hashes haveMySQL bodies butno independentlyregistered originalNASbytes.',
            'Only latestsixcommon monthlyrelease changes;38YTDdifferences maycontain revisions, householdmaturity2022-04/06missing. No longerlookback or causal/retail purpose identity.',
            'Conditional retained own-publication source only; firstvintage, openingdepth andproductionidentity uncertified; allhistoricaldata exposed.'],
        'candidate_designed': False, 'new_accounts': 0, 'new_provider_requests': 0,
        'next_action': 'Freeze one distinct household-versus-enterprise borrower-allocation bank exposure hypothesis with a fixed-bank control; retain original activity,capital,participation,power gates andsame-ledger bounded registration before targets. No formula has been evaluated.'}
    write_json(OUT/'history-application.json', application); (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    bundle = s.freeze_tree(OUT)
    print(json.dumps({'history_ref': bundle, 'queries': 8, 'exact_document_references': 11, 'continuous_trials': 4, 'actual_input_ready': True}), flush=True)


if __name__ == '__main__': main()
