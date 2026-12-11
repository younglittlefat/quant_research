"""Bind the preaccepted C3 grids to the default stock order service."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np

from audit_source import OUTPUT, REPORT, archive, artifact_file_identity, now, save
from form_targets import IDS, checked
from ops.backtest_service.admit_research_orders import immutable, publish_spec, store_for
from ops.backtest_service.dynamic_stock_orders import form_stock_books, target_rows
from ops.backtest_service.formed_research_orders import study_matrix
from ops.backtest_service.service_client import ServiceClient
from ops.blind_oracle.stock_orders import packed_market
from quant_research_signal_runtime import dynamic_stock_execution as execution
from quant_research_blind_oracle.adapters.trend_mainboard import STOCK


def evidence(path, ref):
    assert artifact_file_identity(path) == ref, path
    return json.loads(path.read_bytes())


def compare_openings(path, boundary):
    with ZipFile(path) as z:
        meta = json.loads(z.read("metadata.json"))
        for case in boundary["examples"].values():
            col = meta["codes"].index(case["event"]["event"])
            first = col // execution.CHUNK * execution.CHUNK
            width = min(execution.CHUNK, len(meta["codes"]) - first)
            cells = np.frombuffer(z.read(f"quotes/{first}.bin"), execution.ROW).reshape(-1, width)
            for sample in case["opens"]:
                actual = cells[meta["sessions"].index(sample["session"]), col-first]
                for k in ("open", "up_limit", "halt_status", "limit_status", "adv20"):
                    assert (np.isnan(actual[k]) if sample[k] is None else actual[k] == sample[k]), (sample, k)


def prepare(client, folder):
    lock = json.loads((REPORT/"target-ref.json").read_bytes())
    freeze = json.loads((REPORT/"freeze.json").read_bytes())
    target = evidence(OUTPUT/"v1-targets.json", lock["refs"]["v1-targets"])
    boundary = evidence(OUTPUT/"opening-examples.json", json.loads((REPORT/"opening-ref.json").read_bytes()))
    assert lock["design"] == freeze["design"] and lock["definitions"] == freeze["definitions"]
    refs = freeze["sources"]
    market = json.loads(checked(OUTPUT/"r106a-market.json", refs["market"]).read_bytes())
    dates, inventory, grids = target["calendar"], target["universe"], target["grids"]
    assert dates == market["sessions"] and market["packet"]["sha256"] == STOCK
    executable = client.release/"qr-backtest.exe"
    assert artifact_file_identity(executable)["sha256"] == client.settings["build_sha256"]
    files = {Path(__file__), Path(__file__).with_name("form_targets.py"), REPORT/"design.md", REPORT/"freeze.json",
             REPORT/"target-ref.json", OUTPUT/"v1-targets.json", OUTPUT/"opening-examples.json"}
    hashes = {}
    def freeze_file(name, data):
        path = folder/(name + ".json")
        immutable(path, data)
        files.add(path)
        ref = artifact_file_identity(path)
        hashes[path] = ref["sha256"]
        return ref
    market_ref = freeze_file("market", market)
    assert market_ref["sha256"] == refs["market"]
    market_path = folder/"stock-market.zip"
    packed_receipt = folder/"packed-ref.json"
    if packed_receipt.exists():
        packed = json.loads(packed_receipt.read_bytes())
        assert packed["target"] == lock["refs"]["v1-targets"] and packed["runtime"] == market_ref
        shared = packed["shared"]
        assert artifact_file_identity(market_path) == shared
    else:
        symbols = sorted({s for grid in grids.values() for weights in grid.values() for s in weights})
        local = checked(OUTPUT/STOCK, STOCK)
        cache = SimpleNamespace(adapter=SimpleNamespace(stock_path=lambda: local), cache={})
        shared = packed_market(market_path, dates, symbols, market, None, market_ref, inventory, cache)
        cache.cache.clear()
        immutable(packed_receipt, dict(target=lock["refs"]["v1-targets"],runtime=market_ref,shared=shared))
    compare_openings(market_path, boundary)
    slots = {k:dict(slots=15 if k=="base" else 5) for k in grids}
    strategy = dict(schema="r109-mainboard-release", roles=slots, universe=inventory,
        frozen_design=lock["design"], definitions=lock["definitions"], target_packet=lock["refs"]["v1-targets"],
        program={p.name:artifact_file_identity(p) for p in [Path(__file__), Path(__file__).with_name("form_targets.py")]})
    strategy_ref = freeze_file("strategy", strategy)
    policy = "trend_stock_round_v1"
    cohort = "blind_vault"
    matrix = [dict(role=r,cohort=cohort,scenario=s) for r in grids for s in ("normal","cost","delay")]
    source = dict(schema=policy,cohort=cohort,runtime_ref=market_ref,definition_ref=strategy_ref,initial_cash=100000,
                  cost_policy=policy, opening_policy=policy,opening_clock="pre_open_v2")
    declared = dict(targets=freeze_file("grid", grids))
    matched = ["M" + e[1:] for e in IDS]
    study = dict(schema="qr-formed-research-study-v1", task_id="r109-c3-mainboard-v1",lane="trend_following",
                 formation_contract=policy,source_execution=source,accounts=matrix,candidate_roles=list(IDS),
                 base_roles=["base"],control_roles=matched,matrix_ref=freeze_file("matrix",matrix),
                 formation_ref=freeze_file("targets",declared), strategy_ref=strategy_ref,market_ref=market_ref)
    study_matrix(study,matrix)
    study_ref = freeze_file("study",study)
    store = store_for(client.settings)
    with store.batch_connections(), store.verified_cas_scope():
        formed, proof, cutoff, rows = form_stock_books(study,strategy,market,declared,grids,shared,dates,matrix,matrix,
            folder/"study.json",files,hashes,store,folder,executable,None,{},io_workers=2)
    for i,r in enumerate(matrix):
        consumed = evidence(folder/f"input-{i:03}.json",formed["accounts"][i]["input_ref"])
        assert consumed == execution.account_binding(shared,r["scenario"],target_rows(grids[r["role"]]),
            dates[0],dates[-1],slots[r["role"]]["slots"])
    admission = {k:formed[k] for k in ("formation_contract","task_id","lane","accounts","strategy_ref","market_ref","source_execution")}
    admission.update(schema="qr-research-order-admission-v2",principal="research",trial_id="r109-c3-"+study_ref["sha256"][:32],
                     build_sha256=client.settings["build_sha256"],formation_ref=proof,
                     clock=dict(information_cutoff=cutoff,execution_phase="open",timezone="Asia/Shanghai"))
    return publish_spec(client.release,folder,admission,rows)


def main():
    folder = OUTPUT/"service-v1"
    folder.mkdir(exist_ok=True)
    with ServiceClient() as client:
        spec = folder/"admitted-spec.json"
        if not spec.exists():
            spec = prepare(client, folder)
        plan = client.prepare_orders(spec)
        job = client.submit(plan)
        run = job["run_id"]
        meta = dict(at=now(), run=run, plan=plan, build=client.settings["build_sha256"], release=str(client.release))
        save(folder/"submitted.json", meta)
        print(meta, flush=True)
        client.poll_until_done(run,initial_delay=1,max_delay=5)
        result = client.verify(run,plan["trial_id"],plan["definition_sha256"],tables=True,include_plan=True)
        assert result["formation_authenticated"] and result["scope"] == "engineering" and len(result["accounts"]) == 33
        save(folder/"verified.json",result)
        save(REPORT/"service-v1-ref.json", dict(**meta, receipt=archive(folder/"verified.json")))
        print("verified", run, flush=True)


if __name__ == "__main__":
    main()
