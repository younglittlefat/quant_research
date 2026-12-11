"""Admit all R108-C V1 plans before any submission; resume by immutable plan/run."""
import argparse
import json
from pathlib import Path
import subprocess
import time

import pandas as pd

from ops.backtest_service.admit_research_orders import archive_order_inputs, immutable, publish_spec, store_for
from ops.backtest_service.formed_research_orders import check_etf_targets
from ops.backtest_service.service_client import ServiceClient
from ops.blind_oracle.etf_orders import EngineeringInputs
from quant_research.adapters.readback import FrozenReadback
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.protocol import PlanRegistry
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from prepare_combination import REPORT, ROOT, WORK, dense, identity, load, now

V1 = WORK / "v1"
TASK = "r108-c-factorial-v1-20261211"
ACCEPTED = "0895ee8285e39136515b2d47dd86910d27dda31a"
FREEZE = "b9c3f30a370331c5b2861ffddaad8fd0b44aeae163f45cf090a0246cdb437b6f"
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
BASE = "broad_liquid_20"
BASE_RUN = ("9d478555ca9a42eabc22edaacb4fa0d1", "7fb6f86f56918cecb8f7a7695494d40aaed1d2af69df76fe3dcf04ab41356d48")
SCENARIOS = ("normal","cost","delay")


def record(phase, **fields):
    with (V1/"activity.jsonl").open("a", encoding="utf-8") as log:
        print(json.dumps(dict(at=now(),phase=phase,**fields),ensure_ascii=False), file=log)


def put(store, path):
    ref = archive_approved_bytes(store, path.read_bytes())
    assert file_reference(store.resolve(ref["sha256"])) == ref
    return ref


def verified(client, run_id, trial, definition, expected=None):
    status = client.status(run_id)
    assert (status["state"],status["trial_id"],status["definition_sha256"]) == ("succeeded",trial,definition)
    v = client.verify(run_id,trial,definition,tables=True,include_plan=True)
    assert (v["run_id"],v["scope"],v["build_sha256"],v["formation_authenticated"]) == (run_id,"engineering",BUILD,True)
    assert v["verified_accounts"] == len(v["accounts"]) and (expected is None or v["artifact"]["sha256"] == expected)
    return v


def reader_for(store):
    def resolve(ref):
        path = store.resolve(ref["sha256"])
        assert path.stat().st_size == ref["bytes"]
        return path
    return FrozenReadback(resolve)


def stage1(reader):
    freeze_path = REPORT/"freeze.json"
    assert file_reference(freeze_path)["sha256"] == FREEZE
    frozen = load(freeze_path)
    assert all(file_reference(ROOT/p)==r for p,r in frozen["sources"].items())
    refs = load(REPORT/"evidence-ref.json")
    grids = reader.json(refs["members"]["targets.json"])
    evidence = reader.json(refs["members"]["close-only.json"])
    assert evidence["source_freeze"] == file_reference(freeze_path)
    assert len(grids) == len({identity(g) for g in grids.values()}) == 13
    for cid,c in frozen["candidates"].items():
        assert identity(grids[cid]) == evidence["effects"][cid]["sha256"]
    return frozen, grids, refs


def frame_for(grid, days, codes):
    return pd.DataFrame(dense(grid,days,codes), index=pd.to_datetime(days),columns=codes).rename_axis("formation_date")


def check_input(body, template, grid, frame, role, scenario):
    assert body["schema"] == template["schema"] == "qr-etf-formed-orders-v1"
    account = body["account"]
    # Compare the full inherited contract (quotes, eligibility, events, cash and fees).
    for key in set(account) | set(template["account"]):
        if key not in {"item_id","targets","target_event_dates"}:
            assert account[key] == template["account"][key], key
    assert account["item_id"] == role and account["initial_cash"] == 50000 and account["opening_clock"] == "pre_open_v2"
    assert account["cost_bps"] == (10 if scenario=="cost" else 5)
    assert account["execution_lag"] == (2 if scenario=="delay" else 1)
    assert account.get("execution_policy") == ({"commission_rate":.0006,"min_fee":5.} if scenario=="cost" else None)
    check_etf_targets(account,frame,event_days=sorted(grid))


