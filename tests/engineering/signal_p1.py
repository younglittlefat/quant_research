"""P1 real AER differential checks. Golden files are read-only original accounts."""
import json
from pathlib import Path
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.execution import provider_dependencies
from quant_research.continuity.contracts import environment_identity
from quant_research_signal_runtime import adapter
from quant_research_signals import aer
from quant_research_signals.model import AdmittedInput, SignalSpec

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")
CLOCKS = {
    "A208-01": "Own retained weekly report under next-day Eastern midnight conditional bound by23:59China;21day maximum age;T+1first print. Original first vintage and delivery unproven.",
    "A211-01": "Own retained announcement and qualified share basis by23:59Shanghai; next known trading session no later than record and strictly beforeex. T+1firstprint; actual credit and immutable vintage unproven.",
}


def get_inputs(store, sample):
    refs = {}
    def path(name, reference):
        p = store.resolve(reference["sha256"])
        refs[name] = {"path": str(p), "sha256": reference["sha256"], "bytes": p.stat().st_size}
        return p
    config = sample["definition"]["definition"]["candidate"]["config"]
    window = sample["accounts"]["candidate"]["identity"]["account_window"]
    base = pd.read_parquet(path("base", sample["base_targets_ref"]))
    base.formation_date = pd.to_datetime(base.formation_date)
    base = base.set_index("formation_date").reindex(columns=config["execution_codes"], fill_value=0.)
    base = base.loc[window["start"]:window["end"]]
    # Original provider's pd.DatetimeIndex(dates) has no name.
    base.index.name = None
    values = {"base": base}
    material = json.loads(path("material", sample["material_ref"]).read_bytes())
    catalog = json.loads(path("catalog", material["catalog_ref"]).read_bytes())
    values["output_columns"] = catalog["codes"]
    # The cohort used admitted extended returns. Original definition refs are
    # retained for lineage, but are NOT the actual cohort's calculation inputs.
    protocol_ref = {"sha256": "fe0c5e298dc4c9be111bdd4978a3d4e4dfdbe2e932e2c6cacf7810a2bbb3b061"}
    protocol = json.loads(path("extension_protocol", protocol_ref).read_bytes())
    provider_id = catalog['items'][sample['item_id']]['providers']['candidate']
    saved_provider = catalog['cohorts'][sample['cohort']]['providers'][provider_id]
    final_prefix = 'aer-period-targets-v10' in saved_provider['target_ref']['path']
    overrides = {}
    for ref in protocol['extensions']:
        name = Path(ref['path']).parent.name
        applicable = name in ('aer-return-extensions', 'aer-supplementary-inputs', 'aer-period-raw-inputs', 'aer-boundary-period-inputs')
        applicable |= 'prefix-inputs' in name and (name not in ('aer-cash-prefix-inputs', 'aer-gold-prefix-inputs-v3') or final_prefix)
        if not applicable:
            continue
        extension = json.loads(path('extension:'+name, ref).read_bytes())
        for group in ('input_extensions', 'overrides', 'early_2021_overrides'):
            overrides.update({old: row['extended_ref'] for old, row in extension.get(group, {}).items()})
    def effective(key):
        return overrides.get(config[key]['sha256'], config[key])
    for name, key in [("returns", "risk_returns_ref"), ("observed", "observed_ref")]:
        f = pd.read_parquet(path(name, effective(key)))
        f.trade_date = pd.to_datetime(f.trade_date)
        values[name] = f.set_index("trade_date").reindex(columns=base.columns)
    if sample["item_id"] == "A208-01":
        f = pd.read_parquet(path("releases", effective("claims_release_ref")))
        f.available_at = pd.to_datetime(f.available_at)
        values["releases"] = f
    else:
        f = pd.read_parquet(path("active", effective("cash_input_ref")))
        f.formation_date = pd.to_datetime(f.formation_date)
        values["active"] = f
        raw = json.loads(path("schedules", effective("schedules_ref")).read_bytes())["schedules"]
        schedules = {x["schedule_id"]: x for x in raw}
        assert len(schedules) == len(raw)
        values["schedules"] = schedules
        rows = json.loads(path("calendar", config["calendar_ref"]).read_bytes())["rows"]
        values["calendar"] = pd.DatetimeIndex(sorted({pd.Timestamp(r["cal_date"]) for r in rows if r["is_open"]}))
    values["implementation"] = sample["accounts"]["candidate"]["identity"]["implementation_check"]["declaration"]
    return values, refs


