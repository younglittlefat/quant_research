"""Admit the accepted C4 targets and execute one V1 plan at a time."""
import argparse
import json
import subprocess

import pandas as pd

from freeze import BASE, BUILD, HERE, REPORT, ROOT, SCENARIOS, WORK, file_reference, identity, load, now, write
from combination_v1 import EngineeringInputs, PlanRegistry, ServiceClient, archive_order_inputs
from combination_v1 import check_input, frame_for, publish_spec, put, reader_for, store_for, validate_tables, verified

V1 = WORK / "v1-formed-members"
MATRIX_REF = REPORT / "v1-verified-admission-ref.json"
TASK = "r109-c4-turnover-v1-20261211"


def stage(reader):
    evidence = load(REPORT / "evidence-ref.json")
    verification = reader.json(evidence["members"]["verification.json"])
    freeze_ref = verification["freeze"]
    assert file_reference(REPORT / "freeze.json") == freeze_ref
    frozen = reader.json(freeze_ref)
    assert all(file_reference(ROOT/p) == ref for p,ref in (frozen["code"]|frozen["historical_sources"]).items())
    targets_ref = evidence["members"]["targets.json"]
    assert targets_ref == verification["targets"]
    grids = reader.json(targets_ref)
    assert all(identity(grids[c]) == v["target_sha256"] for c,v in verification["variants"].items())
    return frozen, grids, verification


def prepare(client, store, accepted):
    reader = reader_for(store)
    previous_ref = load(REPORT/"v1-admission-ref.json")["plans"]
    previous = reader.json(previous_ref)
    rejected = client.status(load(WORK/"v1/T01/job.json")["run_id"])
    assert rejected["state"]=="verification_failed" and rejected["exposed_at"] is None
    assert rejected["failure"]=="invalid_cash_orders_contract"
    write(V1/"first-attempt-status.json",rejected)
    frozen, grids, verification = stage(reader)
    templates = {c["scenario"]:reader.json(c["input_ref"]) for c in frozen["controls"] if c["stream"]=="C03"}
    days = templates["normal"]["account"]["sessions"]
    codes = templates["normal"]["account"]["codes"]
    assert codes == reader.json(frozen["parent_ref"])["universe"]
    for label in ("C03", BASE):
        c = next(c for c in frozen["controls"] if c["stream"]==label)
        receipt = verified(client,c["run_id"],c["trial_id"],c["definition_sha256"],c["artifact"]["sha256"])
        write(V1 / (label+"-receipt.json"),receipt)
    implementations = [HERE/"v1.py",HERE/"review.py",
                       ROOT/"tools/research/blind-oracle-r108-20261211/review_combination_v1.py",
                       ROOT/"tools/research/blind-oracle-r107-20261211/review_a_accounts.py"]
    source = dict(accepted=accepted, freeze=verification["freeze"],targets=verification["targets"],
                  previous_plans=previous_ref,failed_attempt=put(store,V1/"first-attempt-status.json"),
                  code={p.relative_to(ROOT).as_posix():put(store,p) for p in implementations})
    write(V1/"source.json",source)
    source_ref = put(store,V1/"source.json")
    plans, cells = {}, list(frozen["controls"])
    for cid,c in frozen["candidates"].items():
        grid = grids[cid]
        frame = frame_for(grid,days,codes)
        ready = pd.DataFrame({"risk_ready":frame.index.strftime("%Y-%m-%d").isin(grid)},index=frame.index)
        folder = V1/cid
        folder.mkdir(parents=True,exist_ok=True)
        inputs = EngineeringInputs(folder)
        members, roles, bindings, rows = {}, {"candidate":{}}, [], []
        for name,table in (("frozen_targets",frame),("formation_receipt",ready)):
            path = folder / ("candidate-"+name+".parquet")
            if path.exists():
                pd.testing.assert_frame_equal(pd.read_parquet(path),table.reset_index(),check_exact=True)
            else:
                table.reset_index().to_parquet(path,index=False)
            members[path.name] = inputs.pin(path)
            roles["candidate"][name] = dict(file=path.name,ref=members[path.name])
        proof = inputs.save("formation",dict(schema="qr-order-aer-formation-v1",roles=roles,
                                             members=members,order_formation_build=BUILD))
        strategy = inputs.save("strategy",dict(candidate_id=cid,definition=c,source_freeze_ref=source_ref,
                                               grids={"candidate":grid}))
        for sc in SCENARIOS:
            template = templates[sc]
            body = dict(template,account=dict(template["account"],targets=frame.to_numpy().tolist(),
                                              target_event_dates=sorted(grid)))
            check_input(body,template,grid,frame,"candidate",sc)
            ref = inputs.save(sc,body)
            formed = subprocess.check_output([client.release/"qr-backtest.exe","form-target-orders",
                                              inputs.resolve(ref),ref["sha256"]])
            order = inputs.save(sc+"-orders",json.loads(formed))
            axes = dict(role="candidate",scenario=sc,cohort="blind_vault")
            bindings.append(dict(**axes,input_ref=ref,orders_ref=order,account_rule="etf_formed_cash_v1"))
            rows.append(dict(**axes,input_sha256=ref["sha256"],orders_ref=order))
        archive_order_inputs(store,{p:h for h,p in inputs.paths.items()},io_workers=4)
        tables = validate_tables(reader,grid,frame,roles["candidate"])
        for b in bindings:
            old, = [r for r in previous["cells"] if r["stream"]==cid and r["scenario"]==b["scenario"]]
            assert old["input_ref"]==b["input_ref"] and old["orders_ref"]==b["orders_ref"]
            assert old["formation_tables"]==tables and old["grid_sha256"]==identity(grid)
            check_input(reader.json(b["input_ref"]),templates[b["scenario"]],grid,frame,"candidate",b["scenario"])
        trial = "r109-c4-v1-"+cid.lower()+"-"+c["definition_sha256"][:12]
        admission = dict(schema="qr-research-order-admission-v2",principal="research",trial_id=trial,
                         task_id=TASK,lane="adaptive_etf_rotation",build_sha256=BUILD,formation_contract="aer_reconstruction",
                         strategy_ref=strategy,market_ref=frozen["market_ref"],accounts=bindings,formation_ref=proof,
                         clock=dict(information_cutoff=days[-1],execution_phase="open",timezone="Asia/Shanghai"))
        spec = publish_spec(client.release,folder,admission,rows)
        summary = client.prepare_orders(spec)
        plan = PlanRegistry([],plan_dir=client.release/"plans").get(trial,summary["definition_sha256"],"research")
        assert summary["formation_authenticated"] and summary["plan_revision"] == plan["plan_revision"]
        assert plan["execution"]["accounts"] == bindings and plan["build_sha256"] == BUILD
        write(folder/"plan.json",plan)
        plans[cid] = {k:plan[k] for k in ("trial_id","task_id","definition_sha256","plan_revision","lane","build_sha256")}
        for b in bindings:
            cells.append(dict(**plans[cid],**b,stream=cid,origin="R109",admission_ref=plan["execution"]["admission_ref"],
                              strategy_ref=strategy,formation_ref=proof,formation_tables=tables,grid_sha256=identity(grid)))
        print("registered",cid,trial,flush=True)
    assert len(plans)==5 and len(cells)==21
    write(V1/"plans.json",dict(source=source_ref,plans=plans,cells=cells))
    write(MATRIX_REF,dict(plans=put(store,V1/"plans.json"),source=source_ref,accepted=accepted))