def validate_tables(reader, grid, frame, role_proof):
    refs = {k:r["ref"] for k,r in role_proof.items()}
    original = reader.table(refs["frozen_targets"]).to_pandas().set_index("formation_date")
    ready = reader.table(refs["formation_receipt"]).to_pandas().set_index("formation_date")
    pd.testing.assert_frame_equal(original,frame,check_exact=True,check_names=False)
    assert ready.index.equals(frame.index) and list(ready.loc[ready.risk_ready].index.strftime("%Y-%m-%d")) == sorted(grid)
    return refs


def reuse_controls(client,reader,frozen,grids):
    sources = {k:(t["original"]["run_id"],t["original"]["artifact_sha256"]) for k,t in frozen["selection"].items()}
    sources[BASE] = BASE_RUN
    cells, originals = {}, {}
    (V1/"originals").mkdir(exist_ok=True)
    for label,(run,sha) in sources.items():
        job = client.status(run)
        v = verified(client,run,job["trial_id"],job["definition_sha256"],sha)
        immutable(V1/"originals"/(label+".json"),v)
        originals[label] = v
    source_accounts = originals["P00"]["verified_plan"]["execution"]["accounts"]
    templates = {row["scenario"]:reader.json(row["input_ref"]) for row in source_accounts if row["role"]=="candidate"}
    for label,v in originals.items():
        role = "base" if label == BASE else "candidate"
        plan = v["verified_plan"]
        ex = plan["execution"]
        admission = reader.json(ex["admission_ref"])
        assert admission["market_ref"] == frozen["source_market_ref"] and ex["formation_contract"] == "aer_reconstruction"
        strategy = reader.json(admission["strategy_ref"])
        assert strategy["grids"][role] == grids[label]
        if label != BASE:
            assert admission["strategy_ref"] == frozen["selection"][label]["original"]["strategy_ref"]
        proof = reader.json(admission["formation_ref"])
        assert proof["order_formation_build"] == BUILD
        frame = frame_for(grids[label],templates["normal"]["account"]["sessions"],frozen["universe"])
        tables = validate_tables(reader,grids[label],frame,proof["roles"][role])
        for row in (r for r in ex["accounts"] if r["role"] == role):
            scenario = row["scenario"]
            assert row["cohort"] == "blind_vault" and row["account_rule"] == "etf_formed_cash_v1"
            check_input(reader.json(row["input_ref"]),templates[scenario],grids[label],frame,role,scenario)
            cells[(label,scenario)] = dict(stream=label,role=role,scenario=scenario,origin="R107",
                run_id=v["run_id"],artifact=v["artifact"],trial_id=plan["trial_id"],definition_sha256=plan["definition_sha256"],
                plan_revision=plan["plan_revision"],admission_ref=ex["admission_ref"],formation_ref=admission["formation_ref"],
                strategy_ref=admission["strategy_ref"],grid_sha256=identity(grids[label]),formation_tables=tables,
                input_ref=row["input_ref"],orders_ref=row["orders_ref"])
    assert len(cells) == 15
    return templates, cells


