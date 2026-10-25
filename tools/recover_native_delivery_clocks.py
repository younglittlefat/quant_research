"""Reconcile accepted deliveries after a host restart through existing Gate APIs.

No account, research row, frozen observation, baseline or source is rewritten.
Unknown pre-boot durations remain unknown and never become normal samples.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from statistics import median
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.adapters.performance_gate import PerformanceGate
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.models.period_aer_batch import _reuse_saved_N_record
from quant_research.core.experiment import canonical_hash
from run_native_aer_batch import read, check_code_boundary


def main(path):
    q=read_json(path)
    assert q['schema']=='Root_native_delivery_clock_recovery_v1' and q['author']=='/root'
    assert q['financial_calls_authorized'] is False and q['subagents']==0
    check_code_boundary(q['code_boundary_policy_ref'],Path.cwd())
    out=nas_output(q['output_root'])
    fixture=q['mode']=='fixture'
    assert q['mode'] in ('fixture','production') and not out.exists()
    assert ('\\tests\\round13\\' in str(out).lower()) is fixture
    frozen=read(q['preparation_ref']);computed=read(q['M_N_result_ref'])
    body=read(q['accepted_session_ref']);group=read(frozen['binding_ref'])['closure_group']
    cells={c['item']:c for c in frozen['cells']}
    records={r['comparison_id']:r for r in computed['records']}
    assert not computed['failures'] and len(records)<=10
    assert body['provider_execution_ref']==frozen['binding_ref'] and not body.get('pending')
    for record in records.values():
        _reuse_saved_N_record(record,cells[record['item']],Path.cwd())
        raw=[r for r in body['deliveries'] if r['item_id']==record['comparison_id']]
        reviews=[r for r in body['deliveries'] if r.get('comparison_id')==record['comparison_id'] and r.get('economic_review_ref')]
        assert len(raw)==len(reviews)==1 and raw[0]['status']==reviews[0]['status']=='completed'
        # Original session APIs return path/SHA; strict stage refs also carry
        # bytes. Promote only by reading that identical literal path.
        actual=reference(raw[0]['result_ref']['path'])
        assert all(actual[key]==value for key,value in raw[0]['result_ref'].items())
        assert actual==record['qualification_ref']
    clock_proof=read(q['clock_discontinuity_proof_ref'])
    assert clock_proof['author']=='/root' and clock_proof['financial_calls']==clock_proof['production_writes']==0
    assert any(abs(float(e['data'].get('TimeDeltaInMs','0')))>=1000 for e in clock_proof['events'])
    profile=read(read(frozen['binding_ref'])['profile_ref'])
    gate_root=q.get('fixture_gate_root',profile['gate_root'])
    if fixture:
        assert Path(gate_root).is_relative_to(out.parent)
    else:
        assert gate_root==profile['gate_root']
        validation=read(q['fixture_result_ref'])
        assert validation['status']=='passed_original_clock_recovery' and validation['production_business_writes']==0
        assert validation['input_refs']=={k:q[k] for k in ('preparation_ref','M_N_result_ref','accepted_session_ref','clock_discontinuity_proof_ref')}
        # A fresh authoritative read, rather than the absence of a receipt,
        # is required before touching the real delivery clock group.
        from quant_research.adapters.central import CentralStore,read_evidence_operation
        from quant_research.continuity.central_ledger import MySQLResearchLedger
        from quant_research.continuity import session
        ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=Path.cwd(),store=CentralStore())
        with read_evidence_operation(),session.readonly_session_reads():
            fresh,_,_=session.load_session(ledger,materialize_accounts=False)
        assert fresh['provider_execution_ref']==body['provider_execution_ref']
        assert all(row in fresh['deliveries'] for row in body['deliveries'] if row.get('comparison_id') in records)
    gate=PerformanceGate(gate_root);folder=gate._folder(group['lane'],group['comparable_key'])
    before=gate._load(folder);state=before['state']
    assert state['block']['reason']=='invalid_observation'
    assert set(state['pending'])==set(records) and not set(records)&set(before['_finished'])
    out.mkdir(parents=True)
    (out/'executed-clock-recovery.py').write_bytes(Path(__file__).read_bytes())
    write_json(out/'request-ref.json',reference(path))
    write_json(out/'before-state.json',state)
    original_prefix={name:(folder/name).read_bytes() for name in ('events.jsonl','completed.jsonl')}
    observed=[];samples=[]
    with authorized_batch(q['policy_ref'],out/'flow',defer_M_deliveries=False,lane='adaptive_etf_rotation'):
        for cid,record in records.items():
            started_path=Path(group['output_root'])/canonical_hash(cid)/'started.json'
            started=read_json(started_path)
            assert started['binding_ref']==body['provider_execution_ref'] and started['comparison_id']==cid
            assert all(state['pending'][cid].get(key)==value for key,value in started['reservation'].items())
            assert started['started']['host']==platform.node()
            summary=read(record['summary_ref']);numeric=read(record['N_ref'])
            evidence=[record['qualification_ref'],record['summary_ref'],record['N_ref'],*numeric['seven_table_original_refs']]
            elapsed=time.perf_counter()-started['started']['monotonic_seconds']
            known=elapsed>0
            # Seven saved pre-boot clocks are explicitly fenced by the input
            # diagnosis. No positive or zero duration is invented for them.
            assert (cid in q['unknown_clock_comparison_ids']) is (not known)
            raw_observation=started_path.parent/'observation.json'
            raw_ref=reference(raw_observation) if raw_observation.exists() else None
            if raw_ref:
                raw=read(raw_ref)
                assert raw['status']=='unknown' and raw['correctness_passed'] is True and raw['wall_seconds']<0
            value=dict(schema='performance_gate_observation_v1',**started['reservation'],
                stage=state['stage'],entry_version=state['entry_version'],
                status='completed' if known else 'unknown',wall_seconds=elapsed if known else None,
                correctness_passed=True,observation_complete=known,
                failure_code=None if known else 'delivery_clock_reset_after_host_restart',
                evidence_refs=evidence,original_started_ref=reference(started_path),
                original_observation_ref=raw_ref,raw_cross_boot_difference=elapsed if not known else None,
                clock_discontinuity_proof_ref=q['clock_discontinuity_proof_ref'],
                finished_at_utc=datetime.now(timezone.utc).isoformat(),
                boundary='Original reservation through accepted delivery; Root waiting included. Cross-boot timing unknown; financial correctness independently verified.')
            target=out/(record['item']+'-clock-observation.json');write_json(target,value)
            obs_ref=reference(target)
            decision=gate.observe(started['reservation'],status=value['status'],wall_seconds=value['wall_seconds'],
                correctness_passed=True,observation_complete=known,evidence_ref=obs_ref,failure_code=value['failure_code'])
            observed.append(dict(item=record['item'],comparison_id=cid,known_clock=known,observation_ref=obs_ref))
            if known:
                sample_id=record['item']+'-same-boot-delivery-clock'
                sample=dict(schema='performance_gate_validation_sample_v1',lane=state['lane'],
                    comparable_key=state['comparable_key'],stage=state['stage'],entry_version=state['entry_version'],
                    sample_id=sample_id,wall_seconds=elapsed,status='completed',correctness_passed=True,
                    observation_complete=True,same_frozen_input=True,all_fields_exact=True,
                    evidence_ref=obs_ref,M_N_record=record,financial_replays=0)
                sample_path=out/(record['item']+'-validation-sample.json');write_json(sample_path,sample)
                samples.append(dict(sample_id=sample_id,wall_seconds=elapsed,evidence_ref=reference(sample_path)))
        assert samples
        if state['baseline'] is not None:
            assert median(s['wall_seconds'] for s in samples)<=state['baseline']['median_seconds']*1.2
        common=dict(lane=state['lane'],comparable_key=state['comparable_key'],stage=state['stage'],
            block_id=state['block']['id'],old_entry_version=state['entry_version'],new_entry_version=state['entry_version'])
        repair=dict(schema='performance_gate_repair_v1',**common,repair_id=q['repair_id'],
            change_ref=q['clock_discontinuity_proof_ref'],new_acceptance_ref=state['acceptance_ref'],
            quarantined_cells={},reason='Close all existing reservations through original observe/recover. Keep unknown clock quarantines, baseline, counters and original invalid observation.')
        repair_path=out/'repair.json';write_json(repair_path,repair)
        validation=dict(schema='performance_gate_validation_v1',**common,repair_ref=reference(repair_path),
            correctness_passed=True,observation_complete=True,limited_validation=True,performance_recovered=True,
            bounded_pilot_only=state['baseline'] is None,samples=samples)
        validation_path=out/'validation.json';write_json(validation_path,validation)
        gate.recover(state['lane'],state['comparable_key'],repair_ref=reference(repair_path),validation_ref=reference(validation_path))
    after=gate._load(folder)
    for key in ('baseline','baseline_source_ref','entry_version','max_inflight','parallel_pilot'):
        assert after['state'][key]==state[key],key
    for name,raw in original_prefix.items():
        assert (folder/name).read_bytes().startswith(raw)
    assert after['state']['block'] is None and not after['state']['pending']
    unknown=len(q['unknown_clock_comparison_ids'])
    assert after['state']['successful_cells']==state['successful_cells']+len(samples)
    assert after['state']['failed_attempts']==state['failed_attempts']+unknown
    assert after['state']['unknown_attempts']==state['unknown_attempts']+unknown
    assert after['state']['recovery_count']==state['recovery_count']+1
    result=dict(status='passed_original_clock_recovery',author='/root',mode=q['mode'],
        input_refs={k:q[k] for k in ('preparation_ref','M_N_result_ref','accepted_session_ref','clock_discontinuity_proof_ref')},
        observations=observed,known_clock_samples=len(samples),unknown_clock_samples=unknown,
        baseline_unchanged=True,all_original_counters_preserved_and_only_original_API_increments=True,
        original_journal_prefixes_preserved=True,unknown_clocks_not_normal_samples=True,
        pending_delivery_count=0,production_business_writes=0,financial_replays=0,Src_changes=0,
        repair_ref=reference(repair_path),validation_ref=reference(validation_path),after_state_ref=reference(folder/'state.json'))
    write_json(out/'result.json',result)
    print(json.dumps(dict(status=result['status'],known_clock=len(samples),unknown_clock=unknown,mode=q['mode'],result_ref=reference(out/'result.json'))),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    main(parser.parse_args().input)
