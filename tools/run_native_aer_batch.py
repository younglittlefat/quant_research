"""Root input assembly for the qualified src batch stages; NAS outputs only."""
import argparse
import ast
from contextlib import ExitStack, contextmanager
from copy import deepcopy
import json
import os
import re
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard


def read(ref):
    # Original public session APIs return path/SHA. Promote their verified
    # bytes for strict stage transport without rewriting the original ref or
    # relaxing pinned(), path identity, or any declared field.
    if type(ref) is dict and set(ref) == {'path', 'sha256'}:
        strict = reference(ref['path'])
        assert all(strict[key] == value for key, value in ref.items())
        ref = strict
    return read_json(pinned(ref))


def preserve_exact_review_bytes(path, value, *, compact=False):
    """The unchanged producer must reproduce every byte before reuse."""
    from quant_research.adapters.storage import json_value
    expected=json.dumps(json_value(value),ensure_ascii=False,sort_keys=True,
        indent=None if compact else 2,separators=(',',':') if compact else None,
        allow_nan=False).replace('\n',os.linesep).encode('utf-8')
    path=Path(path)
    assert path.is_file() and path.read_bytes()==expected, 'existing review differs from unchanged original producer'


def removed_external_process_guard(policy_ref):
    """Apply the explicit user flow policy without inspecting other tasks."""
    policy = read(policy_ref)
    assert policy['schema'] == 'user_removed_external_process_guard_v1' and policy['author'] == '/root'
    assert policy['external_process_guard_enabled'] is False
    assert policy['scan_processes'] is policy['wait_for_external_exit'] is policy['require_PID_receipts'] is False
    assert policy['financial_and_CAS_gates_unchanged'] is True
    pinned(policy['user_instruction_ref'])
    return SimpleNamespace(configure_inspected_receipt=lambda obsolete_ref: None,
        no_financial_process=lambda: [], UnexpectedPythonProcessError=RuntimeError)


@contextmanager
def removed_process_guard_scope(policy_ref):
    """Use the same explicit user flow policy in Root's isolated validators."""
    guard = removed_external_process_guard(policy_ref)
    original = StageContext.module

    def module(context, name):
        return guard if name == 'guard' else original(context, name)

    with patch.object(StageContext, 'module', module):
        yield guard


def saved_M_read_input(cell, saved_ref, current):
    """Check Root's transport against the unchanged registered M identity."""
    from quant_research.core.experiment import canonical_hash
    saved = read(saved_ref)
    assert saved['status'] == 'completed' and saved['delivery_comparison_id'] == cell['comparison_id']
    expected = {**cell['native'], **cell['true_Base']}
    actual = {role: {key: row[key] for key in ('account_id', 'identity')}
              for role, row in {**saved['accounts'], **saved['base_accounts']}.items()}
    assert actual == expected
    result_path = pinned(saved_ref)
    plan_path = result_path.parents[2]/'plan.json'
    plan = read_json(plan_path)
    assert plan == read(cell['plan_ref']) and canonical_hash(plan) == saved['plan_id']
    plan_ref = reference(plan_path)
    registered = [row for row in current.get('campaigns', [])
                  if row['plan_ref']['sha256'] == plan_ref['sha256']]
    assert len(registered) == 1 and all(plan_ref[key] == value
        for key, value in registered[0]['plan_ref'].items()), 'original registered M path/SHA required'
    return result_path, registered[0]['plan_ref']


def saved_N_import_preflight(ctx):
    """Fail once before reading any saved tail if its frozen imports are absent."""
    import importlib.util
    import sys
    before = list(sys.path)
    with ctx.import_paths(ctx.stage.get('python_paths', ())):
        module = importlib.util.find_spec('aer_period_provider')
        assert module is not None and module.origin and Path(module.origin).is_file(), \
            'original aer_period_provider import path absent from frozen stage spec'
        origin = reference(module.origin)
    assert sys.path == before
    return dict(status='passed_original_provider_import_paths', module_ref=origin,
                paths=ctx.stage.get('python_paths', ()), financial_calls=0)


def preload_original_aer(financial_source_check_ref):
    """Load the declared live economic module before frozen factories import it.

    provider_dependencies already reuses an imported module only when its
    bytes match the frozen declaration. Preloading preserves the original
    strict function-object check; it does not replace or project any method.
    """
    from quant_research.lanes import aer_actual
    actual=reference(aer_actual.__file__)
    rows=[row for row in read(financial_source_check_ref)['files']
        if Path(row['path']).resolve()==Path(aer_actual.__file__).resolve()]
    assert len(rows)==1 and actual['sha256']==rows[0]['baseline_sha256']
    assert Path(aer_actual.__file__).resolve().is_relative_to(Path.cwd()/'src')
    return dict(status='passed_original_live_AER_module_preload',module_ref=actual,
        gate_weakened=False,financial_code_changed=False)


def source_readiness_preflight(q):
    """Keep original per-provider Source STOPs outside a new-account batch."""
    from quant_research.continuity.models import period_aer_source_readiness
    proof = read(q['source_readiness_ref'])
    assert proof['status'] == 'passed' and proof['all_fields_exact'] is True
    assert proof['B_entry_ref'] == reference(period_aer_source_readiness.__file__)
    assert proof['production_writes'] == proof['financial_calls'] == proof['new_closed'] == 0
    request = read(reference(Path(proof['B_ref']['path']).parent.parent/'request-B.json'))
    assert q['cohort'] == request['cohort'] and q['window'] == request['window']
    ready = read(proof['ready_queue_ref'])
    assert ready['Source_adopted'] is False and ready['financial_calls'] == 0
    assert ready['source_classification_ref'] == proof['B_ref']
    rows = {row['item']:row for row in ready['cells']}
    assert len(rows) == len(ready['cells']) and set(q['items']) <= set(rows)
    assert all(rows[item]['status'] == 'original_source_prepared_pending_full_admission' for item in q['items'])
    if q.get('source_extension_ref'):
        extension = read(q['source_extension_ref'])
        assert not extension['failures'] and set(extension['accepted']) <= set(rows)
    return dict(status='passed_original_source_readiness', cells=len(q['items']),
        proof_ref=q['source_readiness_ref'], Source_adopted=False, financial_calls=0)


def check_code_boundary(policy_ref, workspace):
    """Reject late C1/C2/C3 regressions before constructing a writer or gate."""
    policy = read(policy_ref)
    assert policy['schema'] == 'Root_round13_code_boundary_policy_v1' and policy['author'] == '/root'
    workspace = Path(workspace).resolve()
    git = lambda *args: subprocess.check_output(['git', *args], cwd=workspace, text=True).splitlines()
    changed = git('diff', '--name-only', policy['migration_commit'], '--', 'tools/research')
    assert not any(Path(name).suffix.lower() in ('.py', '.ps1') for name in changed), 'C1 research script drift'
    added = git('diff', '--name-only', '--diff-filter=A', policy['round13_base'])
    added += git('ls-files', '--others', '--exclude-standard')
    assert not any(re.search(r'_v[0-9]+\.(py|ps1)$', name, re.I) for name in added), 'C2 versioned script'
    financial = {Path(row['path']).resolve() for row in read(policy['financial_source_check_ref'])['files']}
    allowed = {}
    for row in policy['exact_literal_exceptions']:
        file = pinned(row['file_ref']).resolve()
        assert file.is_relative_to(workspace/'src/quant_research/continuity/models')
        proof = read(row['authorization_ref'])
        if row['kind'] == 'frozen_old_code':
            assert file not in financial, 'Financial38 cannot receive a code identity exception'
            assert row['authorization_basis'] in ('Round13 section32', 'Round13 section33')
        else:
            assert row['kind'] == 'authorization_JSON_hash'
            assert row['literals'] == [row['authorization_ref']['sha256']]
        assert proof and str(file) not in allowed
        allowed[str(file)] = set(row['literals'])
    counts = {}
    for file in (workspace/'src/quant_research/continuity/models').glob('*.py'):
        literals = {node.value for node in ast.walk(ast.parse(file.read_text(encoding='utf-8-sig')))
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and re.fullmatch('[a-fA-F0-9]{64}', node.value)}
        assert literals == allowed.pop(str(file.resolve()), set()), 'C3 unbound code/hash literal: '+str(file)
        if literals:
            counts[str(file)] = len(literals)
    assert not allowed
    assert (workspace/'AGENTS.md').stat().st_size <= 16384, 'C7 contract oversized'
    assert (workspace/'reports/native-period-status.json').stat().st_size < 10000
    return dict(status='passed_Round13_code_boundary', literal_counts=counts, policy_ref=policy_ref)


