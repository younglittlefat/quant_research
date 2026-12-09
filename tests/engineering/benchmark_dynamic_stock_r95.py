"""Replay R95 in an isolated engineering output directory with report-only R94 passives."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import time

import pandas as pd

from ops.backtest_service.admit_research_orders import immutable, prepare, store_for
from ops.backtest_service.dynamic_etf_round import RoundInputs, measured
from ops.backtest_service.dynamic_stock_orders import prepare_batch, fund_batch, stock_batch_cache
from ops.backtest_service.dynamic_stock_round import write_report
from ops.backtest_service.service_client import ServiceClient
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signal_runtime.resource_governor import background_worker

REPO = Path(__file__).resolve().parents[2]
ORIGINAL = REPO / "artifacts/research-sessions/research-75b020b725324c5aa967736f81e0ce64"
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"


def read(path):
    return json.loads(path.read_bytes())


class Inputs(RoundInputs):
    def __init__(self, folder, client):
        self.root = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.service = store_for(client.settings)
        self.local = {}

    def pin(self, path):
        ref = file_reference(path)
        self.local[ref["sha256"]] = path
        self.service.register_objects([self.service.stage_object(path, ref["sha256"])])
        return ref

    def resolve(self, ref):
        if ref["sha256"] in self.local:
            return self.local[ref["sha256"]]
        return self.service.resolve_many([ref["sha256"]], expected_sizes={ref["sha256"]: ref["bytes"]})[
            ref["sha256"]
        ]


class Timer:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def stage(self, phase, **fields):
        start = time.time_ns()
        try:
            yield
        finally:
            with self.path.open("a") as stream:
                print(json.dumps(dict(phase=phase, start=start, end=time.time_ns())), file=stream)


def admit_subset(client, folder, study, trial, *, store):
    folder.mkdir(parents=True, exist_ok=True)
    args = argparse.Namespace(
        source_release=client.release,
        release=client.release,
        output=folder,
        order_trial=trial,
        formed_study_sha256=study["sha256"],
        trial_id=None,
        definition_sha256=None,
        candidate=None,
        cohort=None,
    )
    path = folder / "formation/admitted-spec.json"
    if not path.exists():
        prepare(
            args,
            timer=Timer(folder.parent.parent / "service-stages.jsonl"),
            store=store,
            stock_report_passives=True,
        )
    proof = read(folder / "formation/formation.json")
    assert proof["formed_study_ref"] == study
    assert proof["details"]["engineering_report_only_passives"] == sorted(
        read(ORIGINAL / "protocol-freeze.json")["base_roles"]
    )
    assert len(proof["accounts"]) == len(read(path)["accounts"]) == 30
    return path


def separated_passives(folder, receipt):
    spec = read(ORIGINAL / "protocol-freeze.json")
    cohort = folder.name
    parent = spec["passive_references"][cohort]
    with ServiceClient() as client:
        original_passives = client.verify(
            parent["run_id"], parent["trial_id"], parent["definition_sha256"], tables=True, include_plan=True
        )
    assert (
        original_passives["artifact"] == parent["artifact"] and original_passives["formation_authenticated"]
    )
    plan = original_passives.pop("verified_plan")
    old = plan["execution"]["source_execution"]
    current = read(folder / "service-plan.json")["execution"]["source_execution"]
    assert old["runtime_ref"] == current["runtime_ref"] and old["cohort"] == current["cohort"] == cohort
    target = read(folder / "formation/formation.json")["details"]
    with ServiceClient() as client:
        store = store_for(client.settings)
        old_admit = read(store.resolve(plan["execution"]["admission_ref"]["sha256"]))
        old_details = read(store.resolve(old_admit["formation_ref"]["sha256"]))["details"]
        assert all(
            old_details["roles"][r] == target["roles"][r]
            and old_details["targets"][r] == target["targets"][r]
            for r in spec["base_roles"]
        )
    comparison = read(ORIGINAL / "service" / cohort / "passive-verified.json")
    rows = [a for a in original_passives["accounts"] if a["role"] in spec["base_roles"]]
    assert len(rows) == 12 and rows == comparison["accounts"]
    assert all(len(a["tables"]) == 8 for a in rows)
    assert len(receipt["accounts"]) == 30
    immutable(folder / "engineering-comparison.json", dict(origin=parent, accounts=rows))
    return dict(receipt, accounts=receipt["accounts"] + rows)


def compare_tables(folder, spec):
    checked = []
    for cohort in spec["periods"]:
        old = read(ORIGINAL / "service" / cohort / "verified.json")
        current = read(folder / "service" / cohort / "verified.json")
        before = {(a["role"], a["scenario"]): a for a in old["accounts"]}
        assert len(before) == len(current["accounts"]) == 30
        for a in current["accounts"]:
            prior = before[a["role"], a["scenario"]]
            old_tables = {t["name"]: t for t in prior["tables"]}
            assert len(old_tables) == len(a["tables"]) == 8
            for t in a["tables"]:
                right = old_tables[t["name"]]
                paths = [Path(x["path"]) for x in (right, t)]
                for path, ref in zip(paths, (right, t)):
                    assert file_reference(path) == {k: ref[k] for k in ("bytes", "sha256")}
                pd.testing.assert_frame_equal(*(pd.read_parquet(p) for p in paths), check_exact=True)
                checked.append([cohort, a["role"], a["scenario"], t["name"], right["sha256"], t["sha256"]])
    assert len(checked) == 2160
    immutable(folder / "exact-tables.json", checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trial-prefix", required=True)
    args = parser.parse_args()
    folder = args.output.resolve()
    if not __debug__ or folder == REPO or folder.is_relative_to(REPO / "artifacts/research-sessions"):
        raise ValueError("Use assertion-enabled Python and an isolated engineering output directory")
    spec = read(ORIGINAL / "protocol-freeze.json")
    assert os.environ["PYTHONHASHSEED"] == "0"
    background_worker()
    with ServiceClient() as client, stock_batch_cache() as cache:
        assert client.settings["build_sha256"] == spec["build_sha256"] == BUILD
        assert client.settings["environment"] == "engineering" and client.settings["store_prefix"] != "qr_"
        inputs = Inputs(folder / "studies", client)
        studies_file = inputs.root / "studies.json"
        if studies_file.exists():
            studies = read(studies_file)
            counts = {c: len(read(inputs.root / (c + "-market.json"))["sessions"]) for c in studies}
        else:
            studies, counts = measured(
                folder,
                "prepare_batch",
                prepare_batch,
                client,
                inputs,
                spec,
                inputs.pin(ORIGINAL / "protocol-freeze.json"),
                report_passives=True,
            )
        for cohort in studies:
            for suffix in ("grid", "factor", "prefixes", "theory"):
                name = f"{cohort}-{suffix}.json"
                assert read(ORIGINAL / "studies" / name) == read(inputs.root / name), name
        print("nine formation grids, factors, prefixes and theoretical accounts exact", flush=True)
        immutable(
            folder / "execution-environment.json",
            dict(build_sha256=client.settings["build_sha256"], environment="engineering"),
        )
        results = measured(
            folder,
            "fund_batch",
            fund_batch,
            client,
            folder,
            args.trial_prefix,
            studies,
            counts,
            prepare_study=admit_subset,
            read_comparison=separated_passives,
        )
        measured(
            folder,
            "write_report",
            write_report,
            folder,
            spec,
            results,
            read(ORIGINAL / "diagnostics.json"),
            folder / "report",
        )
        inventory = []
        for (source, digest, size, stamp), versions in cache.entries.items():
            for _, months, pools in versions.values():
                inventory.append(dict(source=source, sha256=digest, bytes=size, stamp=stamp,
                                      decoded_months=len(months), projections={str(k):len(v) for k,v in pools.items()}))
        immutable(folder/"cache-inventory.json", inventory)
        compare_tables(folder, spec)
        score = read(folder / "report/scorecard.json")
        golden = read(REPO / "reports" / spec["task_id"] / "scorecard.json")
        for row in score["accounts"]:
            hist = next(
                r for r in golden["accounts"] if all(r[k] == row[k] for k in ("role", "scenario", "cohort"))
            )
            for k in ("run_id", "archive"):
                assert row[k] != hist[k]
                row[k] = hist[k]
        assert golden == score
        print("2160 tables and scorecard financial fields exact", flush=True)


if __name__ == "__main__":
    main()
