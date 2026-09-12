"""Bind completed raw source41 evidence and retain the source42 startup failure."""
from copy import deepcopy
from pathlib import Path
import math
import shutil
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
import trend_history_index_financial_capture as capture

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main():
    started = time.perf_counter()
    folder = PREP / 'source41-transition-v1'
    plan_folder = PREP / 'index-financial-source-plan-v3'
    require(not folder.exists() and not plan_folder.exists(), 'source transition already prepared')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    source_id, followup_id = 'TREND-HISTORY-RECENT-SOURCES-41', 'TREND-HISTORY-SOURCE-FOLLOWUP-42'
    source = state['trials'][source_id]
    require(state['lease'] is None and source['status'] == 'completed' and followup_id not in state['trials'], 'source transition state differs')
    old_direction = 'trend-selected-index-financial-source-crosscheck'
    require(state['directions'][old_direction]['status'] == 'proposed', 'expected failed startup proposal absent')
    for reference in state['directions'][old_direction]['history_refs']:
        verify_ref(reference, ROOT)
    previous_ref = ref(PREP / 'index-financial-source-plan-v2/plan.json')
    previous = read_json(verify_ref(previous_ref, ROOT))
    pointer_ref = ref(OUT / 'recent-sources-latest.json')
    pointer = read_json(verify_ref(pointer_ref, ROOT))
    summary_ref = ref(Path(pointer['root']) / 'summary.json')
    require(Path(pointer['root']).parent.name == source_id, 'source transition pointer differs')
    folder.mkdir()
    shutil.copyfile(__file__, folder / Path(__file__).name)
    log, error = OUT / 'source42-20260912.log', OUT / 'source42-20260912.err'
    require('converge the active direction before selecting another' in error.read_text(encoding='utf-8'), 'startup failure reason changed')
    startup_seconds = math.ceil(error.stat().st_mtime - log.stat().st_ctime) + 1
    require(1 <= startup_seconds <= 30, 'startup clock boundary needs explicit inspection')
    for path in [log, error]:
        shutil.copyfile(path, folder / path.name)
    evidence = dict(status='completed_raw_source_phase_and_unregistered_followup_startup', source_trial_id=source_id,
        source_summary_ref=summary_ref, source_bundle=pointer['bundle'], source_usage=source['attempts'][-1]['settled_usage'],
        previous_followup_plan_ref=previous_ref, startup_direction=old_direction, startup_history_refs=state['directions'][old_direction]['history_refs'],
        startup_failure='Source41 trial completed and lease released, while its direction remained active. The new proposed source42 direction could not be selected; no source42 trial, claim or provider request occurred.',
        startup_phase_charge_seconds=startup_seconds, startup_charge_clock='Ceiling of stderr completion minus initial output creation plus one second; preserve raw file timestamps and error separately.',
        provider_calls_during_failed_startup=0, candidate_returns_computed=0,
        transition='Bind the completed raw capture to the same mandate as preparation evidence. This uses the existing version transition; engineering raw-query status is not recast as a positive or negative strategy judgment. Preserve old active/proposed directions as prior-mandate records and keep every budget/usage value.',
        code_ref=ref(folder / Path(__file__).name))
    write_json(folder / 'transition.json', evidence)
    bundle = ledger.store.freeze_tree(folder)
    mandate = deepcopy(ledger.mandate(state))
    mandate['historical_recent_source_capture_ref'] = summary_ref
    mandate['historical_recent_source_transition_ref'] = ref(folder / 'transition.json')
    receipt = ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
        reason='Bind completed source41 raw evidence and its unresolved-source boundary to the same678-definition task before the frozen followup. Prior trial usage, all budget limits, formulas, criteria, samples, execution admission and source42 unexecuted startup evidence are preserved.'))
    receipt_path = OUT / 'source41-mandate-transition-receipt.json'
    require(not receipt_path.exists(), 'source transition receipt exists')
    write_json(receipt_path, receipt)
    after = ledger.status()['state']
    require(after['used'] == state['used'] and ledger.mandate(after)['budget'] == ledger.mandate(state)['budget'], 'source transition changed usage or limits')
    plan_folder.mkdir()
    shutil.copyfile(capture.__file__, plan_folder / Path(capture.__file__).name)
    plan = deepcopy(previous)
    plan.update(code_ref=ref(plan_folder / Path(capture.__file__).name), previous_plan_ref=previous_ref,
        source_refs=[*previous['source_refs'], previous_ref, ref(folder / 'transition.json'), bundle, ref(receipt_path)],
        startup_recovery_ref=ref(folder / 'transition.json'),
        preparation_seconds=previous['preparation_seconds'] + startup_seconds + time.perf_counter() - started,
        boundary=previous['boundary'] + ' Version3 preserves the unregistered startup failure and completed source41 transition. Execution history and direction names include the frozen plan hash so previous source references are never overwritten. The40 requests and provider ceiling are unchanged.')
    require(plan['requests'] == previous['requests'] and plan['max_provider_calls'] == previous['max_provider_calls'], 'startup recovery altered source requests')
    write_json(plan_folder / 'plan.json', plan)
    print(dict(source_usage=evidence['source_usage'], transition_bundle=bundle, plan_ref=ref(plan_folder / 'plan.json'), startup_charge_seconds=startup_seconds), flush=True)


if __name__ == '__main__':
    main()
