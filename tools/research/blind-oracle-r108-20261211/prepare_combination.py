"""Reproduce R108-C's pre-return freeze and V1 close targets from R107 CAS inputs."""
import argparse
from datetime import datetime, timezone
from itertools import combinations
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.readback import FrozenReadback
from quant_research_blind_oracle.adapters.aer_etf import AERETF, market_gated_grid
from quant_research_blind_oracle.adapters.market import WINDOWS
from quant_research_blind_oracle.adapters.trend_etf import ETF, OPENING
from quant_research_blind_oracle.anonymizer import real_scores
from quant_research_blind_oracle.ledger import identity
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import VaultSpec
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signals.aer_deployed_components import UNIVERSE_CODES


ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / "reports/blind-oracle-r107-20261211"
REPORT = ROOT / "reports/blind-oracle-r108-20261211/combination"
WORK = Path("D:/quant-engineering/blind-oracle-r108-20261211/combination")
A = dict(P00="b4220241027f4db48c5c4dfb32f05788", N15="bcba1b176e164684980551c3244393ba",
         N16="5d77fb6aaf1845fd882c8fbb0c498f6e", N08="705d1293f1b74c509011942af5df2493")
GATES = {
    "D_down": ("8f54674c7ac140c1a5f5e0584a3894cb", "dispersion_percentile", "falling"),
    "D_low": ("d9b3d57aa4914e23bc4ee73a9e41a6b3", "dispersion_percentile", "below_upper_quartile"),
    "V_low": ("90a47ec7ea674c189a373fe7ce43b8fd", "volatility_percentile", "below_upper_quartile"),
}
PAIRS = [("N15", "D_down"), ("N15", "D_low"), ("N16", "D_low"), ("N16", "V_low"), ("N08", "V_low")]
SOURCE = [
    "src/quant_research_blind_oracle/adapters/aer_etf.py",
    "src/quant_research_blind_oracle/adapters/market.py",
    "src/quant_research_blind_oracle/adapters/trend_etf.py",
    "src/quant_research_blind_oracle/anonymizer.py",
    "src/quant_research_blind_oracle/sandbox.py",
    "src/quant_research_blind_oracle/schema.py",
    "src/quant_research_blind_oracle/ledger.py",
    "src/quant_research_signals/aer_deployed_components.py",
    "src/quant_research/adapters/etf_source_capture.py",
    "src/quant_research/adapters/readback.py",
    "ops/blind_oracle/aer_orders.py",
    "rust/backtest-service/src/etf_account.rs",
]


def load(path):
    return json.loads(path.read_bytes())