def admit_one(client,store,reader,frozen,grids,source_ref,templates,cid,role_map):
    folder = V1/cid
    folder.mkdir(exist_ok=True)
    inputs = EngineeringInputs(folder)
    bindings, rows, roles, members = [],[],{},{}
    dates = templates["normal"]["account"]["sessions"]
    for role,label in role_map.items():
        grid = grids[label]
        frame = frame_for(grid,dates,frozen["universe"])
        event = pd.DataFrame({"risk_ready":frame.index.strftime("%Y-%m-%d").isin(grid)},index=frame.index)
        roles[role] = {}
        for key, table in [("frozen_targets",frame),("formation_receipt",event)]:
            path = folder/f"{role}-{key}.parquet"
            table.reset_index().to_parquet(path,index=False)
            members[path.name] = inputs.pin(path)
            roles[role][key] = dict(file=path.name,ref=members[path.name])
        for scenario in SCENARIOS:
            template = templates[scenario]
            body = dict(template,account=dict(template["account"],item_id=role,targets=frame.to_numpy().tolist(),
                                              target_event_dates=sorted(grid)))
            check_input(body,template,grid,frame,role,scenario)
            source = inputs.save(role+"-"+scenario,body)
            # Native order formation and its exact input digest are bound in the plan.
            output = subprocess.check_output([client.release/"qr-backtest.exe","form-target-orders",
                                              inputs.resolve(source),source["sha256"]])
            orders = inputs.save(role+"-"+scenario+"-orders",json.loads(output))
            axes = dict(role=role,cohort="blind_vault",scenario=scenario)
            bindings.append(dict(**axes,account_rule="etf_formed_cash_v1",input_ref=source,orders_ref=orders))
            rows.append(dict(**axes,input_sha256=source["sha256"],orders_ref=orders))
    proof = inputs.save("formation",dict(schema="qr-order-aer-formation-v1",roles=roles,members=members,order_formation_build=BUILD))
    strategy = inputs.save("strategy",dict(candidate_id=cid,definition=frozen["candidates"][cid],
        source_freeze_ref=source_ref,roles=role_map,grids={r:grids[s] for r,s in role_map.items()}))
    archive_order_inputs(store,{p:h for h,p in inputs.paths.items()},io_workers=4)
    # Read CAS objects consumed by the service and compare against the Stage 1 grid.
    for row in bindings:
        role,scenario = row["role"],row["scenario"]
        g = grids[role_map[role]]
        frame = frame_for(g,dates,frozen["universe"])
        validate_tables(reader,g,frame,roles[role])
        check_input(reader.json(row["input_ref"]),templates[scenario],g,frame,role,scenario)
    trial = "r108-c-v1-"+cid.lower()+"-"+frozen["candidates"][cid]["definition_sha256"][:12]
    admission = dict(schema="qr-research-order-admission-v2",principal="research",trial_id=trial,
                     task_id=TASK,lane="adaptive_etf_rotation",build_sha256=BUILD,formation_contract="aer_reconstruction",
                     strategy_ref=strategy,market_ref=frozen["source_market_ref"],accounts=bindings,formation_ref=proof,
                     clock=dict(information_cutoff=dates[-1],execution_phase="open",timezone="Asia/Shanghai"))
    spec = publish_spec(client.release,folder,admission,rows)
    registered = client.prepare_orders(spec)
    plan = PlanRegistry([],plan_dir=client.release/"plans").get(trial,registered["definition_sha256"],"research")
    assert registered["formation_authenticated"] and registered["plan_revision"] == plan["plan_revision"]
    assert plan["execution"]["accounts"] == bindings and plan["build_sha256"] == BUILD
    immutable(folder/"plan.json",plan)
    return plan, admission, roles