def retained_blocked_input(row,cid):
    """Read a terminal observation without granting any redispatch permission."""
    assert row['status']=='blocked' and row['comparison_id']==cid
    original=read(row['result_ref'])
    assert original['delivery_comparison_id']==cid
    assert original.get('status') in ('STOP','blocked') or (
        original.get('status') is None
        and original.get('stage') in ('batch_M_N','saved_N_input_recovery')
        and original.get('error_type') in ('EvidenceError','AssertionError')
        and original.get('automatic_retry') is False
        and original.get('completed_accounts_preserved') is True
        and isinstance(original.get('error'),str))
    return original


def binding_inventory_cells(frozen, jobs, body):
    """Retain every appended historical comparison, using its registered plan."""
    from quant_research.core.experiment import canonical_hash
    cells={cell['comparison_id']:cell for cell in frozen['cells']}
    expected=set(jobs['comparisons'])
    assert set(cells)<=expected
    registered={row['comparison_id']:row for row in body['comparisons']}
    for cid in expected-set(cells):
        if cid in registered:
            spec=registered[cid]
            assert spec['kind']=='campaign'
            original_ref=spec['plan_ref']
            strict_ref=reference(original_ref['path'])
            assert all(strict_ref[key]==value for key,value in original_ref.items()), \
                'registered plan path/SHA changed'
            cell=dict(item=spec['item_id'],comparison_id=cid,plan_ref=strict_ref)
        else:
            assert not any(row.get('comparison_id')==cid for row in body['deliveries']), \
                'delivery has no registered comparison'
            entry=jobs['comparisons'][cid]
            job_ref=next(iter(entry['jobs'].values()))
            producer=read(reference(Path(job_ref['path']).parent/'result.json'))
            candidates=[row for row in producer['cells'] if row['comparison_id']==cid]
            assert len(candidates)==1 and candidates[0]['pool_inventory']==entry
            previous=read(read(producer['binding_ref'])['jobs_ref'])
            assert previous['comparisons'][cid]==entry
            cell=deepcopy(candidates[0])
        plan=read(cell['plan_ref'])
        assert len(plan['experiments'])==1 and plan['experiments'][0]['item_id']==cell['item']
        assert cid=='campaign:'+canonical_hash(plan)+':'+cell['item']
        cells[cid]=cell
    assert set(cells)==expected
    for cid in expected & set(registered):
        completed=[row for row in body['deliveries'] if row.get('comparison_id')==cid
            and row['status']=='completed' and row.get('economic_review_ref')]
        if completed:
            assert len(completed)==1
        else:
            stopped=[row for row in body['deliveries'] if row.get('comparison_id')==cid and row['status']=='blocked']
            assert len(stopped)==1, 'original appended comparison is not terminal'
            retained_blocked_input(stopped[0],cid)
    return cells


def restore_binding_input(q, ledger, root, check_guard):
    """Assemble runtime-only inputs for the unchanged original v3/recover APIs.

    Terminal failed comparisons remain STOP and are not made dispatchable by
    this metadata association. Their original jobs and financial bytes stay
    frozen, just as completed jobs do. New comparisons use the current runtime.
    """
    from quant_research.adapters.performance_gate import DispatchBlocked
    from quant_research.continuity import session, provider_binding
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.core.experiment import canonical_hash
    runtime=runtime_identity()
    frozen=read(q['preparation_ref'])
    worker=read(q['saved_worker_validation_ref'])
    delivery=read(q['saved_delivery_validation_ref'])
    assert worker['status']=='passed_saved_original_worker_runtime' and worker['current_runtime']==runtime
    assert worker['financial_replays']==worker['PUBLIC_calls']==worker['production_Gate_mutations']==0
    assert delivery['status']=='passed' and delivery['full_NI_audit_and_financial_review_exact']
    status=ledger.status()
    with session.readonly_session_reads():
        body,_,revision=session.load_session(ledger,state=status['state'],materialize_accounts=False)
    assert body['provider_execution_ref']==frozen['binding_ref']
    assert status['state']['active_version']==q['Source']
    assert status['state']['versions'][q['Source']]['runtime']==runtime
    assert not body.get('pending') and not status['state'].get('lease')
    old,pool,jobs=provider_binding.load_binding(frozen['binding_ref'],Path.cwd(),lane=body['lane'])
    assert pool.core['runtime']!=runtime
    # Validate the whole append inventory before any Gate/version mutation.
    cells=binding_inventory_cells(frozen,jobs,body)
    def save(name,value):
        path=root/name
        if path.exists():
            assert q.get('retained_gate_phase_ref') and canonical_hash(read_json(path))==canonical_hash(value), \
                'retained Root metadata differs; do not overwrite'
            return reference(path)
        write_json(path,value)
        return reference(path)
    if q.get('retained_gate_phase_ref'):
        retained=read(q['retained_gate_phase_ref'])
        assert retained['schema']=='Root_retained_runtime_binding_gate_phase_v1' and retained['author']=='/root'
        assert retained['old_binding_ref']==frozen['binding_ref'] and retained['actual_runtime']==runtime
        assert read(retained['before_body_ref'])==body
        binding_ref=retained['binding_ref']
        binding=read(binding_ref)
        profile=read(binding['profile_ref'])
        assert read(profile['execution_ref'])=={**deepcopy(pool.core),'runtime':runtime}
        assert binding['jobs_ref']==old['jobs_ref']
        transitions=retained['gate_transitions']
        assert len(transitions)==len(profile['groups'])+1
        # The original repair validator below rechecks every recovered Gate,
        # baseline, counter, byte prefix and unchanged financial job.
        return finish_runtime_binding_input(q,ledger,root,check_guard,runtime,frozen,old,pool,jobs,
            status,body,revision,cells,binding_ref,retained['change_ref'],transitions,save)
    save('before-compact-body.json',body)
    core={**deepcopy(pool.core),'runtime':runtime}
    assert {k:v for k,v in core.items() if k!='runtime'}=={k:v for k,v in pool.core.items() if k!='runtime'}
    core_ref=save('core.json',core)
    groups={}
    for name,group in [*pool.envelope['groups'].items(),('delivery',old['closure_group'])]:
        acceptance=deepcopy(read(group['acceptance_ref']))
        acceptance.update(entry_version=core_ref['sha256'],current_Source_version=q['Source'],
            saved_worker_validation_ref=q['saved_worker_validation_ref'],
            saved_delivery_validation_ref=q['saved_delivery_validation_ref'],
            scope='Original cached worker and saved review exact; runtime-only original recovery. No old STOP is waived.')
        groups[name]={**group,'acceptance_ref':save(name+'-acceptance.json',acceptance)}
    profile={**deepcopy(pool.envelope),'execution_ref':core_ref,
        'output_root':str(root/'workers'),'groups':{k:v for k,v in groups.items() if k!='delivery'}}
    profile_ref=save('profile.json',profile)
    closure={**groups['delivery'],'entry_version':core_ref['sha256'],'output_root':str(root/'deliveries')}
    binding={**old,'profile_ref':profile_ref,'closure_group':closure}
    binding_ref=save('binding.json',binding)
    change_ref=save('change.json',dict(author='/root',schema='Root_original_v3_runtime_only_input_v1',
        previous_binding_ref=frozen['binding_ref'],next_binding_ref=binding_ref,
        technical_result_ref=q['technical_result_ref'],saved_worker_validation_ref=q['saved_worker_validation_ref'],
        saved_delivery_validation_ref=q['saved_delivery_validation_ref'],
        old_jobs_unchanged=True,financial_replays=0,old_blocked_remain_blocked=True))
    transitions=[]
    for name,group in groups.items():
        gate=pool.gate
        folder=gate._folder(group['lane'],group['comparable_key'])
        state=gate._load(folder)['state']
        assert not state['pending']
        if state['block'] is not None:
            from quant_research.continuity.batch_policy import speed_only, record_flow
            assert speed_only(state['block']['reason']), 'correctness/unknown Gate block remains STOP'
            record_flow(state['block']['reason'], phase='runtime_binding_continuation',
                lane=group['lane'], comparable_key=group['comparable_key'],
                retained_original_block=deepcopy(state['block']))
        samples=([dict(wall_seconds=delivery['wall_seconds'],evidence_ref=q['saved_delivery_validation_ref'])]
            if name=='delivery' else [dict(wall_seconds=row['wall_seconds'],evidence_ref=row['worker_result']['clock_ref'])
                for row in worker['results'] if row['model_key']==name])
        assert samples
        check_guard()
        try:
            gate.reserve(group['lane'],group['comparable_key'],'runtime-only-input-'+name,core_ref['sha256'],
                cell_id='runtime-only-input-'+name,pilot=True,max_inflight=closure['max_inflight'] if name=='delivery' else core['max_workers'])
        except DispatchBlocked as error:
            assert str(error)=='entry_version_drift'
        else:
            raise AssertionError('original version drift STOP was not reached')
        before={}
        for filename,field in (('state.json','before_state_ref'),('events.jsonl','before_events_ref'),('completed.jsonl','before_index_ref')):
            target=root/(name+'-before-'+filename)
            with target.open('xb') as stream:
                stream.write((folder/filename).read_bytes())
            before[field]=reference(target)
        blocked=gate._load(folder)['state']
        common=dict(lane=group['lane'],comparable_key=group['comparable_key'],
            stage='research_delivery' if name=='delivery' else group['stage'],block_id=blocked['block']['id'],
            old_entry_version=pool.entry_version,new_entry_version=core_ref['sha256'])
        repair_ref=save(name+'-repair.json',dict(schema='performance_gate_repair_v1',**common,
            repair_id='runtime-only-'+core_ref['sha256'][:12]+'-'+name,change_ref=change_ref,new_acceptance_ref=group['acceptance_ref']))
        sample_refs=[]
        for i,sample in enumerate(samples):
            sid='runtime-only-'+name+'-'+str(i)
            evidence=save(name+'-sample-'+str(i)+'.json',dict(schema='performance_gate_validation_sample_v1',
                lane=group['lane'],comparable_key=group['comparable_key'],stage=common['stage'],
                entry_version=core_ref['sha256'],sample_id=sid,wall_seconds=sample['wall_seconds'],status='completed',
                correctness_passed=True,observation_complete=True,measured_evidence_ref=sample['evidence_ref'],normal_dispatch_sample=False))
            sample_refs.append(dict(sample_id=sid,wall_seconds=sample['wall_seconds'],evidence_ref=evidence))
        validation_ref=save(name+'-validation.json',dict(schema='performance_gate_validation_v1',**common,
            repair_ref=repair_ref,correctness_passed=True,observation_complete=True,limited_validation=True,
            performance_recovered=True,bounded_pilot_only=blocked['baseline'] is None,samples=sample_refs))
        decision=gate.recover(group['lane'],group['comparable_key'],repair_ref=repair_ref,validation_ref=validation_ref)
        assert decision['allowed'] and not decision['pending_count']
        transitions.append(dict(comparable_key=group['comparable_key'],**before,transition_ref=validation_ref))
    return finish_runtime_binding_input(q,ledger,root,check_guard,runtime,frozen,old,pool,jobs,
        status,body,revision,cells,binding_ref,change_ref,transitions,save)