def save(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Frozen file differs: {path}")
    else:
        path.write_bytes(raw)
    return file_reference(path)


def now():
    return datetime.now(timezone.utc).isoformat()


def originals(store):
    locations = load(OLD / "r107a-aer17-selection/root-acceptance-refs.json")
    b = load(OLD / "r107b-aer17-entry-exit/acceptance-refs.json")
    refs = dict(a_audit=locations["audit-export.json"], b_audit=b["audit-before-acceptance.json"],
                b_seal=b["root-seal.json"], b_correction=b["root-contract-check.json"],
                a_review=load(OLD / "validation/archive-refs.json")["refs"]["raw_account_review"],
                a_target_distinctness=locations["target-distinctness.json"],
                history=load(REPORT.parent / "freeze/manifest.json")["history_ref"])
    def resolve(ref):
        path = store.resolve(ref["sha256"])
        if path.stat().st_size != ref["bytes"]:
            raise ValueError("Unexpected original size")
        return path
    reader = FrozenReadback(resolve)
    return refs, reader


def freeze(store):
    if (REPORT / "freeze.json").exists():
        raise ValueError("Design already frozen")
    refs, reader = originals(store)
    a = reader.json(refs["a_audit"])
    b = reader.json(refs["b_audit"])
    seal = reader.json(refs["b_seal"])
    correction = reader.json(refs["b_correction"])
    assert a["campaign"]["finalists"] == list(A.values())[1:]
    assert seal["finalists"] == [x[0] for x in GATES.values()]
    assert {x["definition"] for x in correction["invalid_definitions_pending_central_exclusion"]} == set(seal["qualification_exclusions"])
    prior = reader.json(refs["a_review"])["results"]
    history = reader.json(refs["history"])
    assert history["c5_lower_bound"] == 655
    def trial(campaign, tid):
        t, = [t for t in campaign["trials"] if t["id"] == tid and t["vault"] == "V1" and t["status"] == "done"]
        assert t["definition"] == identity(t["spec"])
        return {k: t[k] for k in ("id", "definition", "spec", "receipt")}
    selections = {}
    for label, tid in A.items():
        t = trial(a, tid)
        original, = [item for item in prior if item["trial_id"] == tid and item["vault"] == "V1"]
        assert t["receipt"] == original["run_id"] + "/" + original["artifact_sha256"]
        assert original["scope"] == "engineering" and original["formation_authenticated"]
        selections[label] = dict(t, original={k: original[k] for k in (
            "run_id", "artifact_sha256", "artifact_bytes", "strategy_ref", "formation_ref",
            "market_ref", "order_formation_build_sha256", "target_checks")})
    gates = {}
    for label, (tid, channel, rule) in GATES.items():
        t = trial(b, tid)
        assert t["definition"] not in seal["qualification_exclusions"]
        gates[label] = dict(t, channel=channel, rule=rule)
    candidates = {}
    for n, (selection, gate) in enumerate(PAIRS, 1):
        d = dict(selection=selections[selection]["definition"], market_condition_of=gates[gate]["definition"],
                 channel=gates[gate]["channel"], rule=gates[gate]["rule"],
                 construction=selections[selection]["spec"]["construction"], gate_layer="formed_weights_to_cash")
        candidates[f"C{n:02d}"] = dict(A=selection, B=gate, definition_sha256=identity(d), definition=d,
                                        controls=["P00", selection, "P00+" + gate, "broad_liquid_20"])
    market_ref = selections["P00"]["original"]["market_ref"]
    assert all(t["original"]["market_ref"] == market_ref for t in selections.values())
    market = reader.json(market_ref)
    assert (market["packet"]["sha256"], market["opening"]["sha256"]) == (ETF, OPENING)
    result = dict(schema="r108-c-pre-target-freeze-v1", stage_start="2026-12-11T19:06:30.034705+08:00",
                  frozen_at=now(), git_base="8e42b3b0c1c6b8a092040717f408a641880eafe4",
                  design=file_reference(REPORT / "design.md"), sources={p: file_reference(ROOT/p) for p in SOURCE},
                  historical_refs=refs, excluded_definitions=seal["qualification_exclusions"],
                  selection=selections, gates=gates, candidates=candidates, universe=sorted(UNIVERSE_CODES),
                  study_base="broad_liquid_20", source_market_ref=market_ref, inputs=market | {"sessions": dict(
                      first=market["sessions"][0], last=market["sessions"][-1], count=len(market["sessions"]),
                      sha256=identity(market["sessions"]))},
                  accounts=dict(capital_cny=50000, independent_cash_start=True, lot=100, clock="pre_open_v2",
                                normal=dict(cost_bps=5, min_fee_cny=5, commission_rate=.0003, lag=1),
                                cost=dict(cost_bps=10, min_fee_cny=5, commission_rate=.0006, lag=1),
                                delay=dict(cost_bps=5, min_fee_cny=5, commission_rate=.0003, lag=2)),
                  windows={v: WINDOWS[v] for v in ("V1","V3-Early","V3-Recent")} | {"continuous":["2020-01-02","2026-12-07"]},
                  scenarios=dict(V1=["normal","cost","delay"], Early=["normal"], Recent=["normal"],
                                 continuous=["normal","cost","delay"]),
                  exposure="contaminated_retest", rank=["V1_normal_net_CAGR_desc","definition_sha256_asc","id_asc"],
                  goal="V1 normal net CAGR > 0.25", new_drawdown_ceiling=None,
                  lock="exactly three after verified V1, before any Early/Recent/continuous outcome",
                  c5=dict(baseline_lower_bound=655, whitebox_definitions=5, actual_whitebox_outcome_queries=0,
                          blind_queries="Root to sum actual A/B/D attempts", controls_count_as_candidates=False),
                  blockers=["archive mismatch","A or Base parity mismatch","incorrect masking or cadence",
                            "duplicate AB target or missing factor intervention","incomplete account evidence"],
                  registered_plans=0, submitted_jobs=0, portfolio_return_calculations=0)
    save(REPORT / "freeze.json", result)
    pre_target = WORK/"prior-design"
    pre_target.mkdir(parents=True, exist_ok=True)
    for name in ("design.md","freeze.json"):
        shutil.copyfile(REPORT/name, pre_target/name)
    bundle = store.freeze_tree(pre_target)
    restored = WORK/"prior-design-readback"
    store.restore_tree(bundle["sha256"], restored)
    for name in ("design.md","freeze.json"):
        assert file_reference(restored/name) == file_reference(REPORT/name)


def dense(grid, dates, codes):
    held = {}
    rows = []
    for day in dates:
        held = grid.get(day, held)
        rows.append([held.get(symbol, 0.) for symbol in codes])
    return np.asarray(rows)


def targets(store, work=WORK):
    frozen = load(REPORT / "freeze.json")
    assert file_reference(REPORT/"design.md") == frozen["design"]
    assert all(file_reference(ROOT/p) == ref for p, ref in frozen["sources"].items())
    started = now()
    refs, reader = originals(store)
    rows = {x["trial_id"]: x for x in reader.json(refs["a_target_distinctness"])["rows"]}
    codes = tuple(frozen["universe"])
    vault = VaultSpec("V1","contaminated_retest")
    campaign = "r108-c-close-only"
    seed = b"r108-c-close-only-replay"
    adapter = AERETF()
    assert tuple(adapter.universe(campaign, vault)) == codes
    features = adapter.features(campaign, vault, codes, seed)
    dates = adapter._session.last[0].index
    assert list(dates) == reader.json(frozen["source_market_ref"])["sessions"]
    tensor, order = adapter.blind_panel(features, codes, seed)
    regime = {}
    for name in ("dispersion_percentile","volatility_percentile"):
        arr = features[name]
        np.testing.assert_array_equal(arr, np.broadcast_to(arr[:, :1], arr.shape))
        regime[name] = pd.Series(arr[:,0], index=dates)
    grids, parity, certificates = {}, {}, {}
    for label, t in frozen["selection"].items():
        ref = t["original"]
        strategy = reader.json(ref["strategy_ref"])
        formation = reader.json(ref["formation_ref"])
        spec = t["spec"]
        scores = real_scores(run_signal(spec["signal_code"], tensor, 108), order)
        replay = adapter.target_weights(campaign, vault, codes, scores, spec["construction"], base_policy="broad_liquid_20")
        assert strategy["construction"] == spec["construction"] and spec["construction"].get("cash_gate","off") == "off"
        for role, calculated in [("candidate",replay.grid),("base",replay.base)]:
            original = strategy["grids"][role]
            assert calculated == original
            record = formation["roles"][role]
            target_ref = record["frozen_targets"]["ref"]
            df = reader.table(target_ref).to_pandas().set_index("formation_date")
            ready = reader.table(record["formation_receipt"]["ref"]).to_pandas().set_index("formation_date").risk_ready
            assert list(df.index.strftime("%Y-%m-%d")) == list(dates) and list(df.columns) == list(codes)
            assert ready.index.equals(df.index) and set(original) == set(ready[ready].index.strftime("%Y-%m-%d"))
            np.testing.assert_array_equal(dense(calculated, dates, codes), df.to_numpy())
            if role == "candidate":
                assert target_ref["sha256"] == rows[t["id"]]["target_sha256"]
                grids[label] = original
            else:
                assert grids.setdefault("broad_liquid_20", original) == original
            certificates[f"{label}/{role}"] = dict(frozen_targets=target_ref, formation=record["formation_receipt"]["ref"],
                                                   exact_cells=df.size, formations=len(original), grid_sha256=identity(original))
        positives = adapter.target_weights(campaign, vault, codes, scores, dict(spec["construction"], cash_gate="positive_score"),
                                           base_policy="broad_liquid_20").grid
        changed = [day for day in replay.grid if replay.grid[day] != positives[day]]
        parity[label] = dict(positive_filter_changes=len(changed), example=None)
        if changed:
            day = changed[0]
            parity[label]["example"] = dict(day=day, original=replay.grid[day], wrong_positive_filter=positives[day],
                                            held_scores={s: replay.scores.loc[day,s] for s in replay.grid[day]})
    evidence = {}
    masks = {}
    for label, t in frozen["gates"].items():
        series = regime[t["channel"]]
        # Independent oracle: retain the exact final predicate of the sealed B code.
        # Only q and the closed sentinel are replaced by 1/0 to expose the market state.
        code = t["spec"]["signal_code"]
        assert code.count(", q, -999.0)") == 1
        flags = real_scores(run_signal(code.replace(", q, -999.0)", ", 1.0, 0.0)"), tensor, 107), order)
        np.testing.assert_array_equal(flags, np.broadcast_to(flags[:,:1],flags.shape))
        masks[label] = pd.Series(flags[:,0] == 1, index=dates)
        for selection in ["P00"] + sorted({c["A"] for c in frozen["candidates"].values() if c["B"] == label}):
            name = "P00+" + label if selection == "P00" else next(
                k for k,c in frozen["candidates"].items() if (c["A"],c["B"]) == (selection,label))
            original = grids[selection]
            candidate = market_gated_grid(original, series, t["rule"])
            assert candidate == {d: w if masks[label].at[d] else {} for d,w in original.items()}
            grids[name] = candidate
            opened = int(masks[label].loc[list(original)].sum())
            evidence[name] = dict(sha256=identity(candidate), open=opened, closed=len(original)-opened,
                                  changed_vs_ungated=sum(w != original[d] for d,w in candidate.items()))
    differences = {a+" / "+b:sum(grids[a][d] != grids[b][d] for d in grids[a])
                   for a,b in combinations(frozen["candidates"],2)}
    assert min(differences.values()) > 0
    for name,c in frozen["candidates"].items():
        e = evidence[name]
        e["changed_vs_parent"] = sum(w != grids["P00"][d] for d,w in grids[name].items())
        e["changed_vs_B_only"] = sum(w != grids["P00+"+c["B"]][d] for d,w in grids[name].items())
        assert min(e["changed_vs_ungated"], e["changed_vs_B_only"], e["changed_vs_parent"]) > 0
    payload = work/"payload"
    probes = behavior_probes(frozen, adapter, dates, codes, features, grids)
    masks_ref = save(payload/"regimes.json", dict(dates=list(dates), percentiles={k:v.tolist() for k,v in regime.items()},
                                                  market_open={k:v.tolist() for k,v in masks.items()}))
    grid_ref = save(payload/"targets.json", grids)
    result = dict(targets=grid_ref, regimes=masks_ref, source_freeze=file_reference(REPORT/"freeze.json"),
                  original_target_certificates=certificates, positive_score_counterexamples=parity,
                  pairs=differences, effects=evidence, probes=probes, universe_coverage="universe_coverage_unknown",
                  workload=dict(sessions=len(dates), assets=len(codes), original_selection_replays=len(A),
                                market_predicates=len(masks), unique_streams=len(grids), candidate_count=5),
                  import_files={m.__name__:str(Path(__import__(m.__module__, fromlist=[""]).__file__).resolve())
                                for m in (AERETF,FrozenReadback,market_gated_grid)},
                  target_stage_started=started, target_stage_ended=now(), registered_plans=0,
                  submitted_jobs=0, portfolio_return_calculations=0)
    save(payload/"close-only.json", result)


def behavior_probes(frozen, original, dates, codes, features, grids):
    # Permute all columns and their data together and bind them to new pseudo-identifiers.
    # Move every session by the same interval as a separate experiment.
    findings = {}
    for kind in ("U6", "U7"):
        idx = np.random.default_rng(108).permutation(len(codes)) if kind == "U6" else np.arange(len(codes))
        labels = tuple(f"blind-{j:02d}" for j in range(len(codes))) if kind == "U6" else codes
        sessions = (pd.to_datetime(dates) + pd.Timedelta(days=727)).strftime("%Y-%m-%d") if kind == "U7" else dates
        names = dict(zip((codes[j] for j in idx),labels))
        shift = dict(zip(dates,sessions))
        raw = {k:v[:,idx] for k,v in features.items()}
        frames = [pd.DataFrame(frame.to_numpy()[:,idx],index=sessions,columns=labels) for frame in original._session.last[:2]]
        ad = AERETF()
        campaign, vault, seed = "behavior-"+kind, VaultSpec("V1","contaminated_retest"), b"r108-c-probe"
        ad._session.last = (*frames,None)
        ad._session.key, ad._session.raw, ad._session.cache = (campaign,vault,labels,seed),raw,{}
        tensor, order = ad.blind_panel(raw,labels,seed)
        def check(name, grid):
            assert grid == {shift[d]:{names[s]:v for s,v in w.items()} for d,w in grids[name].items()}
        for label,t in frozen["selection"].items():
            spec = t["spec"]
            scores = real_scores(run_signal(spec["signal_code"],tensor,108),order)
            result = ad.target_weights(campaign,vault,labels,scores,spec["construction"],base_policy="broad_liquid_20")
            check(label,result.grid)
            check("broad_liquid_20",result.base)
            for name,c in frozen["candidates"].items():
                if label not in ("P00",c["A"]):
                    continue
                gate = frozen["gates"][c["B"]]
                pct = pd.Series(raw[gate["channel"]][:,0],index=sessions)
                grid = market_gated_grid(result.grid,pct,gate["rule"])
                check("P00+"+c["B"] if label=="P00" else name,grid)
        findings[kind] = dict(scope="frozen close inputs through score/rank/target; source membership unchanged",
                              streams=len(grids), sessions=len(sessions), exact=True)
    return findings


def archive(store):
    payload = WORK/"payload"
    freeze_doc = load(REPORT/"freeze.json")
    summary = load(payload/"close-only.json")
    assert summary["source_freeze"] == file_reference(REPORT/"freeze.json")
    for filename in ("targets","regimes"):
        assert file_reference(payload/(filename+".json")) == summary[filename]
    assert freeze_doc["design"] == file_reference(REPORT/"design.md")
    assert all(file_reference(ROOT/p) == ref for p,ref in freeze_doc["sources"].items())
    for path in [REPORT/"freeze.json", REPORT/"design.md", Path(__file__).resolve(), ROOT/"tests/engineering/blind_oracle/test_market_gated_grid.py",
                 *(ROOT/p for p in SOURCE)]:
        dest = payload/path.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,dest)
    bundled = store.freeze_tree(payload)
    restored = WORK/"readback"/bundled["sha256"]
    store.restore_tree(bundled["sha256"], restored)
    manifest = load(payload/"artifact_bundle.json")["files"]
    for p,item in manifest.items():
        assert file_reference(restored/p) == dict(sha256=item["sha256"],bytes=item["byte_size"])
    prior_manifest = file_reference(WORK/"prior-design/artifact_bundle.json")
    assert file_reference(store.resolve(prior_manifest["sha256"])) == prior_manifest
    ref = dict(bundle=file_reference(store.resolve(bundled["sha256"])), uri=bundled["uri"],
               pre_target_design_bundle=prior_manifest,
               archive_root=str(store.archive_root), store_prefix=store.prefix, verified_members=len(manifest),
               verified_payload_bytes=sum(x["byte_size"] for x in manifest.values()),
               members={p:file_reference(restored/p) for p in ("close-only.json","regimes.json","targets.json")},
               readback_completed=now())
    save(REPORT/"evidence-ref.json",ref)
    return ref


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("freeze","targets","archive"))
    parser.add_argument("--recheck",type=Path,help="fresh target-only output directory under the C work directory")
    args = parser.parse_args()
    origin = load(OLD/"validation/delivery-ref.json")["archive"]
    store = CentralStore(prefix=origin["store_prefix"],archive_root=origin["nas_root"])
    if args.recheck is not None:
        dest = args.recheck.resolve()
        if args.phase != "targets" or WORK.resolve() not in dest.parents or dest.exists():
            parser.error("--recheck requires a new directory below the C work directory and phase targets")
        targets(store, dest)
    else:
        {"freeze":freeze, "targets":targets, "archive":archive}[args.phase](store)
