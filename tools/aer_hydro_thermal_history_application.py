"""Exact drought/liquidity readback and source148-aware history56 application."""
import csv
import io
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_market_preflight import ROOT, ref
from aer_hydro_thermal_history import OUT

NEXT = ('Source148 actual complete market/power inputs and history56 exact recall are ready. '
    'Select and preregister at most one A212 economic mechanism about observed hydro/thermal power composition and potential fuel-demand substitution, '
    'with a control deleting the hydro condition while retaining thermal demand information, before reading targets or returns. '
    'Use actual515220coal-sector/511260government-bond carriers only if explicitly declared, preserve44carrier Base and all565market inputs, '
    'and do not call generation growth measured inflow, a weather shock, pure coal burn or identified substitution. '
    'A207 CONUS drought-soymeal failed original power; I85 liquidity skip and I194 headline PMI/operating-leverage definitions are not new hypotheses. '
    'Register any bounded research plan/attempt in the same ledger; retain old costs, failures, exposed history, original activity/native participation/four power gates, '
    '425current-version gaps and max2future confirmations of at least252unoccurred trading days. No full returns before all development gates pass; no qualified replacement yet.')


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json'); assert l.status() == before and not (OUT/'history-application.json').exists()
    searches = read_json(OUT/'search-summary.json')['queries']; exact = read_json(OUT/'exact-review.json')
    assert len(searches) == 14 and not any(r['truncated'] for r in searches)
    assert all(len(r['external_scan']['skipped_documents']) == 10 for r in searches)
    assert exact['exact_documents'] == 3 and exact['raw_verified'] == 1 and len(exact['continuous']) == 27
    first = read_json(OUT/'exact-001-metadata.json')['body']; second = read_json(OUT/'exact-002-metadata.json')['body']
    c1 = next(r for r in first['contracts'] if r['item_id'] == 'I85-C02')
    c2 = next(r for r in second['contracts'] if r['item_id'] == 'I85-C02'); assert c1 == c2
    rows = list(csv.DictReader(io.StringIO((OUT/'exact-000-original.bin').read_text(encoding='utf-8-sig'))))
    result85 = next(r for r in rows if r['item_id'] == 'I85-C02'); assert result85['cost_stable'] == 'False'
    root = OUT/'supplemental'; root.mkdir(); proofs = []; originals = {}
    for number, trial_id in [(88, 'AER-DROUGHT-DEVELOPMENT-88'), (94, 'AER-CLAIMS-DEVELOPMENT-94')]:
        trial = before['state']['trials'][trial_id]; bundle = trial['outcome']['evidence_refs'][0]
        manifest = read_json(s.resolve(bundle['sha256']))['files']
        selected = ['experiment.json', 'result.json', 'selection.json', 'development-review.json', 'target-activity.json']
        originals[str(number)] = {}
        for name in selected:
            item = manifest[name]; raw = s.resolve(item['sha256']).read_bytes()
            target = root/str(number)/name; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
            assert file_hash(target) == item['sha256']
            proofs.append({'trial_id': trial_id, 'bundle_ref': bundle, 'member': name, 'ref': item, 'destination': target.relative_to(OUT).as_posix()})
            originals[str(number)][name] = read_json(target)
        assert originals[str(number)]['experiment.json'] == trial['experiment']
        assert originals[str(number)]['result.json'] == trial['outcome']['finding']
    result88 = originals['88']['result.json']; gates = result88['gates']
    assert len(gates) == 4 and all(not r['passed'] for r in gates.values())
    assert result88['development_accounts'] == 6 and result88['status'] == 'insufficient_effective_sample'
    assert all(not r['checks']['development_power'] and not r['checks']['development_mde'] for r in gates.values())
    assert originals['94']['experiment.json']['item_id'] == 'A208-01'
    old_history = ref(ROOT/'artifacts/aer-history-v55/artifact_bundle.json')
    old_manifest = read_json(s.resolve(old_history['sha256']))['files']
    old_obj = old_manifest['history-application.json']; raw = s.resolve(old_obj['sha256']).read_bytes()
    (root/'history55-application.json').write_bytes(raw); assert file_hash(root/'history55-application.json') == old_obj['sha256']
    proofs.append({'bundle_ref': old_history, 'member': 'history-application.json', 'ref': old_obj, 'destination': 'supplemental/history55-application.json'})
    current = read_json(ROOT/'reports/aer-power-market-preflight.json'); assert current['handoff']['ledger_sha256'] == before['sha256']
    exact_summary = {'legacy_contract': c1, 'legacy_result': result85,
        'legacy_limit': 'I85-C02 uses liquidity drought language for ETF turnover/range rebalance skipping, not meteorological drought. Two contract originals unregistered; MySQL bodies agree. The result CSV raw is verified, with its own old sample and Base.',
        'A207_experiment': originals['88']['experiment.json'], 'A207_result_ref': ref(root/'88/result.json'),
        'A207_gate_summary': {k: {'passed': r['passed'], 'power_for_1pp': r['evidence']['power_planning']['power_for_1pp'],
            'mde_at_80pct_power': r['evidence']['power_planning']['mde_at_80pct_power']} for k, r in gates.items()},
        'A208_experiment': originals['94']['experiment.json'],
        'continuous_classification': {'total': 27, 'economic_experiments': ['A207-01', 'A208-01'],
            'A208_match_is_inherited_drought_context': True, 'source_engineering_records': 25},
        'current_scope_update': 'History55 earlier fiveJune gaps are now completed under new147source identity and148actualprepare; preserve old55 text,130/146 results, and425current-version gaps.'}
    write_json(OUT/'exact-mechanism-application.json', exact_summary)
    write_json(OUT/'supplemental-readback.json', {'references': proofs, 'objects': len(proofs), 'all_hashes_verified': True})
    write_json(OUT/'inspection-correction.json', {'failed_terminal_chunk': '522fc2', 'error': 'KeyError: memory_application',
        'cause': 'Read-only inspector expected history55 memory_application, but its actual schema uses finding and limits.',
        'corrected_terminal_chunk': 'e90c87', 'correction': 'Read the actual finding/limits and copy the NAS original unchanged.',
        'source_or_research_result_changed': False, 'new_external_requests': 0})
    (OUT/'application-code.py').write_bytes(Path(__file__).read_bytes())
    application = {'schema': 1, 'lane': 'adaptive_etf_rotation', 'ledger_sha256': before['sha256'],
        'queries': [{'query': r['query'], 'legacy_matches': r['legacy_matches'], 'continuous_matches': r['continuous_matches']} for r in searches],
        'finding': 'Actual full Base/power inputs now complete. Fourteen fresh searches reopen I85 liquidity-skip false weather match and A207 CONUS drought-soymeal four power failures; no exact hydro/thermal substitution formula is found within bounded available evidence. This is not global novelty or causal identification.',
        'memory_application': 'I85-C02 skips rebalance from ETF amount/range; it is not weather. A207 uses weekly US CONUS D1area expansion for159985soymeal versus fixedhalf, and six native accounts failed all four original power/MDE gates. Do not revive it by switching weather grade, commodity or threshold. A208 is claims trend, with inherited drought references. Hydro/thermal Chinese generation composition would need a distinct fuel-substitution mechanism and hydro-deleted thermal control, not PMI/operating-leverage proxy replacement. Preserve history55 I167 zerointervention, I158 closure, I194 PMI failure and H02source42/45/A200activitystop, plus A211announcement control inactivity.',
        'actual_preparation_ref': current['evidence_ref'], 'history55_ref': old_history,
        'exact_documents': 3, 'exact_original_documents': 1, 'continuous_trials': 27, 'supplemental_objects': len(proofs),
        'limits': ['All14queries untruncated; each external scan retains10missing documents. No global novelty proof.',
            'Two I85contract originals unregistered; only actualMySQL inline bodies are available. Old verified CSV metrics remain oldsample/oldBase, not newstrategy results.',
            'Conditional retained power fields and actual daily preparation do not certify immutablefirstvintage, openingdepth or deployment.425conservative gaps retained.',
            'No hydrology, causalweather or exactcoalburn measured. Aggregate comparableYoY acrossenterprise scopes cannot prove physical substitution.',
            'Read-only history55 schema error preserved; corrected inspection changed no source, account, budget or result.'],
        'candidate_designed': False, 'new_accounts': 0, 'new_provider_requests': 0, 'new_trials_from_history': 0,
        'candidate_full_return': None, 'deployment_qualified': False, 'next_action': NEXT}
    write_json(OUT/'history-application.json', application)
    assert l.status() == before
    print(json.dumps({'exact_documents': 3, 'continuous_trials': 27, 'supplemental_objects': len(proofs), 'A207_power': exact_summary['A207_gate_summary'], 'central_unchanged': True}), flush=True)


if __name__ == '__main__': main()