def finish_runtime_binding_input(q,ledger,root,check_guard,runtime,frozen,old,pool,jobs,
        status,body,revision,cells,binding_ref,change_ref,transitions,save):
    """Complete only the unexecuted binding tail; no repeated Gate recovery."""
    from quant_research.continuity import session,provider_binding
    from quant_research.core.experiment import canonical_hash
    registered={row['comparison_id']:row for row in body['comparisons']}
    links,carried,resumes=[],{},{}
    for cid,entry in jobs['comparisons'].items():
        cell=cells[cid]
        tag=cell['item']+'-'+canonical_hash(cid)[:12]
        link=dict(old_comparison_id=cid,new_comparison_id=cid,old_plan_ref=cell['plan_ref'],new_plan_ref=cell['plan_ref'],failure_ref=None)
        if cid in registered:
            spec=registered[cid]
            completed=[row for row in body['deliveries'] if row.get('comparison_id')==cid and row['status']=='completed' and row.get('economic_review_ref')]
            if completed:
                assert len(completed)==1
                carried[cid]=save(tag+'-completed-carry.json',dict(schema='native_completed_binding_carry_v1',author='/root',
                    old_binding_ref=frozen['binding_ref'],new_binding_ref=binding_ref,comparison_id=cid,
                    workload_ref=spec['workload_ref'],delivery=completed[0]))
            else:
                stopped=[row for row in body['deliveries'] if row.get('comparison_id')==cid and row['status']=='blocked']
                assert len(stopped)==1
                original=retained_blocked_input(stopped[0],cid)
                link['failure_ref']=save(tag+'-closed-workload-failure.json',dict(
                    schema='Root_original_blocked_workload_association_v1',author='/root',status='blocked',
                    delivery_comparison_id=cid,workload_ref=spec['workload_ref'],original_delivery=stopped[0],
                    original_failure_ref=stopped[0]['result_ref'],financial_gate_waiver=False,automatic_retry=False))
                resumes[cid]=save(tag+'-retained-saved-M-association.json',dict(
                    schema='Root_terminal_saved_M_binding_association_v1',author='/root',status='blocked',
                    original_comparison_id=cid,comparison_id=cid,original_binding_ref=frozen['binding_ref'],
                    repaired_binding_ref=binding_ref,original_jobs=entry,original_failure_ref=stopped[0]['result_ref'],
                    original_M_result_ref=original.get('original_production_M_result_ref'),
                    dispatchable=False,boundary='Terminal preservation only; original full saved-resume checks still required for any future dispatch.'))
        links.append(link)
    packet_name=('provider-execution-repair-'+q['retained_tail_tag']+'.json'
        if q.get('retained_tail_tag') else 'provider-execution-repair.json')
    packet_ref=save(packet_name,dict(schema='native_provider_execution_repair_v3',author='/root',
        previous_binding_ref=frozen['binding_ref'],next_binding_ref=binding_ref,
        reason='Runtime-only transport recovery; terminal successes and terminal ADV STOPs preserved; no financial or scientific change.',
        change_ref=change_ref,gate_transitions=transitions,comparison_links=links,resume_refs=resumes,
        completed_carry_refs=carried,unsubmitted_repair_refs={}))
    provider_binding.repair_binding(frozen['binding_ref'],binding_ref,body,status['state'],Path.cwd(),packet_ref)
    check_guard()
    session.prepare_session(ledger,run_id=body['run_id'],resume=True,
        provider_execution_ref=binding_ref,provider_execution_repair_ref=packet_ref)
    with session.readonly_session_reads():
        after,_,after_revision=session.load_session(ledger,state=status['state'],materialize_accounts=False)
    assert after['comparisons']==body['comparisons'] and after['deliveries']==body['deliveries']
    assert ledger.status()==status
    provider_binding.require_binding(after,ledger.mandate(status['state']),Path.cwd(),dispatch=True)
    session.require_session(ledger,status['state'])
    prepared={**frozen,'runtime':runtime,'binding_ref':binding_ref,'previous_binding_ref':frozen['binding_ref'],
        'stage_profiles':read(q['stage_profiles_ref']),'original_preparation_ref':q['preparation_ref'],
        'runtime_repair_ref':packet_ref}
    prepared_ref=save('preparation.json',prepared)
    return dict(status='passed_original_v3_runtime_binding_and_readers',binding_ref=binding_ref,
        preparation_ref=prepared_ref,packet_ref=packet_ref,before_revision=revision,after_revision=after_revision,
        completed_carried=len(carried),blocked_retained=len(resumes),old_jobs_unchanged=True,
        financial_calls=0,Source_changes=0,actual_runtime=runtime)