def execute(client, store, cid):
    reader = reader_for(store)
    matrix = reader.json(load(MATRIX_REF)["plans"])
    source = reader.json(matrix["source"])
    assert all(file_reference(ROOT/p)==ref for p,ref in source["code"].items())
    plan = matrix["plans"][cid]
    folder = V1/cid
    job_file = folder/"job.json"
    if not job_file.exists():
        job = client.submit(plan)
        write(job_file,dict(run_id=job["run_id"],submit_ack=now(),trial_id=plan["trial_id"],
                            definition_sha256=plan["definition_sha256"]))
    job = load(job_file)
    assert job["trial_id"]==plan["trial_id"] and job["definition_sha256"]==plan["definition_sha256"]
    client.poll_until_done(job["run_id"],initial_delay=.5,max_delay=2.)
    receipt = verified(client,job["run_id"],plan["trial_id"],plan["definition_sha256"])
    assert receipt["verified_plan"]==load(folder/"plan.json") and len(receipt["accounts"])==3
    write(folder/"receipt.json",receipt)
    from review import review
    review(client,store,cid,matrix)
    print(cid,job["run_id"],receipt["artifact"],flush=True)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("prepare","run"))
    p.add_argument("--acceptance")
    p.add_argument("--candidate")
    args=p.parse_args()
    with ServiceClient() as client:
        assert client.settings["port"] not in (8788,8000)
        assert client.settings["build_sha256"]==file_reference(client.release/"qr-backtest.exe")["sha256"]==BUILD
        store=store_for(client.settings)
        if args.action=="prepare" and args.acceptance:
            prepare(client,store,args.acceptance)
        elif args.action=="run" and args.candidate:
            execute(client,store,args.candidate)
        else:
            p.error("prepare requires --acceptance; run requires --candidate")