def prepare(client,store):
    started = time.monotonic()
    reader = reader_for(store)
    frozen,grids,refs = stage1(reader)
    templates,cells = reuse_controls(client,reader,frozen,grids)
    claimed, plans = set(),{}
    roles = {}
    for cid,c in frozen["candidates"].items():
        roles[cid] = {"candidate":cid}
        b = "P00+"+c["B"]
        if b not in claimed:
            roles[cid]["b_only"] = b
            claimed.add(b)
    source = dict(schema="r108-c-v1-admission-source",accepted_main=ACCEPTED,stage1_freeze=file_reference(REPORT/"freeze.json"),
                  stage1_bundle=refs["bundle"],compiled_rust=BUILD,targets=refs["members"]["targets.json"],
                  market_ref=frozen["source_market_ref"],cash_cny=50000,window=frozen["windows"]["V1"],roles=roles,
                  code={p:file_reference(ROOT/p) for p in [
                    "tools/research/blind-oracle-r108-20261211/combination_v1.py",
                    "ops/backtest_service/admit_research_orders.py","ops/backtest_service/service_client.py",
                    "ops/backtest_service/formed_research_orders.py","ops/blind_oracle/etf_orders.py",
                    "tools/research/blind-oracle-r108-20261211/prepare_combination.py",
                    "tools/research/blind-oracle-r107-20261211/review_a_accounts.py"]},
                  historical_bindings=list(cells.values()))
    # Keep the already admitted C01 source identity across the registration-reader repair.
    # The supplemental source binds the bytes used to finish this operation.
    program = "tools/research/blind-oracle-r108-20261211/combination_v1.py"
    actual_code = source["code"].copy()
    if (V1/"source.json").exists():
        saved = load(V1/"source.json")
        if saved["code"][program] != actual_code[program]:
            assert file_reference(V1/"source.json")["sha256"] == "e1ca72855ab467f0007994fd50f7dc669eee0b1179b929963a57c0bb64142cf5"
            source["code"][program] = saved["code"][program]
    immutable(V1/"source.json",source)
    source_ref = put(store,V1/"source.json")
    for cid,mapping in roles.items():
        plan,admission,proof = admit_one(client,store,reader,frozen,grids,source_ref,templates,cid,mapping)
        ex = plan["execution"]
        plans[cid] = {k:plan[k] for k in ("trial_id","task_id","lane","definition_sha256","plan_revision","build_sha256")}
        for row in ex["accounts"]:
            role, scenario = row["role"],row["scenario"]
            label = mapping[role]
            cells[(label,scenario)] = dict(stream=label,role=role,scenario=scenario,origin="R108",job_candidate=cid,
                **plans[cid],admission_ref=ex["admission_ref"],strategy_ref=admission["strategy_ref"],
                formation_ref=admission["formation_ref"],formation_tables={k:v["ref"] for k,v in proof[role].items()},
                grid_sha256=identity(grids[label]),input_ref=row["input_ref"],orders_ref=row["orders_ref"])
        record("plan_registered",candidate=cid,trial_id=plan["trial_id"],cells=len(ex["accounts"]))
    assert set(cells) == {(g,s) for g in grids for s in SCENARIOS}
    matrix = dict(source=source_ref,executed_code=actual_code,plans=plans,cells=list(cells.values()),candidates=frozen["candidates"],cohort="blind_vault",
                  reused=15,new_cells=24,submitted_at_freeze=0,role_order=["candidate","original","A-only","B-only","Base"])
    immutable(V1/"plans.json",matrix)
    ref = put(store,V1/"plans.json")
    immutable(REPORT/"v1-admission-ref.json",dict(plans_ref=ref,source_ref=source_ref,accepted_main=ACCEPTED,
              stage1_freeze_sha256=FREEZE,build=BUILD,port=client.settings["port"],plans=plans,reused_cells=15,new_cells=24))
    record("all_plans_frozen",wall_seconds=time.monotonic()-started,ref=ref)


def execute(client,store,cid):
    ref = load(REPORT/"v1-admission-ref.json")
    matrix = reader_for(store).json(ref["plans_ref"])
    assert file_reference(V1/"plans.json") == ref["plans_ref"]
    source = reader_for(store).json(matrix["source"])
    assert source["accepted_main"] == ACCEPTED and all(file_reference(ROOT/p)==r for p,r in matrix["executed_code"].items())
    plan = matrix["plans"][cid]
    folder = V1/cid
    job_path = folder/"job.json"
    if not job_path.exists():
        job = client.submit(plan)
        immutable(job_path,dict(run_id=job["run_id"],trial_id=plan["trial_id"],definition_sha256=plan["definition_sha256"]))
        record("submitted",candidate=cid,run_id=job["run_id"])
    job = load(job_path)
    assert job["trial_id"] == plan["trial_id"] and job["definition_sha256"] == plan["definition_sha256"]
    client.poll_until_done(job["run_id"],initial_delay=.5,max_delay=2.)
    receipt = verified(client,**{k:job[k] for k in ("run_id",)},trial=plan["trial_id"],definition=plan["definition_sha256"])
    assert receipt["verified_plan"]["execution"] == load(folder/"plan.json")["execution"]
    immutable(folder/"receipt.json",receipt)
    record("verified",candidate=cid,run_id=job["run_id"],artifact=receipt["artifact"],accounts=len(receipt["accounts"]))
    print(cid,job["run_id"],receipt["artifact"],flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=["prepare","execute"])
    parser.add_argument("--candidate",choices=["C01","C02","C03","C04","C05"])
    args = parser.parse_args()
    V1.mkdir(parents=True,exist_ok=True)
    with ServiceClient() as client:
        assert client.settings["port"] not in (8000,8788) and file_reference(client.release/"qr-backtest.exe")["sha256"] == client.settings["build_sha256"] == BUILD
        store = store_for(client.settings)
        if args.phase == "prepare":
            prepare(client,store)
        else:
            if not args.candidate:
                parser.error("execute requires --candidate")
            execute(client,store,args.candidate)