def main(path):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer, period_aer_batch
    from quant_research.core.experiment import canonical_hash
    q = read_json(path)
    assert q['author'] == '/root' and q['schema'] == 'Root_native_AER_batch_owner_v1'
    assert q['mode'] in ('prepare_compute', 'resume_compute', 'saved_N_only', 'resume_original_M', 'technical_continue', 'recover_saved', 'publish', 'restore_binding')
    assert q['maximum_cells'] == 10 and q['subagents'] == 0 and q['max_workers'] == 3
    boundary = check_code_boundary(q['code_boundary_policy_ref'], Path.cwd())
    import_preflight=preload_original_aer(read(q['code_boundary_policy_ref'])['financial_source_check_ref'])
    root = nas_output(q['output_root'])
    if q.get('engineering_fixture_root'):
        from round13_fixture_storage import fixture_output_root, NASFixtureStore
        fixture_root = fixture_output_root(q['engineering_fixture_root'])
        assert fixture_output_root(root).is_relative_to(fixture_root)
        assert q['production_writes_authorized'] is False and q['mode'] == 'publish'
        assert isinstance(CentralStore(), NASFixtureStore), 'fixture requires a structurally private Central backend'
    else:
        assert '\\tests\\' not in str(root).lower()
    root.mkdir(parents=True, exist_ok=q['mode'] in ('resume_compute', 'resume_original_M', 'publish'))
    assert not (root/(q['mode']+'-executed-owner.py')).exists()
    (root/(q['mode']+'-executed-owner.py')).write_bytes(Path(__file__).read_bytes())
    write_json(root/(q['mode']+'-input-ref.json'), reference(path))
    write_json(root/'code-boundary-preflight.json', boundary)
    write_json(root/'original-economic-import-preflight.json',import_preflight)
    if q.get('source_readiness_ref'):
        write_json(root/'source-readiness-preflight.json', source_readiness_preflight(q))
    process_guard = removed_external_process_guard(q['external_process_policy_ref'])
    write_json(root/'external-process-policy.json', dict(status='removed_by_explicit_user_instruction',
        policy_ref=q['external_process_policy_ref'], external_process_scans=0, PID_receipts_required=False,
        external_exit_waits=False, legacy_guard_module_loaded=False, financial_and_CAS_gates_unchanged=True))
    template = read(q['context_template_ref'])
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=store)
    contexts = {}
    original_module = StageContext.module
    def guarded_module(context, name):
        if name == 'guard':
            return process_guard
        return original_module(context, name)
    def context(module, function, request, tag):
        folder = root/tag
        folder.mkdir(exist_ok=False)
        write_json(folder/'request.json', request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture' if q.get('engineering_fixture_root') else 'research'
        if q.get('engineering_fixture_root'):
            config['parameters']['fixture_root'] = str(fixture_root)
        config['parameters'].update(account_cache=q['account_cache'], numeric_function_bounds=q.get('numeric_function_bounds', [20,114]),
            account_tables=q['account_tables'])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        config['dependencies']['archive'] = deepcopy(config['dependencies']['technical_archive'])
        if module.__name__ == 'quant_research.continuity.models.period_aer_public':
            injected = q['PUBLIC_stage_dependencies']
            assert set(injected) == {'archive', 'batch_core', 'frozen_review_writer'}
            assert injected['batch_core']['module_ref'] == reference(period_aer_batch.__file__)
            for name, dependency in injected.items():
                config['dependencies'][name] = deepcopy(dependency)
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(module.__file__), request_ref=reference(folder/'request.json'),
            function_ref=dict(module=module.__name__, function=function, stage_version=module.STAGE_VERSION))
        write_json(folder/'spec.json', config)
        ctx = StageContext(config, config['cells'][0], stage)
        contexts[tag] = ctx
        return ctx
    stages = []
    def call(module, function, request, tag):
        ctx = context(module, function, request, tag)
        tick = time.perf_counter()
        with read_evidence_operation():
            value = ctx.callable()(ctx, request)
        stages.append(dict(stage=tag, seconds=time.perf_counter()-tick))
        write_json(root/'stage-clocks.json', stages)
        return value, ctx
    def save(name, value):
        p = root/name
        assert not p.exists()
        write_json(p, value)
        return reference(p)
    began = time.perf_counter()
    with patch.object(StageContext, 'module', guarded_module), \
         authorized_batch(q['policy_ref'], root/'flow', defer_M_deliveries=True, lane='adaptive_etf_rotation'):
        guard = context(period_aer_batch, 'prepare_contract', dict(author='/root'), q['mode']+'-owner-context').module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        guard.no_financial_process()
        identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(), environment_identity=environment_identity())
        identity_ref = save(q['mode']+'-identity.json', identity)
        if q['mode']=='resume_original_M':
            # Compose the existing retained-path M and existing saved-N owner;
            # never duplicate their financial or Source implementation here.
            assert not subprocess.check_output(['git','status','--porcelain'], text=True).strip()
            import resume_native_aer_original_m as original_M
            request_ref=q['original_M_recovery_request_ref']
            request=read(request_ref)
            assert request['maximum_cells']==1 and request['max_workers']==3 and request['subagents']==0
            assert request['policy_ref']==q['policy_ref'] and request['external_process_policy_ref']==q['external_process_policy_ref']
            assert request['compute_observation_root']==str(root/'flow') and not request.get('prewrite_only')
            adoption=read(q['finite_representative_production_adoption_ref'])
            assert adoption['status']=='passed_actual_finite_representative_production_adoption'
            assert adoption['actual_runtime']==identity['runtime_identity'] and adoption['Source']==request['expected_Source']
            tick=time.perf_counter()
            original_M.main(pinned(request_ref))
            result_ref=reference(Path(request['output_root'])/'result.json')
            result=read(result_ref)
            assert result['status']=='passed_retained_original_M_recovery' and result['item']==request['item']
            stages.append(dict(stage='original-M-resumption',seconds=time.perf_counter()-tick))
            clock=Path(result['M_result_ref']['path']).parents[4]/'M-clock.json'
            if not clock.exists():
                write_json(clock,dict(clock='M_machine',wall_seconds=result['original_M_machine_seconds'],
                    includes_Root_wait=False,includes_interrupted_prefix=False,recovery_ref=result_ref))
            n_request=deepcopy(q)
            n_request.update(mode='saved_N_only',output_root=str(root/'saved-N-owner'),
                resume_preparation_ref=request['preparation_ref'],financial_calls_authorized=False,
                retained_successful_M_refs={request['item']:result['M_result_ref']},
                compute_observation_root=request['compute_observation_root'])
            n_request.pop('original_M_recovery_request_ref')
            n_ref=save('saved-N-owner-request.json',n_request)
            tick=time.perf_counter()
            main(pinned(n_ref))
            stages.append(dict(stage='saved-N-owner',seconds=time.perf_counter()-tick))
            pending=read_json(Path(n_request['output_root'])/'awaiting-Root-review.json')
            write_json(root/'stage-clocks.json',stages)
            save('awaiting-Root-review.json',dict(**pending,original_M_recovery_ref=result_ref,
                parent_owner_elapsed_seconds=time.perf_counter()-began))
            return
        if q['mode']=='restore_binding':
            proof=read(q['fixture_binding_proof_ref'])
            assert proof['status']=='passed_original_v3_runtime_binding_and_readers'
            assert proof['actual_runtime']==identity['runtime_identity'] and proof['production_writes']==0
            assert proof['original_runner_guard_reached'] and proof['saved_N_PUBLIC_downstream_passed']
            for row in read(read(q['code_boundary_policy_ref'])['financial_source_check_ref'])['files']:
                assert reference(row['path'])['sha256']==row['baseline_sha256']
            with read_evidence_operation(),ledger.store.batch_connections():
                result=restore_binding_input(q,ledger,root,guard.no_financial_process)
            save('result.json',result)
            return
        if q['mode'] == 'technical_continue':
            # Root input assembly only. The original Src stage remains the
            # sole implementation of cached validation and central revision.
            assert not subprocess.check_output(['git','status','--porcelain'], text=True).strip()
            proof = read(q['full_fixture_chain_ref'])
            qualified = read(q['combined_qualification_ref'])
            assert proof['status'] == 'passed_combined_Src_recovery_PUBLIC_and_original_native_closure'
            assert proof['production_writes'] == proof['financial_replays'] == 0
            assert proof['actual_runtime'] == qualified['actual_runtime'] == identity['runtime_identity']
            assert proof['batch_entry_ref'] == qualified['candidate_ref'] == reference(period_aer_batch.__file__)
            assert proof['numeric_ref'] == q['numeric_ref']
            assert proof['original_first10_terminal'] and proof['actual_common_src_entry_exercised']
            if q.get('PUBLIC_publisher_ref'):
                assert proof['PUBLIC_entry_ref'] == qualified['publication_entry_ref'] == q['PUBLIC_publisher_ref']
                assert proof['same_input_PUBLIC_all_fields_exact'] is True
                assert proof['PUBLIC_stage_dependencies'] == q['PUBLIC_stage_dependencies']
            inspection = context(period_aer, 'technical_continue', dict(author='/root'), 'technical-read-context')
            utility = inspection.module('utility')
            status, body, before = utility.point(ledger)
            assert before['Source_version'] == q['expected_Source']
            assert status['sha256'] == q['expected_head'] and status['sequence'] == q['expected_sequence']
            old_runtime = status['state']['versions'][before['Source_version']]['runtime']
            old_request = read(q['old_runtime_request_ref'])
            assert old_request['runtime'] == old_runtime and old_request['mandate'] == ledger.mandate(status['state'])
            assert old_request['window'] == {'start':'2021-01-04','end':'2021-12-31'}
            for row in read(q['financial_source_check_ref'])['files']:
                assert reference(row['path'])['sha256'] == row['baseline_sha256']
            prep = read(q['cached_representative_preparation_ref'])
            economic = read(prep['identity_ref'])['computation_files']
            assert all(identity['code_identity'][name] == digest for name,digest in economic.items())
            delta = sorted(name for name in set(old_runtime)|set(identity['runtime_identity'])
                if old_runtime.get(name) != identity['runtime_identity'].get(name))
            assert delta == sorted(q['qualified_runtime_delta']) and not set(delta).intersection(economic)
            body_ref = save('before-compact-body.json', body)
            snapshot_ref = save('before-snapshot.json', dict(checkpoint=before,
                expected_active_Source=before['Source_version'], compact_body_ref=body_ref,
                old_failure_ref=q['preserved_failure_ref']))
            closeout_ref = save('before-Source-closeout.json', dict(
                status='passed_frozen_original_failure_clocks_Git_and_QA',
                references=[reference(path), q['full_fixture_chain_ref'], q['combined_qualification_ref'],
                            q['financial_source_check_ref'], q['preserved_failure_ref']]))
            qa_ref = save('technical-QA.json', dict(status='passed',
                runtime_identity=identity['runtime_identity'],code_identity=identity['code_identity'],
                changed_runtime_files=delta,economic_code_identity=economic,new_financial_calls=0,
                before_Source_closeout_manifest_ref=closeout_ref))
            request = deepcopy(read(q['technical_request_template_ref']))
            request.update(actual_owner_PID=os.getpid(), helper_ref=reference(period_aer.__file__),
                utility_ref=inspection.ref('utility'), guard_receipt_ref=q['guard_receipt_ref'],
                before_snapshot_ref=snapshot_ref, old_runtime_request_ref=q['old_runtime_request_ref'],
                preparation_ref=q['cached_representative_preparation_ref'], identity_ref=identity_ref,
                QA_ref=qa_ref, output_root=q['technical_stage_output_root'], reason=q['technical_reason'])
            result, _ = call(period_aer, 'technical_continue', request, 'technical-dispatch')
            save('technical-complete.json', dict(result_ref=reference(Path(request['output_root'])/'result.json'),
                wall_seconds=time.perf_counter()-began, financial_replays=0, stages=stages))
            return
        if q['mode'] == 'publish':
            request = dict(author='/root', policy_ref=q['policy_ref'], M_N_result_ref=q['M_N_result_ref'],
                Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],
                compute_observation_root=q.get('compute_observation_root', str(root/'flow')), guard_receipt_ref=q['guard_receipt_ref'],
                batch_tag=q['batch_tag'], output_root=str(root/'PUBLIC'))
            if q.get('prior_PUBLIC_ref'):
                request['prior_PUBLIC_ref'] = q['prior_PUBLIC_ref']
            for key in ('engine_continuity_validation_ref', 'financial_source_check_ref'):
                if q.get(key):
                    request[key] = q[key]
            if q.get('PUBLIC_publisher_ref'):
                from quant_research.continuity.models import period_aer_public
                assert q['PUBLIC_publisher_ref'] == reference(period_aer_public.__file__)
                qualified_publication = read(q['PUBLIC_same_input_validation_ref'])
                assert qualified_publication['status'] == 'passed'
                assert qualified_publication['all_fields_exact'] and qualified_publication['same_frozen_input']
                assert qualified_publication['B_entry_ref'] == q['PUBLIC_publisher_ref']
                assert qualified_publication['production_writes'] == qualified_publication['financial_calls'] == 0
                assert qualified_publication['dependencies'] == q['PUBLIC_stage_dependencies']
                if q.get('retained_PUBLIC_spec_ref'):
                    original_config = read(q['retained_PUBLIC_spec_ref'])
                    original_request = read(original_config['cells'][0]['stages'][0]['request_ref'])
                    for key in ('policy_ref', 'M_N_result_ref', 'Root_batch_review_authority_ref', 'guard_receipt_ref'):
                        assert original_request[key] == q[key]
                    assert original_request['output_root'] == q['retained_PUBLIC_output_root']
                    assert original_request['compute_observation_root'] == q['compute_observation_root']
                    resume_request = dict(author='/root',
                        original_PUBLIC_spec_ref=q['retained_PUBLIC_spec_ref'],
                        same_input_validation_ref=q['PUBLIC_same_input_validation_ref'],
                        output_root=q['retained_PUBLIC_output_root'])
                    result, _ = call(period_aer_public, 'resume_saved', resume_request, 'PUBLIC-dispatch')
                    request = original_request
                else:
                    # The old executable spec is immutable input data. The
                    # actual Src publisher/runtime is recorded separately.
                    context(period_aer_batch, 'publish_batch', request, 'PUBLIC-dispatch')
                    frozen_request = dict(author='/root',
                        original_PUBLIC_spec_ref=reference(root/'PUBLIC-dispatch/spec.json'),
                        output_root=request['output_root'])
                    result, _ = call(period_aer_public, 'publish_frozen', frozen_request, 'PUBLIC-runtime-dispatch')
            elif q.get('retained_PUBLIC_spec_ref'):
                # Resume the original frozen context so every accepted row and
                # review identity remains exact. All business writes are denied.
                from quant_research.continuity import delivery
                config=read(q['retained_PUBLIC_spec_ref'])
                stage=config['cells'][0]['stages'][0]
                assert stage['module_ref']==reference(period_aer_batch.__file__)
                assert stage['function_ref']==dict(module=period_aer_batch.__name__,
                    function='publish_batch',stage_version=period_aer_batch.STAGE_VERSION)
                request=read(stage['request_ref'])
                for key in ('policy_ref','M_N_result_ref','Root_batch_review_authority_ref','guard_receipt_ref'):
                    assert request[key]==q[key]
                assert request['output_root']==q['retained_PUBLIC_output_root']
                assert request['compute_observation_root']==q['compute_observation_root']
                def no_new_business_rows(*args,**kwargs):
                    raise AssertionError('saved PUBLIC recovery cannot register another business row')
                ctx=StageContext(config,config['cells'][0],stage)
                tick=time.perf_counter()
                with patch.object(delivery,'write_json',preserve_exact_review_bytes), \
                     patch.object(session,'record_deliveries',no_new_business_rows),read_evidence_operation():
                    result=ctx.callable()(ctx,request)
                stages.append(dict(stage='PUBLIC-dispatch',seconds=time.perf_counter()-tick))
                write_json(root/'stage-clocks.json',stages)
            else:
                result, _ = call(period_aer_batch, 'publish_batch', request, 'PUBLIC-dispatch')
            if q.get('prior_closure_index_ref'):
                call(period_aer_batch, 'verify_closed_batch', dict(author='/root',
                    PUBLIC_ref=reference(Path(request['output_root'])/'result.json'), M_N_result_ref=q['M_N_result_ref'],
                    prior_closure_index_ref=q['prior_closure_index_ref'], guard_receipt_ref=q['guard_receipt_ref'],
                    output_root=str(root/'native-closure')), 'native-closure-dispatch')
            save('batch-closed.json', dict(result=result, wall_seconds_this_owner=time.perf_counter()-began,
                monotonic_finished_seconds=time.perf_counter(),
                stages=stages, batch_tag=q['batch_tag']))
            return
        if q['mode'] == 'recover_saved':
            from quant_research.adapters.performance_gate import PerformanceGate, DispatchBlocked
            for recovery in q.get('stage_gate_recoveries', []):
                group = recovery['group']
                finite = read(recovery['same_input_validation_ref'])
                assert finite['status'] == 'passed' and finite['all_fields_exact'] and finite['same_frozen_input']
                assert finite['B_over_A'] <= 1.10 and finite['B_entry_ref'] == reference(period_aer_batch.__file__)
                gate = PerformanceGate(group['gate_root'])
                folder = gate._folder(group['lane'],group['comparable_key'])
                for name, ref in recovery['expected_history_refs'].items():
                    assert reference(folder/name)['sha256'] == ref['sha256']
                    assert Path(ref['path']).read_bytes() == (folder/name).read_bytes()
                try:
                    gate.reserve(group['lane'],group['comparable_key'],'bundled-Src-entry-preflight',group['entry_version'],
                        cell_id='bundled-Src-entry-preflight',pilot=True,max_inflight=group['max_inflight'])
                except DispatchBlocked as error:
                    assert str(error) == 'entry_version_drift'
                else:
                    raise AssertionError('original version drift did not stop')
                blocked = gate._load(folder)['state']
                common = dict(lane=group['lane'],comparable_key=group['comparable_key'],stage=group['stage'],
                    block_id=blocked['block']['id'],old_entry_version=blocked['entry_version'],
                    new_entry_version=group['entry_version'])
                repair = dict(schema='performance_gate_repair_v1',**common,repair_id=recovery['repair_id'],
                    change_ref=recovery['same_input_validation_ref'],new_acceptance_ref=group['acceptance_ref'],
                    quarantined_cells=recovery['quarantined_cells'])
                repair_ref = save('stage-gate-'+recovery['name']+'-repair.json',repair)
                sample = read(recovery['validation_sample_ref'])
                assert all(sample[key] == common[key] for key in ('lane','comparable_key','stage','new_entry_version') if key in sample)
                assert sample['entry_version'] == common['new_entry_version']
                validation = dict(schema='performance_gate_validation_v1',**common,repair_ref=repair_ref,
                    correctness_passed=True,observation_complete=True,limited_validation=True,performance_recovered=True,
                    bounded_pilot_only=blocked['baseline'] is None,samples=[dict(sample_id=sample['sample_id'],
                        wall_seconds=sample['wall_seconds'],evidence_ref=recovery['validation_sample_ref'])])
                validation_ref = save('stage-gate-'+recovery['name']+'-validation.json',validation)
                gate.recover(group['lane'],group['comparable_key'],repair_ref=repair_ref,validation_ref=validation_ref)
            request = deepcopy(read(q['recovery_request_ref']))
            assert request['author'] == '/root' and request['policy_ref'] == q['policy_ref']
            assert request['output_root'] == str(root/'M-N-recovered')
            result, _ = call(period_aer_batch, 'recover_saved_M_batch', request, 'saved-M-N-dispatch')
            save('awaiting-Root-review.json', dict(
                M_N_result_ref=reference(Path(request['output_root'])/'result.json'),
                records=len(result['records']), exceptions=len(result['failures']), closed=0,
                elapsed_before_Root_review=time.perf_counter()-began, stages=stages, batch_tag=q['batch_tag']))
            subprocess.run(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('read_native_batch_review_packet.ps1')),
                '-BatchRoot', request['output_root'], '-Output', str(root/'Root-reading-packet.json')], check=True)
            return
        if q['mode'] in ('resume_compute', 'saved_N_only'):
            assert not subprocess.check_output(['git','status','--porcelain'], text=True).strip()
            frozen = read(q['resume_preparation_ref'])
            adoption = read(q['finite_representative_production_adoption_ref'])
            assert adoption['status'] == 'passed_actual_finite_representative_production_adoption'
            assert adoption['actual_runtime'] == identity['runtime_identity']
            state = ledger.status()
            with session.readonly_session_reads():
                current, _, _ = session.load_session(ledger, state=state['state'], materialize_accounts=False)
            assert state['state']['active_version'] == frozen['checkpoint']['Source_version'] == adoption['Source']
            assert state['sha256'] == q['expected_head'] and state['sequence'] == q['expected_sequence']
            assert current['provider_execution_ref'] == frozen['binding_ref']
            assert current['validation_ref'] == adoption['representative_ref']
            assert not current.get('pending') and not state['state']['lease']
            receipt = read(adoption['representative_ref'])
            assert receipt['adapter_engine'] == 'FiniteC889PeriodAER' and receipt['initial_cash'] == 50000
            assert read(q['saved_chain_ref'])['actual_runtime'] == identity['runtime_identity']
            for row in read(q['financial_source_check_ref'])['files']:
                assert reference(row['path'])['sha256'] == row['baseline_sha256']
            if q['mode'] == 'saved_N_only':
                # Root supplies an already registered, immutable M to the same
                # production Src N. No campaign registration or M invocation.
                from quant_research.adapters.storage import Snapshot
                from quant_research.continuity.models import period_aer_source
                selected = q['retained_successful_M_refs']
                cells = {cell['item']: cell for cell in frozen['cells']}
                assert 0 < len(selected) <= 10 and set(selected) <= set(cells)
                assert q['financial_calls_authorized'] is False
                save('original-provider-import-preflight.json',
                    saved_N_import_preflight(contexts[q['mode']+'-owner-context']))
                pure = read(frozen['Pure_ref'])
                records, failures, tick = [], [], time.perf_counter()
                def no_account_execution(*args, **kwargs):
                    raise AssertionError('saved_N_only cannot execute M or an account')
                with patch.object(runner, 'run_campaign', no_account_execution), \
                     patch.object(runner, 'execute_account', no_account_execution), read_evidence_operation():
                    for item, saved_ref in selected.items():
                        cell = cells[item]
                        folder = root/'M-N'/item
                        folder.mkdir(parents=True, exist_ok=False)
                        try:
                            guard.no_financial_process()
                            result_path, registered_plan_ref = saved_M_read_input(cell, saved_ref, current)
                            with Snapshot.reuse_scope():
                                fresh = ledger.status()
                                with session.readonly_session_reads():
                                    body, _, _ = session.load_session(ledger, state=fresh['state'], materialize_accounts=False)
                                assert body['provider_execution_ref'] == frozen['binding_ref']
                                assert ledger._preflight(fresh['state'])['status'] == 'passed'
                                session.require_session(ledger, fresh['state'], batch=True)
                                ctx = context(period_aer_batch, 'read_saved_one',
                                    dict(author='/root', policy_ref=q['policy_ref'], saved_M_ref=saved_ref,
                                         preparation_ref=q['resume_preparation_ref']), 'saved-N-'+item)
                                with ctx.import_paths(ctx.stage.get('python_paths', ())):
                                    prepared = period_aer_source.prepare_cell(ctx, ledger, fresh, body, pure, item, ctx.ref('selector'))
                                    assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
                                    save(item+'-saved-N-input-proof.json', dict(
                                        saved_M_ref=saved_ref, original_registered_plan_ref=registered_plan_ref,
                                        full_role_NI_exact=True, M_invocation_forbidden=True,
                                        Src_N_entry_ref=reference(period_aer_batch.__file__),
                                        target_implementation_checks={key: value[1].get('_implementation_check')
                                            for key, value in prepared['targets'].items()}))
                                    record = period_aer_batch.read_saved_one(ctx, dict(policy_ref=q['policy_ref'],
                                        compute_observation_root=q['compute_observation_root']), ledger=ledger,
                                        frozen=frozen, cell=cell, prepared=prepared, folder=folder,
                                        result_path=result_path, check_guard=guard.no_financial_process,
                                        numeric=period_aer._original_numeric(ctx))
                            assert reference(result_path) == saved_ref, 'successful M bytes changed'
                            records.append(record)
                        except Exception as error:
                            import traceback
                            stop = folder/('STOP-'+str(time.time_ns())+'.json')
                            write_json(stop, dict(status='STOP', item=item,
                                delivery_comparison_id=cell['comparison_id'], stage='saved_N_from_original_M',
                                error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                                automatic_retry=False, completed_accounts_preserved=True))
                            failures.append(dict(item=item, failure_ref=reference(stop)))
                        write_json(root/'M-N/progress.json', dict(records=records, failures=failures,
                            closed_cells=0, formal_PUBLIC=0, wall_seconds=time.perf_counter()-tick))
                result = dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review',
                    records=records, failures=failures, preparation_ref=q['resume_preparation_ref'],
                    formal_PUBLIC=0, closed_cells=0, wall_seconds=time.perf_counter()-tick,
                    retained_successful_M_refs=selected, financial_replays=0)
                stages.append(dict(stage='saved-N-only', seconds=time.perf_counter()-tick))
                write_json(root/'stage-clocks.json', stages)
                write_json(root/'M-N/result.json', result)
                save('awaiting-Root-review.json', dict(M_N_result_ref=reference(root/'M-N/result.json'),
                    records=len(records), exceptions=len(failures), closed=0,
                    elapsed_before_Root_review=time.perf_counter()-began, batch_tag=q['batch_tag']))
                subprocess.run(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('read_native_batch_review_packet.ps1')),
                    '-BatchRoot', str(root/'M-N'), '-Output', str(root/'Root-reading-packet.json')], check=True)
                return
            registered_plans = {row['plan_ref']['sha256']: row['plan_ref']
                                for row in current.get('campaigns', [])}
            assert not any(cell['plan_ref']['sha256'] in registered_plans for cell in frozen['cells']), \
                'registered campaign requires its original path; completed M must use saved_N_only, never a new campaign directory'
            funds = save('Root-resumed-batch-financial-authority.json', dict(author='/root',
                policy_ref=q['policy_ref'], preparation_ref=q['resume_preparation_ref'],
                financial_calls_authorized=True, scientific_promotion=False, production_funds_authorized=True,
                representative_adoption_ref=q['finite_representative_production_adoption_ref']))
            compute_q = dict(author='/root', policy_ref=q['policy_ref'], preparation_ref=q['resume_preparation_ref'],
                Root_batch_financial_authority_ref=funds, guard_receipt_ref=q['guard_receipt_ref'],
                prewrite_only=False, output_root=q['resumed_compute_output_root'])
            assert not Path(compute_q['output_root']).exists(), 'retain the prior stopped write context'
            compute_ctx = context(period_aer_batch, 'compute_batch', compute_q, 'resume-M-N-dispatch')
            tick = time.perf_counter()
            result = compute_ctx.callable()(compute_ctx, compute_q)
            stages.append(dict(stage='resumed-M-N', seconds=time.perf_counter()-tick))
            save('awaiting-Root-review.json', dict(
                M_N_result_ref=reference(Path(compute_q['output_root'])/'result.json'),
                records=len(result['records']), exceptions=len(result['failures']), closed=0,
                elapsed_before_Root_review=time.perf_counter()-began, stages=stages, batch_tag=q['batch_tag']))
            write_json(root/'stage-clocks.json', stages)
            return
        assert not subprocess.check_output(['git','status','--porcelain'], text=True).strip(), 'commit the qualified milestone first'
        for key in ('saved_chain_ref', 'frontier_ref'):
            proof = read(q[key])
            assert proof['production_writes'] == proof['financial_calls'] == 0
            assert proof['status'].startswith('passed_')
        saved = read(q['saved_chain_ref'])
        assert saved['numeric_ref'] == q['numeric_ref'] and saved['actual_runtime'] == identity['runtime_identity']
        assert saved['N_entry_ref'] == reference(period_aer.__file__)
        assert saved['PUBLIC_entry_ref'] == reference(period_aer_batch.__file__)
        assert read(q['preparation_AB_ref'])['all_fields_exact'] is True
        private = read(q['private_technical_ref'])
        assert private['current_runtime'] == identity['runtime_identity']
        state = ledger.status()
        with session.readonly_session_reads():
            body, _, revision = session.load_session(ledger, state=state['state'], materialize_accounts=False)
        assert state['state']['active_version'] == q['expected_Source']
        assert state['sha256'] == q['expected_head'] and state['sequence'] == q['expected_sequence']
        assert body['run_id'] == q['run_id'] and not body.get('pending') and not state['state'].get('lease')
        financial = read(q['financial_source_check_ref'])
        assert len(financial['files']) == 38
        for row in financial['files']:
            assert reference(row['path'])['sha256'] == row['baseline_sha256']
        if q.get('source_extension_ref'):
            authority = deepcopy(read(q['technical_request_template_ref']))
            old_runtime = state['state']['versions'][q['expected_Source']]['runtime']
            snapshot_ref = save('before-Source.json', dict(checkpoint=dict(Source_version=q['expected_Source'],
                ledger_sha256=state['sha256'], ledger_sequence=state['sequence'], full_state_sha256=canonical_hash(state['state']),
                run_id=body['run_id'], started_at=body['started_at'], comparisons=len(body['comparisons']),
                deliveries=len(body['deliveries']), session_revision=revision, metadata_body_sha256=canonical_hash(body)),
                expected_active_Source=q['expected_Source'], compact_body_ref=save('before-Source-body.json', body),
                old_failure_ref=q['historical_failure_ref']))
            old_identity_ref = read(authority['preparation_ref'])['identity_ref']
            strict_identity_ref = reference(old_identity_ref['path'])
            assert all(strict_identity_ref[key] == value for key, value in old_identity_ref.items())
            economic = read(strict_identity_ref)['computation_files']
            closeout_ref = save('before-Source-QA-closeout.json', dict(status='passed_frozen_original_failure_clocks_Git_and_QA',
                references=[q['financial_source_check_ref'], q['historical_failure_ref'], q['saved_chain_ref'], q['frontier_ref'],
                            q['preparation_AB_ref'], q['selection_migration_ref']]))
            qa_ref = save('Source-QA.json', dict(status='passed', runtime_identity=identity['runtime_identity'],
                code_identity=identity['code_identity'], changed_runtime_files=sorted(k for k in set(old_runtime)|set(identity['runtime_identity'])
                    if old_runtime.get(k) != identity['runtime_identity'].get(k)), economic_code_identity=economic,
                new_financial_calls=0, before_Source_closeout_manifest_ref=closeout_ref))
            authority.update(schema='Root_AER_cached_runtime_and_Source_extension_v1', actual_owner_PID=os.getpid(),
                helper_ref=reference(period_aer.__file__), guard_receipt_ref=q['guard_receipt_ref'],
                old_runtime_request_ref=q['old_runtime_request_ref'], before_snapshot_ref=snapshot_ref,
                identity_ref=identity_ref, QA_ref=qa_ref, output_root=q['technical_output_root'],
                source_extension_ref=q['source_extension_ref'], Root_same_mandate_technical_revision_authorized=False,
                new_research_Source_Pure_M_N_PUBLIC_authorized=True,
                reason='User authorized original continuous AER batch10: additive frozen source routes and qualified runtime, original NI/books/science/history/CAS retained.')
            technical, _ = call(period_aer, 'technical_continue', authority, 'Source-dispatch')
            save('technical-complete.json', dict(result_ref=reference(Path(authority['output_root'])/'result.json')))
        current = ledger.status()
        compact, _, current_revision = session.load_session(ledger, state=current['state'], materialize_accounts=False)
        probe = deepcopy(read(q['preparation_request_template_ref']))
        probe.update(actual_owner_PID=os.getpid(), Source_version=current['state']['active_version'],
            expected_body_revision=current_revision, identity_ref=identity_ref, guard_receipt_ref=q['guard_receipt_ref'],
            items=q['items'], cohort=q['cohort'], window=q['window'], ordinary_catalog_ref=q['catalog_ref'],
            output_root=str(root/'contract'))
        if q.get('resume_contract_ref'):
            # A technical continuation loads frozen representative adapters.
            # Resume in a fresh owner so those Python objects cannot leak into
            # preparation. The retained Source and contract are not replayed.
            assert not q.get('source_extension_ref')
            diagnosis = read(q['import_identity_diagnosis_ref'])
            assert diagnosis['financial_calls'] == diagnosis['production_writes'] == 0
            assert diagnosis['adapter_is_before'] is diagnosis['adapter_is_after'] is True
            contract = read(q['resume_contract_ref'])
            assert contract['Source_version'] == current['state']['active_version']
            assert contract['body_revision'] == current_revision
            assert contract['financial_calls'] == contract['new_accounts'] == contract['research_ledger_writes'] == 0
            save('retained-contract.json', dict(contract_ref=q['resume_contract_ref'],
                import_identity_diagnosis_ref=q['import_identity_diagnosis_ref'],
                Source_replayed=False, contract_replayed=False))
            contract_ref = q['resume_contract_ref']
        else:
            contract, _ = call(period_aer_batch, 'prepare_contract', probe, 'contract-dispatch')
            contract_ref = reference(root/'contract/result.json')
        compared_fields = ('candidate_id', 'cohort', 'sessions', 'native_full_NI', 'actual_Base_full_NI',
            'actual_Base_alias_metadata', 'Base_compute_work_required', 'account_jobs', 'role_names',
            'target_directions', 'sources', 'original_dependency_receipt')
        assert len(contract['rows']) == len(q['items']) <= 10
        if q.get('qualified_contract_ref'):
            qualified_contract = read(q['qualified_contract_ref'])
            qualified_rows = {row['item']:row for row in qualified_contract['rows']}
            for row in contract['rows']:
                old = qualified_rows[row['item']]
                assert all(row[key] == old[key] for key in compared_fields), ('actual production preparation differs', row['item'])
                for actual, original in zip(row['directions'], old['directions']):
                    for key in ('key','direction','preflight','implementation_check','targets_identity','receipt_identity'):
                        assert actual[key] == original[key], (row['item'],key)
        else:
            assert q.get('previous_preparation_ref') and not q.get('source_extension_ref')
            previous = read(q['previous_preparation_ref'])
            assert previous['runtime'] == identity['runtime_identity'] and previous['window'] == q['window']
            assert previous['cohort'] == q['cohort'], 'new model/cohort needs its own saved admission'
        save('production-full-NI-preflight-exact.json', dict(status='passed',
            qualified_contract_ref=q.get('qualified_contract_ref'), cells=len(contract['rows']),
            fields=list(compared_fields), financial_calls=0))
        if q.get('source_extension_ref'):
            save('awaiting-fresh-preparation-owner.json', dict(contract_ref=contract_ref,
                Source=current['state']['active_version'], head=current['sha256'], sequence=current['sequence'],
                session_revision=current_revision, reason='Release representative frozen Python objects before new-cohort preparation.',
                financial_calls=0, stages=stages))
            return
        request = dict(author='/root', financial_calls_authorized=False, policy_ref=q['policy_ref'],
            Root_source_and_NI_checks_reviewed=True, Root_source_judgment=q['Root_source_judgment'],
            contract_ref=contract_ref, identity_ref=identity_ref,
            guard_receipt_ref=q['guard_receipt_ref'], financial_source_check_ref=q['financial_source_check_ref'],
            selection_migration_ref=q['selection_migration_ref'], output_root=str(root/'preparation'),
            gate_root=q['gate_root'], worker_output_root=q['worker_output_root'], delivery_output_root=q['delivery_output_root'])
        if q.get('previous_preparation_ref'):
            request['previous_preparation_ref'] = q['previous_preparation_ref']
        prepared, prep_ctx = call(period_aer_batch, 'prepare_pool', request, 'preparation-dispatch')
        representative = read(compact['validation_ref'])
        actual_engines = {(type(value['adapter']).__name__, value['adapter'].initial_cash)
                          for value in prep_ctx._prepared_batch.values()}
        assert actual_engines == {(representative['adapter_engine'], representative['initial_cash'])}, \
            'qualify the actual engine representative before binding or original M dispatch'
        existing_delivery_ids = {row['item_id'] for row in compact['deliveries']}
        assert not {row['comparison_id'] for row in prepared['cells']}.intersection(existing_delivery_ids), \
            'this admitted path is for new M deliveries only; saved accepted-M recovery stays STOP'
        options = {}
        if prepared['binding_mode'] == 'cohort_transition':
            original = read(reference(root/'preparation/cohort-transition.json'))
            complete_proof = read(q['qualified_complete_history_request_ref'])
            frozen = read(complete_proof['frozen_before_binding_body_ref'])
            assert compact['comparisons'] == frozen['comparisons'] and compact['deliveries'] == frozen['deliveries']
            original.update(comparisons_sha256=complete_proof['comparisons_sha256'],
                qualified_complete_history_request_ref=q['qualified_complete_history_request_ref'])
            options['provider_execution_cohort_ref'] = save('Root-complete-history-binding-request.json', original)
        tick = time.perf_counter()
        session.prepare_session(ledger, run_id=body['run_id'], resume=True, provider_execution_ref=prepared['binding_ref'], **options)
        stages.append(dict(stage='binding', seconds=time.perf_counter()-tick))
        write_json(root/'stage-clocks.json',stages)
        save('binding-complete.json', dict(binding_ref=prepared['binding_ref'], Source=current['state']['active_version']))
        prep_ref = reference(root/'preparation/result.json')
        funds = save('Root-batch-financial-authority.json', dict(author='/root', policy_ref=q['policy_ref'],
            preparation_ref=prep_ref, financial_calls_authorized=True, scientific_promotion=False,
            production_funds_authorized=True, qualified_saved_chain_ref=q['saved_chain_ref']))
        compute_q = dict(author='/root', policy_ref=q['policy_ref'], preparation_ref=prep_ref,
            Root_batch_financial_authority_ref=funds, guard_receipt_ref=q['guard_receipt_ref'],
            prewrite_only=False, output_root=str(root/'M-N'))
        compute_ctx = context(period_aer_batch, 'compute_batch', compute_q, 'M-N-dispatch')
        compute_ctx._prepared_batch = prep_ctx._prepared_batch
        tick = time.perf_counter()
        result = compute_ctx.callable()(compute_ctx, compute_q)
        stages.append(dict(stage='M-N', seconds=time.perf_counter()-tick))
        save('awaiting-Root-review.json', dict(M_N_result_ref=reference(root/'M-N/result.json'),
            records=len(result['records']), exceptions=len(result['failures']), closed=0,
            elapsed_before_Root_review=time.perf_counter()-began, stages=stages, batch_tag=q['batch_tag']))
        write_json(root/'stage-clocks.json', stages)
        print(json.dumps(dict(status='awaiting_Root_batch_review', cells=len(result['records']),
            exceptions=len(result['failures']), closed=0, elapsed=time.perf_counter()-began)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    try:
        main(args.input)
    except BaseException:
        import traceback
        request = read_json(args.input)
        destination = nas_output(request['output_root'])
        destination.mkdir(parents=True, exist_ok=True)
        write_json(destination/('owner-STOP-'+str(time.time_ns())+'.json'), dict(
            status='STOP', input_ref=reference(args.input), traceback=traceback.format_exc(),
            owner_elapsed_seconds=time.perf_counter()-started, automatic_retry=False,
            financial_state='Use retained stage results and authoritative central state; never infer zero or completion from owner failure.'))
        raise
