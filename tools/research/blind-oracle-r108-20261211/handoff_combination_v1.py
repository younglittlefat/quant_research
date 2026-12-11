"""Package V1 receipts and restore by CAS. Readback never submits an account."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
from quant_research_backtest_service.protocol import ServiceError

import combination_v1 as execution
import review_combination_v1 as review
from combination_v1 import (ACCEPTED, BASE, BUILD, FREEZE, REPORT, ROOT, V1, WORK, ServiceClient,
                            check_input, file_reference, frame_for, immutable, load, put, reader_for,
                            stage1, store_for)


def failures(reader, matrix, frozen, grids):
    cells = {(r["stream"],r["scenario"]):r for r in matrix["cells"]}
    c = cells["P00","normal"]
    normal = reader.json(c["input_ref"])
    frame = frame_for(grids["P00"],normal["account"]["sessions"],frozen["universe"])
    plan = load(V1/"originals/P00.json")["verified_plan"]
    neighbor, = [b for b in plan["execution"]["accounts"] if b["role"]=="neighbor" and b["scenario"]=="normal"]
    neighbor_body = reader.json(neighbor["input_ref"])
    # Hold the role label constant to expose the actual extra-seat weight difference.
    fake_parent = dict(normal,account=dict(neighbor_body["account"],item_id="candidate"))
    c1 = reader.json(cells["C01","normal"]["input_ref"])
    gate_frame = frame_for(grids["C01"],normal["account"]["sessions"],frozen["universe"])
    days = list(c1["account"]["target_event_dates"])
    closed = next(d for d in days if not grids["C01"][d] and grids["N15"][d])
    omitted = dict(c1,account=dict(c1["account"],target_event_dates=[d for d in days if d!=closed]))
    cost = reader.json(cells["P00","cost"]["input_ref"])
    wrong_cost = dict(cost,account=dict(cost["account"],execution_policy=dict(commission_rate=.0003,min_fee=5.)))
    examples = [("neighbor_as_parent",fake_parent,normal,grids["P00"],frame,"normal"),
                ("normal_commission_as_double",wrong_cost,cost,grids["P00"],frame,"cost"),
                ("omitted_cash_event",omitted,normal,grids["C01"],gate_frame,"normal")]
    results = {}
    for name,body,temp,g,df,sc in examples:
        try:
            check_input(body,temp,g,df,"candidate",sc)
        except (ValueError,AssertionError,ServiceError) as exc:
            results[name] = dict(caught=type(exc).__name__,detail=str(exc)[:450])
        else:
            raise ValueError(f"Uncaught mismatch: {name}")
    results["omitted_cash_event"]["removed_formation"] = closed
    return results


def package(client,store):
    reader = reader_for(store)
    frozen,grids,refs = stage1(reader)
    matrix = reader.json(load(REPORT/"v1-admission-ref.json")["plans_ref"])
    lock = reader.json(load(REPORT/"v1-lock-ref.json")["lock_ref"])
    out = WORK/"v1-delivery"
    out.mkdir(exist_ok=True)
    # Freeze only the selected table identities. All 39 accounts' original
    # financial inputs, native orders and verified account tables already have CAS identities.
    accounts, runs = [],{}
    for cell in matrix["cells"]:
        stream,scenario = cell["stream"],cell["scenario"]
        folder = V1/cell["job_candidate"] if cell["origin"]=="R108" else V1/"originals"
        v = load(folder/("receipt.json" if cell["origin"]=="R108" else stream+".json"))
        a, = [a for a in v["accounts"] if (a["role"],a["cohort"],a["scenario"])==(cell["role"],"blind_vault",scenario)]
        if v["run_id"] not in runs:
            plan_path = folder/"plan.json" if cell["origin"]=="R108" else folder/(stream+"-plan.json")
            immutable(plan_path,v["verified_plan"])
            runs[v["run_id"]] = dict(origin=cell["origin"],trial=v["trial_id"],definition=cell["definition_sha256"],
                                     plan_revision=v["verified_plan"]["plan_revision"],artifact=v["artifact"],
                                     verified_plan_ref=put(store,plan_path),verified_accounts=len(v["accounts"]),
                                     scope=v["scope"],formation_authenticated=v["formation_authenticated"])
        accounts.append(dict(cell,run_id=v["run_id"],artifact=v["artifact"],computation_id=a["computation_id"],
                             tables=[{k:t[k] for k in ("name","sha256","bytes")} for t in a["tables"]]))
    assert len({(a["stream"],a["scenario"]) for a in accounts}) == len(accounts) == 39
    assert len({a["computation_id"] for a in accounts}) == 39
    events = review.R107.event_history(store,client.settings["environment"],[run for run,item in runs.items() if item["origin"]=="R108"])
    receipts = {run:review.R107.summarize_events(rows) for run,rows in events.items()}
    activity = [json.loads(line) for line in (V1/"activity.jsonl").read_bytes().splitlines()]
    counts = dict(ordinary_candidate_outcome_queries=5,new_AB_cells=15,new_B_control_cells=9,reused_reference_cells=15,
                  distinct_controls=8,distinct_streams=13,total_unique_cells=39,candidate_review_role_scenario_cells=75,
                  signed_selected_table_refs=sum(len(x["tables"]) for x in accounts),
                  distinct_selected_tables=len({t["sha256"] for a in accounts for t in a["tables"]}),
                  lookup_runs=len(runs),new_jobs=len(events),historical_runs=len(runs)-len(events),
                  c5_at_launch_lower_bound=655,c_subtotal_with_prior_lower_bound=660,
                  sibling_counts="Root aggregates other R108 attempts",followup_result_reads=0)
    timings = dict(assignment_start="2026-12-11T19:29:07.432237+08:00",activity=activity,service=receipts,
                   service_queue_seconds_sum=sum(r["queue_seconds"] for r in receipts.values()),
                   reported_worker_seconds_sum=sum(r["reported_worker_seconds_sum"] for r in receipts.values()),
                   unobserved_reading_and_first_prepare_exclusive_seconds=None)
    lock_event, = [a for a in activity if a["phase"]=="V1_rank_locked"]
    timings["assignment_to_lock_seconds"] = (datetime.fromisoformat(lock_event["at"])-datetime.fromisoformat(timings["assignment_start"])).total_seconds()
    for name,value in [("account-index.json",dict(runs=runs,accounts=accounts)),("timing.json",timings),
                       ("counterexamples.json",failures(reader,matrix,frozen,grids))]:
        immutable(V1/name,value)
    index_ref = put(store,V1/"account-index.json")
    result = dict(schema="r108-c-v1-account-handoff",accepted_source_commit=ACCEPTED,stage1_freeze=file_reference(REPORT/"freeze.json"),
                  stage1_bundle=refs["bundle"],source_freeze=matrix["source"],pre_return_source=put(store,V1/"pre-return-code.json"),
                  admission=load(REPORT/"v1-admission-ref.json"),lock=load(REPORT/"v1-lock-ref.json"),
                  account_index=index_ref,timings=put(store,V1/"timing.json"),failure_probes=put(store,V1/"counterexamples.json"),
                  workload=counts,finalists={},ranked=lock["ranking"],source_market=frozen["source_market_ref"],
                  new_runs={k:r for k,r in runs.items() if r["origin"]=="R108"},scope="engineering",
                  next_owner="O1 after Root acceptance; only C02/C03/C04 for locked follow-ups")
    for cid in lock["locked"]:
        c = frozen["candidates"][cid]
        streams = dict(AB=cid,A=c["A"],B="P00+"+c["B"],P="P00",Base=BASE)
        result["finalists"][cid] = dict(original_selection=frozen["selection"][c["A"]],gate=frozen["gates"][c["B"]],
            definition=c,roles=streams,all_V1_cells=[(a["stream"],a["scenario"],a["run_id"],a["computation_id"]) for a in accounts if a["stream"] in streams.values()])
    immutable(V1/"handoff.json",result)
    payload = out/"payload"
    program = "tools/research/blind-oracle-r108-20261211/combination_v1.py"
    legacy = reader.json(matrix["source"])["code"][program]
    assert file_reference(ROOT/program) == matrix["executed_code"][program]
    prior_path = payload/"before-registration-reader-fix"/program
    prior_path.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(store.resolve(legacy["sha256"]),prior_path)
    assert file_reference(prior_path) == legacy
    for p in [V1/name for name in ("handoff.json","account-index.json","timing.json","counterexamples.json","pre-return-code.json",
                                  "source.json","plans.json","lock.json","activity.jsonl")] + list((V1/"originals").glob("*.json")) + [
            V1/cid/name for cid in frozen["candidates"] for name in ("plan.json","receipt.json","job.json","admitted-spec.json",
                                                                    "strategy.json","formation.json","review.json","review.md")]:
        target = payload/"v1"/p.relative_to(V1)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,target)
    paths = [*REPORT.glob("*.md"),REPORT/"freeze.json",REPORT/"evidence-ref.json",REPORT/"v1-admission-ref.json",REPORT/"v1-lock-ref.json",
             Path(__file__).resolve(),Path(review.__file__),Path(execution.__file__),Path(__file__).resolve().with_name("prepare_combination.py"),
             ROOT/"tools/research/blind-oracle-r107-20261211/review_a_accounts.py"]
    for path in paths:
        dest = payload/"repo"/path.resolve().relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,dest)
    manifest = store.freeze_tree(payload)
    members = load(payload/"artifact_bundle.json")["files"]
    receipt = dict(bundle=file_reference(store.resolve(manifest["sha256"])),handoff=put(store,V1/"handoff.json"),
                   account_index=index_ref,verified_members=len(members),payload_bytes=sum(x["byte_size"] for x in members.values()),
                   archive_root=str(store.archive_root),store_prefix=store.prefix,workload=counts)
    restore(store,receipt,out/"readback")
    immutable(REPORT/"v1-delivery-ref.json",receipt)
    print(json.dumps(receipt))


def restore(store, receipt, dest):
    ref = receipt["bundle"]
    manifest = store.resolve(ref["sha256"])
    assert file_reference(manifest) == ref
    store.restore_tree(ref["sha256"],dest)
    members = load(manifest)["files"]
    for filename,item in members.items():
        assert file_reference(dest/filename) == {"sha256":item["sha256"],"bytes":item["byte_size"]}
    assert len(members)==receipt["verified_members"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action",choices=["package","restore","verify-restored"])
    p.add_argument("--destination",type=Path)
    args = p.parse_args()
    with ServiceClient() as client:
        assert client.settings["build_sha256"]==BUILD and client.settings["port"] not in (8000,8788)
        store = store_for(client.settings)
        if args.action=="package":
            package(client,store)
        elif args.destination is None:
            p.error("Supply an evidence directory with --destination")
        elif args.action=="restore":
            restore(store,load(REPORT/"v1-delivery-ref.json"),args.destination)
        else:
            # Keep archived inputs immutable, recompute the read-only reviews into the restored copy.
            review.V1 = execution.V1 = args.destination.resolve()/"v1"
            for cid in load(review.V1/"plans.json")["candidates"]:
                review.review(client,store,cid)
