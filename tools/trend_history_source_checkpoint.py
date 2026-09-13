"""Archive source corrections, reflect the stopped batch and retain all charges."""
from copy import deepcopy
from pathlib import Path
import json

from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.adapters.storage import read_json, write_json
from trend_capital_admission import archived_references
from trend_history_inventory import ref


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / 'artifacts/trend-history-capital-v1'
    prep = out / 'input-preparation'
    checkpoint = out / 'source-stop-checkpoint.json'
    assert not checkpoint.exists()
    ledger = MySQLResearchLedger('trend_following', workspace=root)
    state = ledger.status()['state']
    trial = 'TREND-HISTORY-REST-34'
    assert state['lease'] is None and state['trials'][trial]['outcome']['kind'] == 'data'
    audit = read_json(prep / 'halt-all-completed-account-audit-v1/audit.json')
    baseline = read_json(prep / 'halt-baseline-account-audit-v1/audit.json')
    assert audit['accounts'] == 26190 and audit['forbidden_opening_fills'] == 2055
    assert baseline['accounts'] == 204 and baseline['forbidden_opening_fills'] == 25
    progress = read_json(out / trial / '614a0341fd9e42c0ba925331515bd767/progress.json')
    assert progress['completed_unique_policies'] == 575
    failure = out / trial / '614a0341fd9e42c0ba925331515bd767/failure.json'
    write_json(failure, dict(type='verified_source_clock_failure', reason=state['trials'][trial]['outcome']['reason'],
                            progress=progress, stop_receipt_ref=ref(prep / 'halt-source-stop-v1/stop.json'),
                            audit_ref=ref(prep / 'halt-all-completed-account-audit-v1/audit.json'),
                            preserve_charged_resources=state['trials'][trial]['resources']))
    print('Archiving all completed independent source preparations and stopped-batch receipts.', flush=True)
    preparation_bundle = ledger.store.freeze_tree(prep)
    stopped_bundle = ledger.store.freeze_tree(failure.parent)
    report = root / 'reports/trend-history-capital-v1/source-correction-review.md'
    obj = ledger.store.stage_object(report)
    obj['sources'] = ['quant-research:reports/trend-history-capital-v1/source-correction-review.md']
    ledger.store.register_objects([obj])
    evidence = [preparation_bundle, stopped_bundle, ref(report)]
    for item in [trial, 'TREND-HISTORY-PILOT-33', 'TREND-CAPITAL-VALIDATION-22']:
        ledger.reflect(dict(trial_id=item,
            observed='Recovered exchange halt evidence contradicts prior opening execution. Historical package audit: 2055 forbidden fills in26190 accounts; T22 Base:25 forbidden fills in204 comparison accounts.',
            explanation='Source day-open is the first actual trade after10:30 on these days, not a09:30 executable quote. Cash/share arithmetic alone did not detect this source-clock defect. Stop further old-source computation and preserve every completed or partial account.',
            next_action='Admit corrected halt intervals and sources, recompute the common Base and affected accounts, and continue all678 selected definitions and17 cohorts under the unchanged statistical plan.',
            memory_application='No strategy loss is inferred from a source failure; old results, failed budgets, capital identities, formulas and already-viewed samples remain recorded.',
            asset_attribution={'source_failure_by_symbol': audit['forbidden_by_symbol'], 'audit_ref': ref(prep / 'halt-all-completed-account-audit-v1/audit.json')},
            regime_attribution={'audit_ref': ref(prep / 'halt-all-completed-account-audit-v1/audit.json'), 'boundary': 'Known announcement dates and overlapping cohorts; not independent economic evidence.'},
            bad_windows={'halt_touched_historical_accounts': audit['affected_accounts'], 'halt_touched_baseline_accounts': baseline['affected_accounts']},
            concentration='Economic concentration judgments do not repair a forbidden fill; preserved old metrics remain under their source identity.',
            information_clock='Explicit09:30 versus10:30 interval correction. Original future-availability masks, first-publication limits and I29 routing-clock defect remain distinct.',
            control_findings={'baseline_forbidden_fills': baseline['forbidden_opening_fills'], 'action': 'Correct common Base before reuse.'},
            failure_boundary='No new candidate return or promotion. T34 is data-blocked, T33/T22 retain their original completed status and append this source qualification correction.',
            learning_refs=evidence))
    state = ledger.status()['state']
    mandate = deepcopy(ledger.mandate(state))
    before_used = deepcopy(state['used'])
    prior_budget = deepcopy(mandate['budget'])
    relocations = []
    mandate = archived_references(mandate, ledger.store, relocations)
    mandate['budget'] = dict(trials=96, attempts=128, seconds=172800., data_calls=2000, storage_bytes=68719476736)
    mandate['plan_allocation'] = dict(engineering=52, research=44)
    early = read_json(prep / 'early-source-metadata-v1/inventory.json')
    mandate['constraints']['assets'] = sorted(set(mandate['constraints']['assets']) | set(early['symbols']))
    mandate['historical_source_correction_ref'] = ref(report)
    mandate['historical_source_preparation_bundle'] = preparation_bundle
    ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
                       reason='Complete the same user-authorized678-definition/17-cohort capital task after a verified source-clock failure. Extend resources to96 plans/128 attempts/172800 seconds/2000 source requests/64GiB and52 engineering/44 research plans; include only symbols already frozen in the selected early definitions. All previous usage and failed reservations remain charged. No new mechanism, threshold, sample or future confirmation. Old source admission is superseded only after the next explicit source and execution acceptance.'))
    after = ledger.status()['state']
    assert after['used'] == before_used and after['lease'] is None
    write_json(checkpoint, dict(preparation_bundle=preparation_bundle, stopped_bundle=stopped_bundle,
                               report_ref=ref(report), prior_budget=prior_budget, budget=mandate['budget'],
                               used_preserved=before_used, reference_relocations=relocations,
                               source_admission_pending=True, candidate_returns_computed=0))
    obj = ledger.store.stage_object(checkpoint)
    obj['sources'] = ['quant-research:artifacts/trend-history-capital-v1/source-stop-checkpoint.json']
    ledger.store.register_objects([obj])
    print(json.dumps(dict(status='archived_and_reflected', checkpoint_ref=ref(checkpoint), budget=mandate['budget']), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
