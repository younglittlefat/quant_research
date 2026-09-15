"""Reopen the observed northbound chain and actual external-account definitions."""
from pathlib import Path
import argparse, json, re
import numpy as np
import pandas as pd
from aer_external_portfolio_history import ROOT, OUT, BEFORE, ref
from aer_safe_monthly_verify import Visible
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

NEXT = ('Freeze one bounded A214 development study of financial-institution external deposit-asset buffers relative to overseas short-funding liabilities, using only Source158 latest IIP18/45 original USD stocks and its unchanged joint-quarter page/capture clocks. '
        'The hypothesized channel is external balance-sheet funding resilience relevant to bank-equity cashflows, compared with fixed bank exposure; it is not the old northbound positive-flow gate, A203 RMB geography, A206 US settlement-reserve changes, A213 domestic borrower composition or H04 interbank price-spread percentile. '
        'Freeze a precise formula, fixed-information-deleted control, full real Base/carrier dependencies, source-qualification limits and original activity/power gates before any candidate targets or returns. The actual full Base input qualification already exists in Source158; restore its full565market members for the actual research process, without a source re-request. '
        'Do not call national aggregated deposits a bank-specific currency/maturity matched liquidity coverage ratio or a measured run probability. If a design requires more fields, earlier quarters or additional controls, complete those dependencies first. '
        'Keep H04 two power failures, A203/A206/A213 twelve power failures, northbound historical point evidence and overlay failures, R08/H17/H18 limits, all prior budgets/exposure and max2 future confirmations each>=252 unoccurred tradingdays. No qualified replacement or deployment permission.')


def recall():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    assert not (OUT/'northbound-exact-review.json').exists() and not (OUT/'recall-code.py').exists()
    (OUT/'recall-code.py').write_bytes(Path(__file__).read_bytes())
    inventory = read_json(OUT/'northbound-document-inventory.json'); specs = [(r['run_id'], d) for r in inventory['runs'] for d in r['documents']]
    assert len(specs) <= 30
    plan = {'inventory_ref': ref(OUT/'northbound-document-inventory.json'), 'driver_ref': ref(OUT/'recall-code.py'),
        'max_exact_documents': 30, 'max_exact_bytes': 32*1024**2, 'max_source_bytes': 32*1024**2,
        'purpose': 'Reopen all registered documents in the four actually linked northbound follow-up runs, plus exact A203/A206/A213 and Source158/156 definitions. No new historical account computation or formula.',
        'new_provider_requests': 0, 'before_sha256': BEFORE}
    write_json(OUT/'recall-plan.json', plan); obj = s.stage_object(OUT/'recall-plan.json'); s.register_objects([obj])
    docs = []; size = 0
    for i, (run, spec) in enumerate(specs):
        with s.connection() as conn, conn.cursor() as cur:
            cur.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (run, spec['logical_name']))
            row = cur.fetchone(); conn.rollback()
        assert row and row[3] == spec['sha256'] and row[2] == spec['object_uri']
        body = json.loads(row[0]) if row[0] else row[1]
        write_json(OUT/f'northbound-exact/{i:02}-metadata.json', {'run_id': run, 'logical_name': spec['logical_name'], 'sha256': row[3], 'object_uri': row[2], 'body': body})
        raw = None; gap = None
        try:
            p = s.resolve(row[3]); assert size+p.stat().st_size <= 32*1024**2; raw = p.read_bytes(); size += len(raw)
            dest = OUT/f'northbound-exact/{i:02}-original.bin'; dest.write_bytes(raw); assert file_hash(dest) == row[3]
        except EvidenceError as exc:
            assert 'object is not registered' in str(exc); gap = str(exc)
        assert body is not None or raw is not None
        docs.append({'index': i, 'run_id': run, **spec, 'raw_verified': raw is not None, 'raw_gap': gap, 'body_available': body is not None})
    write_json(OUT/'northbound-exact-review.json', {'documents': docs, 'exact_documents': len(docs), 'raw_verified': sum(d['raw_verified'] for d in docs), 'raw_bytes': size})
    refs = {label: before['state']['trials'][trial]['outcome']['evidence_refs'][0] for label, trial in [
        ('source158', 'AER-EXTERNAL-INPUT-SOURCE-158'), ('source156', 'AER-EXTERNAL-INCOME-SOURCE-156'),
        ('A203', 'AER-FX-QUANTITY-DEVELOPMENT-54'), ('A206', 'AER-FED-RESERVE-DEVELOPMENT-80'), ('A213', 'AER-HOUSEHOLD-MIX-DEVELOPMENT-151')]}
    manifests = {k: read_json(s.resolve(v['sha256']))['files'] for k, v in refs.items()}
    names = {'source158': ['input-qualification.json', 'source-validation.json', 'original-quarter-input.parquet', 'daily-input-review.json', 'market-validation.json', 'inputs/source157/original-articles.json', 'inputs/source157/original-tables.json'],
        'source156': ['network-calls.json']+[f'raw/{i:03}/{n}' for i in [7, 8] for n in ['response.body', 'decoded.html', 'headers.txt', 'receipt.json']]}
    for label in ['A203', 'A206', 'A213']: names[label] = ['experiment.json', 'selection.json', 'result.json', 'development-review.json']
    selected = [(label, name, manifests[label][name]) for label, ns in names.items() for name in ns]
    assert sum(obj['byte_size'] for _, _, obj in selected) <= 32*1024**2
    proofs = []
    for label, name, obj in selected:
        dest = OUT/'source-recall'/label/name; dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(s.resolve(obj['sha256']).read_bytes()); assert file_hash(dest) == obj['sha256'] and dest.stat().st_size == obj['byte_size']
        proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()})
    write_json(OUT/'source-recall-proofs.json', {'source_refs': refs, 'references': proofs, 'bytes': sum(p['ref']['byte_size'] for p in proofs)})
    assert l.status() == before
    print(json.dumps({'northbound_documents': len(docs), 'northbound_originals': sum(d['raw_verified'] for d in docs), 'source_members': len(proofs), 'central_unchanged': True}), flush=True)


