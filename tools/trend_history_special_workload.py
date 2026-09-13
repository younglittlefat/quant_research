"""Bind the prepared option, routing and zero-contract evidence to selected scopes."""
from pathlib import Path
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'


def main():
    started = time.perf_counter(); folder = OUT/'input-finalization/special-funded-workload'
    require(not folder.exists(), 'Special workload exists'); folder.mkdir(parents=True)
    shutil.copyfile(__file__, folder/Path(__file__).name)
    gate_ref = read_json(OUT/'corrected-admission37-latest.json')['admission_ref']
    gate = read_json(verify_ref(gate_ref, ROOT))
    selection = read_json(verify_ref(gate['selection_ref'], ROOT))
    selected = {d['definition_id']:d for d in selection['definitions'] if d['selected']}
    primary = read_json(verify_ref(gate['policy_manifest_ref'], ROOT))
    parent = next(r for r in primary['records'] if r['definition_id'] == 'I09-A01-frozen-reference')
    routing_ref = ref(OUT/'input-preparation/routing-inputs-v1/preparation.json')
    routing = read_json(verify_ref(routing_ref, ROOT))
    recent_ref = ref(OUT/'input-preparation-final/extended-event-targets-v2/extension.json')
    recent = read_json(verify_ref(recent_ref, ROOT))
    extended_parent = next(r for r in recent['records'] if r['definition_id'] == 'I09-A01-frozen-reference')
    old = target_frame(routing['original_parent_targets_ref']); corrected = target_frame(parent['targets_ref'])
    pd.testing.assert_frame_equal(old.reindex(index=corrected.index, columns=corrected.columns), corrected,
                                  check_exact=False, atol=1e-10, rtol=0)
    option_ref = ref(OUT/'input-preparation/option-margin-inputs-v2/preparation.json')
    option = read_json(verify_ref(option_ref, ROOT))
    option_quotes = pd.read_parquet(verify_ref(option['proposed_quote_ref'], ROOT))
    require(option['invalid_margin_rows'] == 0, 'Option margin source has invalid rows')
    option_end = str(pd.Timestamp(option_quotes.trade_date.max()).date())
    future_ref = ref(OUT/'input-preparation-final/corrected-futures-lot-evidence-v2/preparation.json')
    future = read_json(verify_ref(future_ref, ROOT))
    require(future['definitions'] == 37 and future['paths'] == future['zero_paths'] == 1665,
            'Conditional zero-contract evidence differs')
    from scripts.research.trend_following import trend_iter29_execution_routing_features as features
    from scripts.research.trend_following import trend_iter29_execution_routing_engine as engine
    from scripts.research.trend_following import trend_iter11_common_beta_convexity_crisis_alpha_replacement as native_options
    records = []
    for did in [*[f'I11-B{i:02}' for i in range(1,6)], *routing['definition_ids']]:
        require(did in selected, 'Special definition was not selected')
        kind = 'option' if did.startswith('I11') else 'routing'
        controls = ['route_permutation'] if did in features.ADAPTIVE_IDS else []
        if did == 'I11-B01': controls = ['BCTRL_call_mirror']
        if did == 'I11-B02': controls = ['BCTRL_roll_delay5']
        scopes = []
        for cohort in selection['cohorts']:
            recent_cohort = cohort['window_id'] in ['recent_bridge','v1_recent']
            if kind == 'option' and cohort['end_date'] > option_end:
                scopes.append(dict(cohort=cohort, status='source_blocked',
                    reason='Dated option execution quotes and margin inputs end at '+option_end+'; captured later raw pages have not established the required dated execution input chain.',
                    evidence_refs=[option_ref, option['proposed_quote_ref']]))
            else:
                scopes.append(dict(cohort=cohort, status='prepared_not_admitted',
                    targets_ref=extended_parent['targets_ref'] if recent_cohort else parent['targets_ref'],
                    context_ref=routing['extended_context_ref'] if recent_cohort else routing['original_context_ref']))
        records.append(dict(definition_id=did, kind=kind, controls=controls, cohorts=scopes,
            original_refs=selected[did]['original_refs'], original_metrics=selected[did].get('original_metrics'),
            symbol_order=parent['execution_policy']['symbol_order']))
    for row in future['records']:
        did = row['definition_id']; require(did in selected, 'Future alias was not selected')
        records.append(dict(definition_id=did, kind='zero_contract_alias', controls=[],
            zero_contract_evidence_ref=future_ref, daily_lot_evidence_ref=row['daily_lot_evidence_ref'],
            parent_package_ref=future['parent_package_ref'], original_refs=selected[did]['original_refs'],
            cohorts=[dict(cohort=c, status='conditional_equivalence_prepared' if c['window_id'] in gate['ready_cohorts'] else 'source_blocked',
                reason=None if c['window_id'] in gate['ready_cohorts'] else
                    'The verified original signed futures targets, dated unit/contract mapping and pointwise zero-contract proof cover the15 original cohorts; the recent extension remains unqualified.',
                evidence_refs=[future_ref, future['unit_repair_ref']]) for c in selection['cohorts']]))
    require(len(records) == 57, 'Special definition count changed')
    code_refs = [ref(folder/Path(__file__).name), ref(features.__file__), ref(engine.__file__), ref(native_options.__file__),
        *[ref(ROOT/'tools'/n) for n in ['trend_option_account.py','trend_option_cash.py','trend_routed_account.py',
                                      'trend_account.py','trend_funded_packages.py','trend_review.py']]]
    fixture_refs = [ref(OUT/'execution-updates-v1/option-account-fixture-v7/fixture.json'),
                    ref(OUT/'execution-updates-v1/routing-fixture-v4/fixture.json')]
    for reference in code_refs: verify_ref(reference, ROOT)
    result = dict(status='special_funded_inputs_prepared_not_admitted', records=records,
        selection_ref=gate['selection_ref'], parent_execution_admission_ref=gate_ref, runtime_ref=gate['runtime_ref'],
        original_parent_record=parent, recent_parent_ref=extended_parent['targets_ref'], option_input_ref=option_ref,
        option_quotes_ref=option['proposed_quote_ref'], routing_input_ref=routing_ref, future_evidence_ref=future_ref,
        source_refs=[routing_ref, recent_ref, option_ref, future_ref], fixture_refs=fixture_refs, code_refs=code_refs,
        seconds=time.perf_counter()-started, data_calls=0, candidate_returns_computed=0,
        boundary='Actual option and routing cash engines preserve original selection/route functions and known source clocks. The zero-futures result is a pointwise empty-position induction on audited parent accounts, not a substituted zero return. Recent derivative source scopes remain N/A; all recent routing accounts restart from cash.')
    write_json(folder/'preparation.json', result)
    print(dict(definitions=len(records), option_definitions=5, routing_definitions=15, zero_contract_definitions=37,
               candidate_returns_computed=0), flush=True)


if __name__ == '__main__': main()
