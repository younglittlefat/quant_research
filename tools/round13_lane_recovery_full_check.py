"""Original cumulative account/period checks at authorized NAS batch boundaries."""
import argparse
import json
from pathlib import Path
import time
from unittest.mock import patch

from round13_all_lane_history import ReadOnlyLedger, TASKS
from round13_fixture_storage import ReadOnlyProduction
from round13_lane_recovery_batch import proof_row
from round13_native_history import full_check as original_AER_full_check, hard_rules, inputs
from round13_original_account_recovery import materialized_spec
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import delivery, period_coverage as pc
from quant_research.core.nas_paths import resolved_nas_unc


def check_lane(label, audit_index, index_ref, pending_ref, root):
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-cumulative-check.py').write_bytes(Path(__file__).read_bytes())
    started = time.perf_counter()
    index = read(index_ref)
    pending = read(pending_ref) if pending_ref else None
    expected = index['machine_verified_closure'][label]['closed']
    if pending and pending['lane']==label:
        assert pending['before_closed']==expected
        expected += pending['new_closed']
    if label=='AER':
        audit = read(audit_index['trend']['audit_ref'])
        audit_root = Path(audit['body_ref']['path']).parent
        history_root = audit_root.parents[1]
        _, _, _, _, body, _, _, _ = inputs(history_root)
        from quant_research.core.experiment import canonical_hash
        full_ref = original_AER_full_check(history_root, root, dict(
            previous_index_ref=index_ref,
            cells=pending['cells'] if pending and pending['lane']=='AER' else [],
            production_session_revision=canonical_hash(body), AER_closed=expected))
        raw = read(full_ref)
        assert raw['coverage']['completed']==expected and not raw['coverage']['errors']
        full_ref = save(root/'cumulative-result.json', dict(
            schema='round13_original_lane_cumulative_account_and_period_check',
            status='passed', lane=label, closed=expected,
            original_full_check_ref=full_ref, index_ref=index_ref, pending_ref=pending_ref,
            production_SQL_writes=0, financial_calls=0, wall_seconds=time.perf_counter()-started))
        print(json.dumps(read(full_ref),ensure_ascii=False),flush=True)
        return
    audit_ref = audit_index[label]['audit_ref']
    audit = read(audit_ref)
    audit_root = Path(audit['body_ref']['path']).parent
    rules = hard_rules(audit_root.parents[2])
    original = read(audit['raw_progress_ref'])
    entries = list(index.get('other_lane_native_closures', {}).get(label, []))
    if pending and pending['lane']==label:
        entries += pending['cells']
    assert len({r['cell_key'] for r in entries})==len(entries)
    assert len(entries)+audit['completed']==expected
    lane, run_id, denominator = TASKS[label]
    production = ReadOnlyProduction()
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        body, revision = production.get('research_session',lane+'/'+run_id)
        assert body==read(audit['body_ref']) and revision==audit['production_session_revision']
        ledger = ReadOnlyLedger(lane,workspace=workspace,store=production)
        state = ledger.status()
        assert state==read(audit['ledger_ref'])
        compact = {s['comparison_id']:s for s in body['comparisons']}
        plan = pc.load_plan(body['period_plan_ref'],workspace,lane=lane,started_at=body['started_at'])
        native_ids, _ = pc.load_scope(body,plan[0],workspace)
        aliases, _ = pc.definition_bindings(body,plan[0],workspace)
        windows = [dict(start=days[0],end=days[-1]) for days in pc.cohorts(plan[0]).values()]
        specs, rows, baseline = {}, {}, []
        for old in original['candidates']:
            cid = old.get('comparison_id')
            if cid not in compact or not old['comparable'] or not old['economic_review']:
                continue
            identity = compact[cid]['candidate_id']
            native = aliases.get(identity,{}).get('inventory_candidate_id',identity)
            if native not in native_ids or compact[cid]['window'] not in windows:
                continue
            spec = materialized_spec(compact[cid],workspace)
            observed, eligible, _ = delivery.inspect_comparison(spec,body,state['state'],workspace,loaded_period_plan=plan)
            assert eligible and observed['complete'] and not observed['errors']
            valid = []
            for entry in body['deliveries']:
                ref = entry.get('economic_review_ref')
                if entry.get('comparison_id')!=cid or not ref:
                    continue
                try:
                    delivery.verify_review(ref,spec,observed,workspace)
                except Exception:
                    continue
                valid.append(ref)
            assert valid
            specs[cid] = spec
            rows[cid] = dict(comparison_id=cid,candidate_id=spec['candidate_id'],
                backtested=observed['backtested'],comparable=True,economic_review=True,
                cohorts=observed['cohorts'],period_accounts={role:dict(
                    opening_cash_start=a['opening_cash_start'],
                    calendar_sha256=a['periods']['continuous']['calendar_sha256'])
                    for role,a in observed['period_analysis'].items()})
            baseline.append(dict(comparison_id=cid,valid_original_review_refs=valid))
        for number, entry in enumerate(entries,1):
            spec,row,_ = proof_row(entry,body,workspace)
            specs[spec['comparison_id']] = spec
            rows[spec['comparison_id']] = row
            if number%25==0:
                print(json.dumps(dict(lane=label,cumulative_proofs_verified=number,
                    total=len(entries),elapsed_seconds=time.perf_counter()-started)),flush=True)
        coverage,refs = pc.progress(body,list(specs.values()),list(rows.values()),workspace,loaded_plan=plan)
        coverage_ref = save(root/'original-cumulative-period-check.json',dict(coverage=coverage,source_refs=refs))
        assert coverage['planned']==denominator and coverage['completed']==expected and not coverage['errors']
        after,after_revision = production.get('research_session',lane+'/'+run_id)
        assert after==body and after_revision==revision and ledger.status()==state
    result = dict(schema='round13_original_lane_cumulative_account_and_period_check',
        status='passed',lane=label,closed=expected,denominator=denominator,
        audit_ref=audit_ref,index_ref=index_ref,pending_ref=pending_ref,
        original_cumulative_check_ref=coverage_ref,original_baseline_readers=baseline,
        historical_proofs_verified=len(entries),hard_rules=rules,
        production_SQL_writes=0,financial_calls=0,normal_samples_added=0,
        wall_seconds=time.perf_counter()-started)
    save(root/'cumulative-result.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane',choices=['AER',*TASKS],required=True)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--index',type=Path,required=True)
    parser.add_argument('--audit-index',type=Path,required=True)
    parser.add_argument('--pending-milestone',type=Path)
    args = parser.parse_args()
    check_lane(args.lane,read(reference(args.audit_index)),reference(args.index),
        reference(args.pending_milestone) if args.pending_milestone else None,args.root)
