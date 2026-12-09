"""Fixed R99 supplemental replay against the installed engineering service."""
import argparse
from pathlib import Path
from time import perf_counter
from contextlib import contextmanager
from threading import Event, Thread
import json
import psutil
from unittest.mock import patch

import numpy as np
import pyarrow.parquet as pq

from benchmark_dynamic_stock_r95 import BUILD, Inputs, Timer
from ops.backtest_service import service_client
from ops.backtest_service.admit_research_orders import immutable
from ops.backtest_service.dynamic_etf_round import read, verified_passives
from ops.backtest_service.dynamic_stock_orders import (program_identity, role_rules, stock_batch_cache,
    supplement_packs, wait_for_capacity)
from ops.backtest_service.dynamic_stock_round import CONT, run_supplements
from ops.backtest_service.service_client import ServiceClient
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signal_runtime.resource_governor import background_worker
from quant_research.adapters.order_timing import checked_events, job_event_rows, queue_spans

REPO = Path(__file__).resolve().parents[2]
ORIGINAL = REPO / "artifacts/research-sessions/research-42f5b1855fb743cf92b3026089d89c32"


@contextmanager
def telemetry(root, release):
    stop = Event()
    parent = psutil.Process()
    native = str(release / "qr-backtest.exe").casefold()
    def sample():
        with (root / "workstation.jsonl").open("w", encoding="utf8") as stream:
            while True:
                processes = {p.pid: p for p in [parent, *parent.children(recursive=True)]}
                for p in psutil.process_iter(["name", "exe"]):
                    if (p.info["exe"] or "").casefold() == native:
                        processes[p.pid] = p
                rss = 0
                threads = {}
                for p in processes.values():
                    try:
                        rss += p.memory_info().rss
                        if p.name().lower() == "qr-backtest.exe":
                            threads[str(p.pid)] = p.num_threads()
                    except psutil.NoSuchProcess:
                        continue
                print(json.dumps(dict(seconds=perf_counter(), rss=rss, available=psutil.virtual_memory().available,
                                      processes=sorted(processes), native_threads=threads)), file=stream, flush=True)
                if stop.wait(.5):
                    return
    thread = Thread(target=sample)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()