def frozen_module(store, sample):
    provider = sample["definition"]["definition"]["candidate"]
    p = store.resolve(provider["entrypoint"]["sha256"])
    # Existing frozen source loader; original entrypoint imports the live IO
    # module, but generate is pure and never calls prepare or any account.
    name = "_signal_original_"+sample["item_id"].replace("-", "_")
    reference = {"path": str(p), "sha256": file_hash(p)}
    return name, {"entrypoint": reference, "dependencies": [reference],
                  "dependency_modules": {name: reference}, "dependency_mode": "frozen"}


def exact_saved(actual, expected):
    # Parquet storage canonicalises missing object scalars; compare the exact
    # persisted representation, without converting floats or dropping columns.
    import pyarrow as pa
    import pyarrow.parquet as pq
    buffer = pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pandas(actual, preserve_index=False), buffer)
    restored = pq.read_table(pa.BufferReader(buffer.getvalue())).to_pandas()
    pd.testing.assert_frame_equal(restored, expected, check_exact=True, check_dtype=True)


def main():
    store = CentralStore()
    manifest = json.loads((OUT/"inventory.json").read_bytes())
    report = []
    for item, mechanism in [("A208-01", aer.claims), ("A211-01", aer.announced_cash)]:
        sample = next(s for s in manifest["samples"] if s["item_id"] == item)
        values, refs = get_inputs(store, sample)
        name, provider = frozen_module(store, sample)
        with provider_dependencies(provider, Path.cwd(), strict=True):
            original = sys.modules[name]
            args = [values[k] for k in (["base", "returns", "observed", "releases"] if item == "A208-01" else
                                       ["base", "returns", "observed", "active", "schedules", "calendar"])]
            started = time.perf_counter()
            old_targets, old_receipt = original.generate(*args)
            old_seconds = time.perf_counter()-started
        values["receipt_columns"] = {r: {"role": r, "information_clock": CLOCKS[item], "source_qualified": 1} for r in old_targets}
        limits = ("Retained current-vintage evidence; immutable first-release/delivery unproven.",)
        view = AdmittedInput(values, refs, limits)
        spec = SignalSpec(sample["definition"], mechanism, {},
                          {**{k: v["sha256"] for k, v in refs.items()}, "prepared_values": adapter.fingerprint(values)},
                          adapter.source_identity(), {"timezone": "Asia/Shanghai", "information_cutoff": "23:59", "execution": "T+1firstprint"},
                          tuple(old_targets), limits, environment=environment_identity())
        started = time.perf_counter()
        result = adapter.build_signal(spec, view)
        new_seconds = time.perf_counter()-started
        for role in old_targets:
            expected_target = old_targets[role].reindex(columns=values["output_columns"], fill_value=0.).rename_axis("formation_date")
            pd.testing.assert_frame_equal(expected_target, result.targets[role], check_exact=True)
            expected_receipt = old_receipt.copy()
            for k, v in values["receipt_columns"][role].items():
                expected_receipt[k] = v
            pd.testing.assert_frame_equal(expected_receipt, result.receipts[role], check_exact=True)
            account_role = "candidate" if role == "information" else "control"
            account = sample["accounts"][account_role]
            saved = pd.read_parquet(store.resolve(account["tables"]["frozen_targets"]["sha256"]))
            target = result.targets[role].rename_axis("formation_date").reset_index()
            exact_saved(target, saved)
            saved = pd.read_parquet(store.resolve(account["tables"]["formation_receipt"]["sha256"]))
            exact_saved(result.receipts[role], saved)
            pd.testing.assert_index_equal(result.decisions, pd.DatetimeIndex(account["identity"]["decision_dates"]), exact=True)
        row = {"item_id": item, "signal_exact": True, "roles": list(old_targets), "rows": len(values["base"]),
               "old_signal_seconds": old_seconds, "new_public_boundary_seconds": new_seconds,
               "inputs": refs, "code_files": spec.code_files,
               "account_policy": "saved accounts and complete stored audits reused; no replay"}
        report.append(row)
        (OUT/"p1-aer.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(item, "exact", "A", old_seconds, "B", new_seconds, flush=True)


if __name__ == "__main__":
    main()
