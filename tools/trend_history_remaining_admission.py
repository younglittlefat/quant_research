"""Reuse admitted execution sources for recent targets and original controls."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import subprocess
import sys
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref, runtime_identity
from quant_research.core.experiment import canonical_hash
from trend_history_inventory import ref
from trend_history_targets import cohort_targets
from trend_history_batch import FILES
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'
PREP = OUT/'input-preparation-final'


def main(trial_id):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and trial_id not in state['trials'], 'Inspect active or previous trial')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'Prior review pending')
    mandate = ledger.mandate(state)
    parent_ref = read_json(OUT/'corrected-admission37-latest.json')['admission_ref']
    require(parent_ref == mandate['data_admission_ref'], 'Corrected execution source mandate changed')
    parent = read_json(verify_ref(parent_ref, ROOT))
    require(parent['status'] == 'passed' and parent['initial_cash'] == 100000., 'Corrected source admission failed')
    recent_ref = ref(PREP/'recent-funded-workload-v1/preparation.json')
    controls_ref = ref(PREP/'original-control-reconstruction-v3/preparation.json')
    recent, controls = read_json(recent_ref['path']), read_json(controls_ref['path'])
    scope_ref = ref(OUT/'input-finalization/scope-convergence/decision.json')
    scope = read_json(verify_ref(scope_ref, ROOT))
    require(scope['selected_definitions_preserved'] == 678 and scope['no_control_supplement_ledger_change_needed'],
            'Converged execution scope differs')
    require(recent['parent_admission_ref'] == parent_ref and controls['source_admission_ref'] == parent_ref,
            'Prepared targets use different execution sources')
    runtime = read_json(verify_ref(parent['runtime_ref'], ROOT))
    for reference in [*runtime['sources'].values(), parent['independent_audit_ref']]:
        verify_ref(reference, ROOT)
    source_code_refs=[];historical_code_relocations=[]
    for reference in parent['account_code_refs']:
        if ref(reference['path'])!=reference:
            name=Path(reference['path']).name
            require(name in ['trend_option_account.py','trend_family_cash.py'] and name not in FILES,
                'A consumed ETF execution dependency changed',name=name)
            archived=ref(ledger.store.resolve(reference['sha256']))
            require(archived['sha256']==reference['sha256'],'Historical admission code bytes differ')
            historical_code_relocations.append(dict(original_ref=reference,archived_ref=archived,
                reason='Historical source-admission dependency outside the recent ETF worker dependency set; retain original code by immutable NAS hash.'))
            source_code_refs.append(archived)
        else:
            verify_ref(reference,ROOT);source_code_refs.append(reference)
    selection = read_json(verify_ref(parent['selection_ref'], ROOT))
    old_cohorts = [c for c in selection['cohorts'] if c['window_id'] in parent['ready_cohorts']]
    contract = dict(schema='remaining_target_source_reuse.v1', parent_execution_admission_ref=parent_ref,
        runtime_ref=parent['runtime_ref'], recent_workload_ref=recent_ref, original_controls_ref=controls_ref,
        scope_convergence_ref=scope_ref,historical_code_relocations=historical_code_relocations,
        source_audit_reused_ref=parent['independent_audit_ref'], implementation_refs=[ref(__file__),
            ref(ROOT/'tools/trend_history_targets.py'), ref(ROOT/'tools/trend_history_worker.py'),
            ref(ROOT/'tools/trend_account.py')], core_runtime_hash=canonical_hash(runtime_identity()),
        initial_cash=100000., candidate_returns_computed=0,
        boundary='Corrected37 already admitted every reused execution symbol over the full calendar and restored source books from NAS. This checks new target scopes and immutable identities only; it does not repeat source transport accounts or certify old first-vintage/next-day-mask defects.')
    contract_path = OUT/(trial_id+'-contract.json')
    require(not contract_path.exists(), 'Admission contract exists')
    write_json(contract_path, contract)
    search = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'original controls recent sources', '--limit', '4'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    search_path = OUT/(trial_id+'-history.json')
    write_json(search_path, json.loads(search.stdout))
    direction = 'trend-remaining-target-source-reuse'
    ledger.direction(dict(direction_id=direction, mechanism='Admit prepared target scopes using the completed corrected execution source audit',
        difference='Only target and comparison coverage expands; source quotes, events, execution, capital and fixed gates are reused.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='available', first_falsifier='Any source, policy, calendar or identity mismatch blocks the affected scope.',
        priority_reason='Complete the existing678 selected definitions without repeating completed source accounts.',
        memory_query='original controls recent sources', memory_application=contract['boundary'],
        history_refs=[ref(search_path), ref(contract_path), parent_ref],
        reopening=dict(reason='The original selected task includes recent cohorts and applicable controls.', evidence_refs=[recent_ref, controls_ref])))
    ledger.decide(dict(mode='focused', direction_id=direction, reason='Reuse completed source audit for prepared target scopes.',
        next_action='Verify all target/cohort and source bindings, archive the admission, then execute registered research accounts.'))
    ledger.plan(dict(trial_id=trial_id, direction_id=direction, kind='diagnostic', stage='base_reconciliation',
        diagnostic_code_ref=ref(__file__), window=dict(start='2020-08-13', end='2026-09-08'),
        data_refs=[ref(contract_path), recent_ref, controls_ref, scope_ref, parent_ref, *contract['implementation_refs']],
        diagnostic_question='Do prepared recent and control targets retain the admitted source, execution and independent-cohort contract?',
        resources=dict(seconds=1800., data_calls=0, storage_bytes=1073741824),
        expected='Prepared scopes pass; known recent source and original-control reconstruction blocks remain explicit.',
        falsifier='A changed execution input, invalid target or cohort/source gap blocks admission.',
        memory_application=contract['boundary']))
    lease = ledger.claim(trial_id, owner='trend-continuous', lease_seconds=3600)
    root = OUT/trial_id/lease['token']; root.mkdir(parents=True)
    started = time.perf_counter()
    try:
        prepared_folders = [PREP/'recent-funded-workload-v1', PREP/'original-control-inventory-v1',
            PREP/'original-control-reconstruction-v1', PREP/'original-control-reconstruction-v2',
            PREP/'original-control-reconstruction-v3', OUT/'input-finalization/scope-convergence', *[
                PREP/'remaining-original-control-targets-v1'/f'I{i}' for i in [20,30,31,33]]]
        preparation_usage = []
        prep_bundles = []
        for folder in prepared_folders:
            receipts = [p for p in folder.glob('*.json') if p.name in
                        ['preparation.json', 'inventory.json', 'prefix.json', 'failure.json', 'attempt1-failure.json']]
            for path in receipts:
                value = read_json(path)
                preparation_usage.append(dict(receipt_ref=ref(path), seconds=float(value.get('seconds', 0.)),
                                              data_calls=0))
            prep_bundles.append(ledger.store.freeze_tree(folder))
        write_json(root/'preparation-usage.json', preparation_usage)
        calendar = pd.DatetimeIndex(runtime['dates'])
        gates = {}
        for kind, workload, cohorts in [('recent', recent, recent['cohorts'])]:
            records = [r for r in workload['records'] if r['role'] == 'candidate' or r['definition_id'].startswith('equal-gross:')]
            for row in {r['policy_hash']: r for r in records}.values():
                require(set(row['execution_policy']['symbol_order']) <= set(parent['ready_symbols']), 'Target pool has an unadmitted source')
                for cohort in cohorts:
                    frame, decisions = cohort_targets(row, cohort, calendar, ROOT)
                    require(frame.notna().all().all() and len(decisions) > 0, 'Target cohort is incomplete')
            manifest_path = root/(kind+'-policies.json')
            write_json(manifest_path, dict(records=records))
            ready = sorted({r['definition_id'] if r['role'] == 'candidate' else r['parent'] for r in records})
            gate = dict(status='passed', initial_cash=100000., parent_execution_admission_ref=parent_ref,
                selection_ref=parent['selection_ref'], runtime_ref=parent['runtime_ref'],
                policy_manifest_ref=ref(manifest_path), ready_definition_ids=ready,
                ready_cohorts=[c['window_id'] for c in cohorts], account_code_refs=source_code_refs,
                historical_code_relocations=historical_code_relocations,
                reused_source_audit_ref=parent['independent_audit_ref'], admission_contract_ref=ref(contract_path),
                scope_convergence_ref=scope_ref, prepared_optional_controls_executed=False,
                workload_ref=recent_ref if kind == 'recent' else controls_ref, boundary=contract['boundary'])
            write_json(root/(kind+'-admission.json'), gate)
            gates[kind] = ref(root/(kind+'-admission.json'))
            ledger.heartbeat(lease['token'], lease_seconds=3600)
        write_json(root/'summary.json', dict(status='passed', gates=gates, candidate_returns_computed=0))
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=dict(status='passed', gates=gates, candidate_returns_computed=0), evidence_refs=[bundle, *prep_bundles]),
            usage=dict(seconds=time.perf_counter()-started + sum(r['seconds'] for r in preparation_usage), data_calls=0,
                storage_bytes=sum(p.stat().st_size for folder in [root, *prepared_folders] for p in folder.rglob('*') if p.is_file())),
            reflection=dict(observed='All prepared target/cohort scopes retain the corrected admitted execution sources.',
                explanation=contract['boundary'], next_action='Run recent candidates and primary comparisons; retain optional controls as unexecuted prepared evidence.',
                memory_application='Keep source blocks and old clock failures; target admission is not candidate efficacy.'))
        write_json(OUT/'remaining-admission-latest.json', dict(trial_id=trial_id, root=str(root), gates=gates, bundle=bundle))
        current = deepcopy(ledger.mandate(ledger.status()['state']))
        current['historical_remaining_admission_refs'] = gates
        ledger.revise(dict(mandate=current, authorization_ref=current['requirements_ref'],
            reason='Bind prepared recent/control target scopes to reused corrected execution admission, preserving all budgets, source blocks and completed accounts.'))
        print(json.dumps(gates), flush=True)
    except BaseException as exc:
        write_json(root/'failure.json', dict(type=type(exc).__name__, reason=str(exc), candidate_returns_computed=0))
        ledger.store.freeze_tree(root)
        ledger.fail(lease['token'], kind='implementation', reason=str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--trial', required=True)
    main(parser.parse_args().trial)
