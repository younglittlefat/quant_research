"""Revise only resources for the existing678-definition user-authorized task."""
from copy import deepcopy
from pathlib import Path
import argparse
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_capital_admission import archived_references
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def prepare(path):
    require(not path.exists(), 'resource proposal already exists')
    plan_ref = ref(PREP / 'recent-source-request-plan-v4.json')
    source = read_json(verify_ref(plan_ref, ROOT))
    workload_ref = ref(PREP / 'early-funded-workload-v3/preparation.json')
    early = read_json(verify_ref(workload_ref, ROOT))
    phases = dict(source_acquisition=source['max_seconds'], early_interface_admission=5400,
        early_funded_accounts=43200, remaining_feature_admissions=14400,
        recent_etf_accounts_and_recovered_targets=17280, derivative_routing_native_accounts=28800,
        final_cross_workspace_archive_review=7200)
    require(early['counts']['definitions'] == 130, 'early workload changed')
    body = dict(status='resource_proposal_not_applied', code_ref=ref(__file__),
        requirement_ref=ref(ROOT / 'docs/trend-history-capital-requirement.md'),
        source_plan_ref=plan_ref, early_workload_ref=workload_ref,
        target_budget=dict(trials=96, attempts=128, seconds=259200., data_calls=8000, storage_bytes=103079215104),
        remaining_phase_time_bounds=phases, remaining_phase_seconds=sum(phases.values()),
        source_calls_reserved=source['max_provider_calls'] + source['already_incurred_preparation_data_calls'],
        early_workload_counts=early['counts'],
        evidence='The previous928 remaining data calls cannot reserve the5096 now identified source operations. The funded early workload contains1853 native and614 hold sleeve groups, with17 cohorts and3 paths; these are computation/controls within the original130 definitions. Other original source/contract interfaces and archival acceptance remain.',
        scope='Same frozen678 definitions,100000CNY,17 independently initialized cohorts,3 cost/execution paths, actual daily deployed Base and applicable controls. No new mechanism, statistical threshold, sample or future confirmation.',
        authorization='The existing user requirement expressly authorizes resources proportional to the selected definitions and actual execution cost in the same ledger, preserving all prior consumption.',
        boundaries=['Time and call counts are hard execution bounds, not predicted completion times.',
            'Keep96 total trial plans and128 attempts. Increase only compute, source and archive limits from48hours/2000calls/64GiB to72hours/8000calls/96GiB.',
            'All prior charges and failed reservations remain exactly unchanged; unused reservations are handled only by their own existing trial completion.',
            'Apply only after batch40 has completed and its required reflection is recorded; no active lease or pending execution may exist.'],
        candidate_returns_computed=0)
    write_json(path, body)
    print(json.dumps(dict(proposal_ref=ref(path), phase_seconds=sum(phases.values()), source_calls=body['source_calls_reserved'])), flush=True)


def apply(path):
    proposal = read_json(path)
    verify_ref(proposal['code_ref'], ROOT)
    for key in ['requirement_ref', 'source_plan_ref', 'early_workload_ref']:
        verify_ref(proposal[key], ROOT)
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None, 'finish the active lease first')
    prior = state['trials']['TREND-HISTORY-CORRECTED-BATCH-40']
    require(prior['status'] == 'completed' and prior.get('reflection') and not prior['reflection'].get('pending'), 'batch40 completion and review required')
    require(not any(t['status'] in ['planned', 'retryable', 'running'] for t in state['trials'].values()), 'pending trial remains')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'prior review remains pending')
    mandate = deepcopy(ledger.mandate(state))
    require(mandate['requirements_ref']['sha256'] == proposal['requirement_ref']['sha256'], 'task authorization identity changed')
    require(not mandate.get('historical_remaining_resource_revision_ref'), 'resource revision already applied')
    before_used = deepcopy(state['used'])
    before_budget = deepcopy(mandate['budget'])
    relocations = []
    mandate = archived_references(mandate, ledger.store, relocations)
    require(proposal['target_budget']['trials'] == before_budget['trials'] and
        proposal['target_budget']['attempts'] == before_budget['attempts'], 'plan or attempt limits must not increase')
    require(all(proposal['target_budget'][key] >= value for key, value in before_budget.items()), 'resource proposal lowers a prior bound')
    mandate['budget'] = proposal['target_budget']
    mandate['historical_remaining_resource_revision_ref'] = ref(path)
    bundle = ledger.store.freeze_tree(path.parent)
    mandate['historical_remaining_resource_revision_bundle'] = bundle
    ledger.revise(dict(mandate=mandate, authorization_ref=proposal['requirement_ref'],
        reason='Same authorized678-definition/17-cohort100000CNY task: actual variable-table source gaps require5096 reserved data operations, and the original early funded portfolios require2467 sleeve groups. Extend only compute/source/archive limits to72hours/8000calls/96GiB; retain96 plans/128 attempts, all spent resources, every failure, formulas, thresholds and statistical exposure.'))
    after = ledger.status()['state']
    require(after['used'] == before_used and after['lease'] is None, 'prior consumption or lease changed')
    receipt = path.parent.parent / 'remaining-resource-revision-receipt.json'
    require(not receipt.exists(), 'revision receipt already exists')
    write_json(receipt, dict(status='applied', proposal_ref=ref(path), proposal_bundle=bundle,
        prior_budget=before_budget, new_budget=proposal['target_budget'], unchanged_usage=before_used,
        reference_relocations=relocations, active_version=after['active_version'], candidate_returns_computed=0))
    obj = ledger.store.stage_object(receipt)
    obj['sources'] = ['quant-research:artifacts/trend-history-capital-v1/remaining-resource-revision-receipt.json']
    ledger.store.register_objects([obj])
    print(json.dumps(dict(status='applied', receipt_ref=ref(receipt), budget=proposal['target_budget'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'apply'])
    parser.add_argument('--proposal', required=True)
    args = parser.parse_args()
    (prepare if args.action == 'prepare' else apply)(Path(args.proposal))