def main(root, *, warm_cache=False):
    if not __debug__ or root.is_relative_to(REPO) or root.exists():
        raise ValueError("Expected new external engineering directory")
    root.mkdir(parents=True)
    background_worker()
    spec = read(ORIGINAL / "protocol-freeze.json")
    assert spec["program"] == program_identity()
    grades = read(ORIGINAL / "diagnostics.json")
    requests = []
    for role in spec["candidate_roles"]:
        c1 = grades[role]["flags"]["C1"]
        for suffix in [*c1.get("neighbors", {}), *(["LOO"] if "loo" in c1 else [])]:
            label = role + "-" + suffix
            variant = read(ORIGINAL / "supplements" / label / "protocol-freeze.json")
            assert variant["supplement"] == label and variant["require_passive_reuse"]
            variant.update(task_id="engineering-tier-a", round_id=root.name)
            requests.append(dict(loo_day=c1["loo"]["day"] if suffix=="LOO" else None, role=role, peer=spec["controls"][role][0], variant=variant))
    assert len(requests) == 12
    timer = Timer(root / "machine.jsonl")
    with ServiceClient() as client, stock_batch_cache(), patch.object(service_client, "task_timer", return_value=timer), patch.object(
        service_client, "link_job"
    ), patch("ops.backtest_service.formed_research_orders.task_timer", return_value=timer):
        assert client.settings["environment"] == "engineering" and client.settings["store_prefix"] != "qr_"
        assert client.settings["build_sha256"] == BUILD == file_reference(client.release / "qr-backtest.exe")["sha256"]
        import inspect
        from ops.backtest_service import dynamic_stock_orders, dynamic_stock_round
        native_worker, = [p for p in psutil.process_iter(["exe"]) if p.info["exe"]
                          and Path(p.info["exe"]) == client.release / "qr-backtest.exe"
                          and p.cmdline()[1:2] == ["worker"]]
        limit = int(native_worker.environ().get("QR_BACKTEST_MAX_WORKERS", "4"))
        assert 1 <= limit <= 4
        immutable(root / "environment.json", dict(build=BUILD, environment=client.settings["environment"],
            native_worker_pid=native_worker.pid, native_worker_limit=limit, idle_threads=native_worker.num_threads(),
            store_prefix=client.settings["store_prefix"], program=program_identity(),
            inputs=[file_reference(ORIGINAL / "supplements" / r["variant"]["supplement"] / "protocol-freeze.json")
                    for r in requests], code={m.__name__: file_reference(Path(inspect.getfile(m)))
                                             for m in (dynamic_stock_orders, dynamic_stock_round)}))
        if warm_cache:
            from quant_research_signal_runtime import dynamic_stock_round as runtime
            variant = requests[0]["variant"]
            inputs = Inputs(root / "prewarm", client)
            wait_for_capacity(root, "prewarm", 1 << 30)
            started = perf_counter()
            with runtime.verified_packet(inputs.resolve(variant["packet"]), variant["packet"],
                    **supplement_packs(variant, inputs.resolve, {})) as packet:
                runtime.prewarm_packet(packet, variant)
            immutable(root / "prewarm.json", dict(seconds=perf_counter()-started))
        start = perf_counter()
        with telemetry(root, client.release), patch("quant_research.adapters.order_timing.task_timer",
                side_effect=lambda task, *args: timer if task == "engineering-tier-a" else None), patch(
                "quant_research.adapters.order_timing.link_job"):
            observations = run_supplements(client, root, requests, lambda path: Inputs(path, client))
        wall = perf_counter() - start
        immutable(root / "wall.json", dict(seconds=wall))
        samples = [json.loads(line) for line in (root / "workstation.jsonl").read_bytes().splitlines()]
        assert samples and min(s["available"] for s in samples) >= 8 << 30
        immutable(root / "observations.json", observations)
        job, = read(root / "supplement-manifest.json")["jobs"]
        folder = root / "supplements" / job["protocol"]["supplement"]
        receipt = read(folder / "service" / CONT / "verified.json")
        events = list(checked_events(job_event_rows(client.settings, receipt["run_id"])))
        immutable(root / "queue.json", list(queue_spans(events, receipt["run_id"], "engineering-tier-a", "trend_following", root.name)))
        before = {}
        for req in requests:
            name = req["variant"]["supplement"]
            prior = read(ORIGINAL / "supplements" / name / "service" / CONT / "verified.json")
            archived = ORIGINAL / "supplements" / name
            prepared = read(archived / "service" / CONT / "prepared.json")
            native = client.verify(prior["run_id"], prior["trial_id"], prepared["definition_sha256"], tables=True)
            assert native["formation_authenticated"] and native["accounts"] == prior["accounts"]
            assert native["artifact"] == prior["artifact"] and len(prior["accounts"]) == 6
            old_grid = read(archived / "studies" / (CONT + "-grid.json"))
            new_grid = read(folder / "studies" / (CONT + "-grid.json"))
            for old, new in job["bindings"][name].items():
                assert old_grid[old] == new_grid[new], (name, old)
            for account in prior["accounts"]:
                before[job["bindings"][name][account["role"]], account["scenario"]] = account
            role = req["role"]
            c1 = grades[role]["flags"]["C1"]
            suffix = name[len(role)+1:]
            golden = c1["loo"] if suffix == "LOO" else c1["neighbors"][suffix]
            if suffix == "LOO":
                assert golden["day"] == req["variant"]["roles"][role]["override_day"]
            for field in ("calendar_cagr", "net_excess", "bootstrap_se", "factor"):
                assert golden[field] == observations[name][field], (name, field)
            assert np.mean([observations[role+"-"+k]["calendar_cagr"] for k in c1["neighbors"]]) == c1["neighbor_mean"]
        exact = []
        assert len(receipt["accounts"]) == len(before) == 72
        for account in receipt["accounts"]:
            old = before.pop((account["role"], account["scenario"]))
            originals = {t["name"]: t for t in old["tables"]}
            assert len(originals) == len(account["tables"]) == 8
            for table in account["tables"]:
                prior = originals.pop(table["name"])
                paths = [Path(t["path"]) for t in (table, prior)]
                assert (file_reference(paths[0]) == file_reference(paths[1])
                        == {k: table[k] for k in ("sha256","bytes")} == {k: prior[k] for k in ("sha256","bytes")})
                left, right = (pq.read_table(path) for path in paths)
                assert left.equals(right, check_metadata=True)
                exact.append([account["role"], account["scenario"], table["name"], prior["sha256"]])
        assert not before and len(exact) == 576
        immutable(root / "exact.json", exact)
        inputs = Inputs(root / "origins", client)
        for cohort, parent in spec["passive_references"].items():
            studies = ORIGINAL / "studies"
            origin = verified_passives(client, inputs, parent, cohort, file_reference(studies / (cohort+"-market.json")),
                read(studies / (cohort+"-grid.json")), spec["base_roles"], stock_roles=role_rules(spec))
            assert origin and len(origin[1]["accounts"]) == 12
            immutable(inputs.root / (cohort+"-verified.json"), origin[1])
        assert len(spec["passive_references"]) == 9


def check_primary_identity(root):
    from r99_identity_observer import R99Identity
    from ops.backtest_service.dynamic_stock_orders import prepare_batch
    from ops.backtest_service.dynamic_etf_round import measured

    if not __debug__ or root.is_relative_to(REPO) or root.exists():
        raise ValueError("Expected new external engineering directory")
    root.mkdir(parents=True)
    background_worker()
    with ServiceClient() as client, stock_batch_cache(), telemetry(root, client.release):
        assert client.settings["environment"] == "engineering" and client.settings["store_prefix"] != "qr_"
        assert client.settings["build_sha256"] == BUILD
        inputs = Inputs(root / "studies", client)
        protocol = ORIGINAL / "protocol-freeze.json"
        spec = read(protocol)
        from test_dynamic_stock_r99 import object_path
        face = spec["face_values_ref"]
        inputs.local[face["sha256"]] = object_path(face)
        studies, _ = measured(root, "prepare_and_verify", prepare_batch, client, inputs, spec, inputs.pin(protocol),
                              identity_observer=R99Identity())
        assert len(studies) == 9
        for cohort in studies:
            for kind in ("grid", "factor", "theory", "prefixes"):
                filename = cohort + "-" + kind + ".json"
                assert file_reference(inputs.root / filename) == file_reference(ORIGINAL / "studies" / filename)
            assert len(read(root / "service" / cohort / "passive-verified.json")["accounts"]) == 12


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--identity", action="store_true")
    parser.add_argument("--warm-cache", action="store_true")
    args = parser.parse_args()
    if args.identity:
        check_primary_identity(args.output.resolve())
    else:
        main(args.output.resolve(), warm_cache=args.warm_cache)