def apply():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and before['sha256'] == BEFORE
    assert not (OUT/'history-application.json').exists() and not (OUT/'artifact_bundle.json').exists()
    searches = [read_json(OUT/f'{i:02}-search.json') for i in range(20)]
    assert all(r['result']['continuous']['ledger_sha256'] == BEFORE and not r['result']['legacy']['results_truncated'] for r in searches)
    assert all(len(r['result']['legacy']['external_scan']['skipped_documents']) == 10 for r in searches)
    exact = read_json(OUT/'exact-review.json'); funding = read_json(OUT/'funding-exact/exact-review.json')
    north = read_json(OUT/'northbound-exact-review.json'); more = read_json(OUT/'I194-exact-review.json')
    docs = exact['documents']+funding['documents']+north['documents']+more['documents']
    continuous = {c['trial_id']: c for c in exact['continuous']+funding['continuous']}
    assert len(docs) == 37 and len(continuous) == 27 and len(north['documents']) == 24
    # Read actual metadata bodies or preserved original JSON; never treat missing raw bytes as no prior mechanism.
    def nb(i): return read_json(OUT/f'northbound-exact/{i:02}-metadata.json')['body']
    first = nb(4); stability = nb(8); technical = nb(14); overlay = nb(21); closeout = read_json(OUT/'exact-004-metadata.json')['body']
    assert first['macro_feature_policy']['hsgt_gate'] == 'rolling 20-day north_money sum > 0'
    assert first['macro_feature_policy']['lag'] == 'all macro features shifted by one signal day'
    windows = nb(9); counts = {}
    for kind in ['calendar_year', 'rolling_3y']:
        rows = [x for x in windows if x['window_type'] == kind]
        counts[kind] = {'windows': len(rows), 'both_improved': sum(x['annualized_return_delta'] > 0 and x['max_drawdown_delta'] > 0 for x in rows)}
    assert counts == {'calendar_year': {'windows': 8, 'both_improved': 5}, 'rolling_3y': {'windows': 3, 'both_improved': 3}}
    comparisons = []
    for name, body in [('technical', technical), ('overlay', overlay)]:
        rows = body['full_common_comparisons_vs_reference']
        flags = [x['max_drawdown_delta'] >= 0 and x['annualized_return_delta'] > 0 and x['sharpe_delta'] > 0 for x in rows]
        for row, passed in zip(rows, flags):
            if 'same_risk_pass' in row: assert row['same_risk_pass'] == passed
        assert not any(flags)
        comparisons.append({'kind': name, 'original_policy': body['comparison_policy'], 'rows': len(rows), 'same_risk_winners': sum(flags)})
    assert [c['rows'] for c in comparisons] == [9, 12]
    assert closeout['conclusion']['verdict'] == 'low_freedom_enhancement_exhausted_without_same_risk_winner'
    for body in [first, stability, technical, overlay, closeout]:
        assert not body['conclusion']['daily_signal_change_allowed'] and not body['conclusion']['live_trading_allowed']
    admission = read_json(OUT/'I194-recall/01-original.bin'); formal = read_json(OUT/'I194-recall/03-original.bin')
    assert formal['count'] == 0 and not formal['directions']
    cards = {c['item_id']: c for c in admission['items']}; h04 = read_json(OUT/'I194-recall/h04_contract.json'); result = read_json(OUT/'I194-recall/h04_result.json')
    assert h04['item_id'] == 'I194-H04' and 'SHIBOR rate_1w minus R007.IB weight' in h04['formula']
    assert [x['estimated_power'] for x in result['items']] == [.00291, .00289] and not result['validation_returns_computed'] and not result['joint_admitted']
    recovery = read_json(OUT/'h04-bound-evidence.json')['records']; assert len(recovery) == 2 and all(x['raw_verified'] and x['initial_NAS_gap'] for x in recovery)
    skipped = {v.get('sha256') for r in searches for v in r['result']['legacy']['external_scan']['skipped_documents']}
    for row in recovery:
        assert file_hash(OUT/row['destination']) == row['ref']['sha256'] and row['ref']['sha256'] not in skipped
        assert s.resolve(row['ref']['sha256']).read_bytes() == (OUT/row['destination']).read_bytes()
    older = {}
    for name in ['A203', 'A206', 'A213']:
        experiment = read_json(OUT/f'source-recall/{name}/experiment.json'); r = read_json(OUT/f'source-recall/{name}/result.json')
        assert r['status'] == 'insufficient_effective_sample' and r['candidate_full_return'] is None and len(r['gates']) == 4
        assert all(not g['passed'] and not g['checks']['development_power'] for g in r['gates'].values())
        older[name] = {'experiment': experiment, 'powers': [g['evidence']['power_planning']['power_for_1pp'] for g in r['gates'].values()], 'result_ref': ref(OUT/f'source-recall/{name}/result.json')}
    texts = read_json(OUT/'source-definition-text.json')['records']; normalized = {}
    for record in texts:
        path = OUT/f"source-recall/source156/raw/{record['index']:03}/decoded.html"; assert file_hash(path) == record['html_sha256']
        parser = Visible(); parser.feed(path.read_text(encoding='utf-8')); text = re.sub(r'\s+', '', ''.join(parser.parts)); assert text == record['normalized_text']; normalized[record['index']] = text
    text = normalized[8]; segment = text[text.index('4.2货币和存款：'):text.index('4.3贷款：')]
    assert '金融机构存放境外资金和库存外汇现金' in segment and '海外私人存款、国外银行短期资金' in segment
    bop = normalized[7]; parent = bop[bop.index('2.2.1.2证券投资：'):bop.index('2.2.1.2.1证券投资资产：')]
    sub = bop[bop.index('2.2.1.2.1证券投资资产：'):bop.index('2.2.1.3金融衍生工具')]
    assert '股权和债券' in parent and '股权、投资基金份额' in sub and '债券' not in sub
    qualification = read_json(OUT/'source-recall/source158/input-qualification.json'); source_validation = read_json(OUT/'source-recall/source158/source-validation.json')
    fields = ['iip_r18', 'iip_r45']; quarter = pd.read_parquet(OUT/'source-recall/source158/original-quarter-input.parquet')
    daily = pd.read_parquet(OUT/'source-recall/source158/daily-page-publication-input.parquet'); captured = pd.read_parquet(OUT/'source-recall/source158/daily-captured-version-input.parquet')
    assert qualification['source_ready_for_development'] and qualification['actual_provider_prepare_completed'] and qualification['carriers'] == 44
    assert len(quarter) == 21 and len(daily) == len(captured) == 1222 and set(fields) <= set(qualification['qualified_semantic_fields'])
    assert np.isfinite(quarter[fields].to_numpy()).all() and quarter[fields].gt(0).all().all() and daily.usable.all() and not captured.usable.any()
    assert captured[fields].isna().all().all()
    source_tables = read_json(OUT/'source-recall/source158/inputs/source157/original-tables.json')
    for _, row in quarter.iterrows():
        table = next(t for t in source_tables if t['kind'] == 'iip' and t['quarter'] == row.quarter)
        for field, rn in zip(fields, [18, 45]):
            assert row[field] == float(table['rows'][rn-1]['values']['USD']['value'])
            entry = next(f for f in source_validation['field_registry'] if f['field'] == field)
            assert entry['cross_period_semantics_qualified'] and '货币和存款' in re.sub(r'\s+', '', entry['labels_by_quarter'][row.quarter])
    for _, row in daily.iterrows():
        visible = quarter.loc[quarter.bop_available_at.le(row.cutoff) & quarter.iip_available_at.le(row.cutoff)].sort_values('quarter')
        latest = visible.iloc[-1]; assert row.quarter == latest.quarter and row.iip_original_sha256 == latest.iip_original_sha256
        for field in fields: assert row[field] == latest[field]
    old_scope = {'northbound': {'policy': first['macro_feature_policy'], 'historical_best': first['best_full_common_tradeoff'], 'windows': counts,
        'overlay_comparisons': comparisons, 'closeout': closeout['conclusion'], 'original_raw_documents_registered': False,
        'limits': 'Only authoritative historical MySQL bodies are available for the northbound chain. Old 1999day/3bps/open-to-open reference is not this real Base or current same-risk/power/confirmation qualification.'},
        'H04': {'contract': h04, 'result': result, 'original_recovery': recovery}, 'H17': cards['I194-H17'], 'H18': cards['I194-H18'],
        'H17_current_source_finding': before['state']['trials']['AER-HKMA-RECONCILIATION-SOURCE-67']['outcome']['finding'], 'continuous_experiments': older}
    write_json(OUT/'old-economic-definitions.json', old_scope)
    semantics = {'IIP_definition_span': segment, 'IIP_definition_ref': ref(OUT/'source-recall/source156/raw/008/decoded.html'),
        'BOP_parent_span': parent, 'BOP_asset_liability_spans': sub, 'BOP_wording_omission_retained': 'Parent includes equity and debt securities; the two subordinate descriptions only list equity/fund units. Do not silently treat the total as an observed equity-only or local-venue flow.',
        'latest_input_fields': fields, 'quarter_original_values_equal': 42, 'daily_original_values_equal': 2444,
        'page_usable_days': 1222, 'captured_version_usable_days': 0, 'source158_qualification_unchanged': qualification,
        'mechanism_for_design_review': 'External deposit assets versus overseas short-funding liability stock may indicate aggregate external funding resilience relevant to bank cashflows. This is a hypothesis about balance-sheet vulnerability, distinct in primitive/input from foreign securities demand, bank netFX borrowing changes, settlement reserves, borrower composition and collateralized/unsecured rate spreads.',
        'countermechanisms': ['Aggregated financial institutions are not the exact bankETF constituents; funds may be encumbered or not transferable across institutions.', 'Reported USD values do not match currencies, maturity, liquidity haircuts, contractual availability or actual rollover withdrawals.', 'Higher liquid external assets can also mean low-yield precautionary holdings; funding access, profitability, credit quality and policy can dominate.', 'Only 21 quarterly observations and a lagged retained-page version are available; repeated daily values are not independent macro observations.'],
        'not_claimed': ['Bank-specific liquidity coverage ratio', 'Measured run probability', 'Guaranteed available liquidity', 'Causal funding shock', 'Strict historical first vintage', 'Global economic novelty']}
    write_json(OUT/'source-semantic-review.json', semantics)
    assert read_json(OUT/'manual-inspection-failure.json')['error_type'] == 'KeyError'
    memory = ('Twenty fresh searches and37 exact metadata reads (35 unique run/name/hash identities) plus two bound H04 originals reopen the real foreign-flow and financing history. '
        'The northbound20day positive gate has dated point/window evidence but no deployment qualification; nine technical and twelve small-overlay variants yield no same-risk winner under their own historical rule. Do not substitute quarterly portfolio flow and call it new. '
        'H04 exact one-week SHIBOR minus R007 percentile regime has power0.291%/0.289%; its actual frozen contract/results were newly recovered by matching the old registered hashes and archived onNAS. '
        'A203 RMB-geography quantities, A206 US payment reserves and A213 household/enterprise loan composition have twelve failed development-power contrasts; H17/H18 and R08 boundaries stay. '
        'IIP18/45 actual definitions concern external financial-institution deposit assets and overseas short funding;42 original and2444daily values are already complete on Source158 realBase conditional clocks. '
        'A balance-sheet funding-resilience hypothesis is a bounded distinct primitive to test, not a renamed positive-flow/rate gate, an actual bank liquidity coverage ratio or proof of independent global novelty. Source15884field eligibility and six renamed debt exclusions stand. '
        'Twenty searches retain10 external gaps;31 unique metadata identities still lack registered originals. The two recoveredH04 hashes are outside those ten search-scope gaps. Manual display initially assumed same_risk_pass in both old comparison schemas; that KeyError and the policy-derived correction are preserved without recomputing accounts.')
    identities = {(d['run_id'], d['logical_name'], d['sha256']) for d in docs}
    raw_identities = {(d['run_id'], d['logical_name'], d['sha256']) for d in docs if d['raw_verified']}
    # Counts are derived from exact references, not inferred from the number of searches.
    assert len(identities) == 35 and len(raw_identities) == 2
    app = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256_before': BEFORE,
        'queries': [{'query': x['query'], 'legacy_matches': len(x['result']['legacy']['matches']), 'continuous_matches': len(x['result']['continuous']['matches']), 'truncated': x['result']['legacy']['results_truncated']} for x in searches],
        'exact_metadata_reads': len(docs), 'unique_metadata_identities': len(identities), 'registered_original_metadata_identities': len(raw_identities),
        'missing_original_metadata_identities': len(identities-raw_identities), 'additional_H04_originals_recovered': 2, 'continuous_trials': len(continuous),
        'northbound_linked_documents': 24, 'northbound_variant_comparisons': 21, 'H04_power_failures': 2, 'A203_A206_A213_power_failures': 12,
        'source_recall_members': len(read_json(OUT/'source-recall-proofs.json')['references']), 'latest_IIP_original_values': 42, 'latest_IIP_daily_values': 2444,
        'finding': 'Exact northbound flow timing and price-based funding stress histories constrain new claims. Source158 latest IIP external deposit asset/liability stocks support a bounded balance-sheet funding-resilience hypothesis for bank-equity development; its effect remains untested. No A214 formula, targets or accounts created.',
        'memory_application': memory, 'mechanism_ready_for_frozen_design': True, 'A214_selected': False, 'candidate_designed': False,
        'new_plans': 0, 'new_attempts': 0, 'new_provider_requests': 0, 'new_accounts': 0, 'candidate_full_return': None, 'deployment_qualified': False,
        'limits': semantics['countermechanisms']+semantics['not_claimed'], 'next_action': NEXT,
        'temporary_cleanup': 'No temporary/test directory created. History, source projections, failed inspection and recovered originals are formal NAS evidence.'}
    app['memory_application'] = app['memory_application'].replace('31 unique metadata identities', str(app['missing_original_metadata_identities'])+' unique metadata identities')
    write_json(OUT/'history-application.json', app); (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before; bundle = s.freeze_tree(OUT)
    print(json.dumps({'history_ref': bundle, 'metadata_reads': len(docs), 'unique_metadata_identities': len(identities), 'registered_originals': len(raw_identities), 'H04_originals_recovered': 2, 'latest_IIP_daily_values': 2444, 'ready_for_frozen_design': True}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['recall', 'apply'])
    {'recall': recall, 'apply': apply}[parser.parse_args().action]()
