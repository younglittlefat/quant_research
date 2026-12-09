from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ops.backtest_service import dynamic_stock_orders as orders
from ops.backtest_service import dynamic_stock_round as rounds
from ops.backtest_service.admit_research_orders import immutable
from ops.backtest_service.dynamic_round_delivery import register_round_reviews
from quant_research.continuity import session
from quant_research_signal_runtime import resource_governor as governor
from r99_identity_observer import World


def variant(label, step=10):
    return dict(supplement=label, candidate_ids=["r"], candidate_roles=["r"], control_roles=["p"],
                direct_controls=["p"], controls={"r":["p"]}, base_roles=["b"],
                roles={"r":dict(step=step), "p":dict(step=step), "b":dict(step=10)})


def test_p17_partitions_and_preserves_trigger(tmp_path):
    lower = variant("r-lower")
    loo = variant("s-LOO", 20)
    loo["roles"]["r"].update(override_role="p", override_day="2024-02-06", slots=5)
    changed = deepcopy(lower)
    changed["supplement"] = "different-age"
    for rule in changed["roles"].values():
        rule["listing_sessions"] = 90
    excluded = dict(lower, excluded_symbol="one", supplement="omit")
    jobs = rounds.supplement_jobs([lower, loo, changed, excluded])
    assert len(jobs) == 3
    pooled, bindings = jobs[0]
    role, peer = (bindings["s-LOO"][k] for k in ("r","p"))
    assert pooled["roles"][role] == dict(loo["roles"]["r"], override_role=peer)
    assert pooled["controls"][role] == [peer]
    assert pooled["roles"][bindings["r-lower"]["r"]]["step"] == 10
    assert rounds.run_supplements(None, tmp_path, [], None) == {}
    for bad in (dict(override_day="2024-02-07"), dict(override_role="other")):
        corrupt = deepcopy(loo)
        corrupt["roles"]["r"].update(bad)
        with pytest.raises(ValueError, match="primary trigger"):
            rounds.run_supplements(None, tmp_path, [dict(role="r", peer="p", loo_day="2024-02-06",
                variant=corrupt)], None)


@pytest.mark.parametrize("damage", ["column", "alias", "future", "factor"])
def test_p18_independent_world_rejects_corruption(damage):
    days = pd.date_range("2024-01-01", periods=3)
    names = pd.Index(["a","b"])
    values = np.arange(6.).reshape(3,2)
    oracle = SimpleNamespace(names=names, days=days, positions={str(x.date()):i for i,x in enumerate(days)},
        eligible=np.ones((3,2), bool), blocked=np.zeros((3,2), bool),
        values={"circ_mv": values, "turnover_rate": values})
    owner = SimpleNamespace(oracle=oracle, first=0, price=values, rows={"2024-01-02":{"TS99-01":{}}},
                            factor={"sha256":"a"}, spec={"roles":{}})
    world = World(owner, "u6" if damage == "alias" else "prefix")
    cols = pd.Index(["blind_1","blind_0"]) if damage == "alias" else names
    panels = {k:pd.DataFrame(values[:2], index=days[:2], columns=cols) for k in ("price","circ_mv","turnover_rate")}
    panels.update(eligible=pd.Series(True,index=cols), buy_blocked_limit_up=pd.Series(False,index=cols))
    world.observe_inputs("TS99-01", panels)
    world.seen.clear()
    if damage == "column":
        panels["circ_mv"] = panels["circ_mv"].iloc[:,::-1]
    elif damage == "alias":
        world.owners = {"blind_1":"b","blind_0":"a"}
    elif damage == "future":
        panels["price"].index = days[1:]
    with pytest.raises((ValueError, AssertionError)):
        if damage == "factor":
            world.verify_grid({}, days, {"sha256":"b"})
        else:
            world.observe_inputs("TS99-01", panels)


def test_p18_stale_proof(tmp_path):
    immutable(tmp_path/"c-identity.json", dict(protocol="old"))
    for kind in ("grid","factor"):
        immutable(tmp_path/("c-"+kind+".json"), {})
    with pytest.raises(ValueError, match="Stale"):
        orders.verify_identity_proof(tmp_path, dict(build_sha256="new"), "c", SimpleNamespace(dependencies=lambda:{}))


def test_p19_complete_inventory_and_revision(tmp_path, monkeypatch):
    ids = {f"{i}-{j}" for i in range(5) for j in range(9)}
    req = [dict(comparison_id=k,output=str(tmp_path/k)) for k in sorted(ids)]
    rows = [dict(comparison_id=k,item_id=k) for k in sorted(ids)]
    calls = []
    def reviews(ledger, reviews, expected_revision):
        assert expected_revision == 7
        calls.append(("review",len(reviews)))
        for r in reversed(reviews):
            immutable(Path(r["output"]), dict(comparison_id=r["comparison_id"], complete=True,errors=[]))
            yield session.reference(r["output"])
    def record(ledger, deliveries, expected_revision):
        assert expected_revision == 7
        assert all(Path(d["economic_review_ref"]["path"]).name == d["comparison_id"] for d in deliveries)
        calls.append(("deliver",len(deliveries)))
    monkeypatch.setattr(session, "economic_reviews", reviews)
    monkeypatch.setattr(session, "record_deliveries", record)
    for broken in (rows[:-1], [rows[0], *rows[:-1]]):
        with pytest.raises(ValueError, match="duplicate"):
            register_round_reviews(None, req, broken, expected=ids, revision=7)
    assert not calls
    register_round_reviews(None, req, rows, expected=ids, revision=7)
    register_round_reviews(None, [], [], expected=set(), revision=8)
    assert calls == [("review",45),("deliver",45)]


def test_p21_program_bit_flip_fails_required_native_reuse(tmp_path, monkeypatch):
    program = orders.program_identity()
    assert {r["sha256"] for r in program.values()} == {
        "f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba",
        "1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2"}
    source = tmp_path/"module.py"
    raw = bytearray(Path(orders.signals.__file__).read_bytes())
    raw[-1] ^= 1
    source.write_bytes(raw)
    from ops.backtest_service.dynamic_etf_round import verified_passives
    strategy = tmp_path/"strategy.json"
    grid = tmp_path/"grid.json"
    immutable(strategy, dict(program=program, roles={"b":{}}))
    immutable(grid, {"b":{}})
    inputs = SimpleNamespace(root=tmp_path, service=SimpleNamespace(resolve=lambda k:strategy if k=="def" else grid),
                             save=lambda name, value: {"sha256":"f"*64, "bytes":1})
    contract = "trend_stock_round_v1"
    terms = dict(cohort="cohort",runtime_ref={},initial_cash=100000,cost_policy=contract,
                 opening_policy=contract,definition_ref={"sha256":"def"})
    tables = [dict(name=k+".parquet",sha256="a"*64,bytes=123) for k in (
        "accounting","daily_equity","orders","positions","targets","corporate_actions","tax_ledger","corporate_action_issues")]
    rows = [dict(role="b",cohort="cohort",scenario=sc) for sc in rounds.SCENARIOS]
    accounts = [dict(row, computation_id=str(i), tables=tables) for i,row in enumerate(rows)]
    bindings = [dict(row,account_identity=dict(account_id=str(i),identity=dict(targets="grid"))) for i,row in enumerate(rows)]
    plan = dict(build_sha256="build",execution=dict(formation_contract=contract,source_execution=terms, accounts=bindings))
    origin = dict(run_id="origin",trial_id="trial",definition_sha256="definition",artifact={})
    client = SimpleNamespace(settings=dict(build_sha256="build",passive_reference_builds=[]),
        verify=lambda *a,**kw: dict(verified_plan=plan, build_sha256="build", artifact={}, formation_authenticated=True,
                                    accounts=accounts))
    assert verified_passives(client,inputs,origin,"cohort",{},{"b":{}},["b"],stock_roles={"b":{}})
    monkeypatch.setattr(orders.signals, "__file__", str(source))
    assert orders.program_identity() != program
    with pytest.raises(ValueError,match="failed admission"):
        orders.freeze_study(inputs,client,dict(candidate_roles=["c"],base_roles=["b"], control_roles=["p"],
            roles={"b":{}}, require_passive_reuse=True, passive_references={"cohort":origin}), "cohort", {}, {}, {})


def test_ram_floor_exact_bytes(tmp_path, monkeypatch):
    host = governor.HostResources(32*governor.GIB, 7*governor.GIB, 28, 50, 5)
    for avail, expected in [(7*governor.GIB-1,0),(7*governor.GIB,1),(32*governor.GIB,4)]:
        monkeypatch.setattr(governor,"sample_host",lambda: replace(host,avail_ram_bytes=avail))
        assert orders.dispatch_capacity(tmp_path, "test", 8, governor.GIB, 8) == expected

def test_p19_candidate_at_a_time_accumulates_one_atomic_batch(tmp_path, monkeypatch):
    from ops.backtest_service import dynamic_round_delivery as delivery
    from ops.backtest_service.dynamic_etf_round import deliver_review_batch
    ledger = object()
    ids = [f"{cohort}-{candidate}" for cohort in range(9) for candidate in range(5)]
    comparisons = [dict(comparison_id=k) for k in ids]
    task = dict(comparisons=comparisons,deliveries=[])
    monkeypatch.setattr(delivery,"load_session",lambda *a,**kw:(task,None,"revision"))
    calls = []
    monkeypatch.setattr(delivery,"register_round_reviews",lambda ledger,req,rows,**kw:
                        calls.append(([r["comparison_id"] for r in req], rows, kw)))
    with delivery.round_review_batch(ledger):
        for candidate in range(5):
            if candidate < 4:
                assert calls == []
            group = comparisons[candidate::5]
            deliver_review_batch(ledger, group, group)
    assert calls == [(ids, comparisons, dict(expected=set(ids),revision="revision"))]


def test_p19_same_size_changed_bytes_reject_cached_plan(tmp_path):
    import os
    from quant_research.continuity.formed_service_delivery import account_document, formed_account_reads
    from quant_research.core.experiment import EvidenceError
    path = tmp_path / "plan.json"
    path.write_bytes(b'{"row":1}')
    st = path.stat()
    ref = dict(path=str(path), sha256=orders.execution.file_reference(path)["sha256"])
    with formed_account_reads():
        assert account_document(ref, tmp_path) == {"row":1}
        path.write_bytes(b'{"row":2}')
        os.utime(path,ns=(st.st_atime_ns,st.st_mtime_ns))
        with pytest.raises(EvidenceError):
            account_document(ref, tmp_path)

def test_p19_bad_final_review_keeps_original_paths_unpublished(tmp_path, monkeypatch):
    requests = [dict(comparison_id=str(i), output=str(tmp_path / f"{i}.json")) for i in range(45)]
    deliveries = [dict(comparison_id=str(i), item_id=f"item-{i}") for i in range(45)]
    def generate(ledger, reviews, expected_revision):
        for i, row in enumerate(reviews):
            path = Path(row["output"])
            immutable(path, dict(comparison_id=row["comparison_id"], complete=i != 44, errors=[]))
            yield session.reference(path)
    monkeypatch.setattr(session, "economic_reviews", generate)
    monkeypatch.setattr(session, "record_deliveries", lambda *a, **kw: pytest.fail("Partial publication"))
    with pytest.raises(ValueError, match="Invalid economic review"):
        register_round_reviews(None, requests, deliveries, expected={r["comparison_id"] for r in requests}, revision=7)
    assert list(tmp_path.iterdir()) == []

@pytest.mark.parametrize("corrupt", [{"override_day":"2024-01-03"}, {"override_role":"low-control"}])
def test_p17_admission_reconciles_consumed_loo_role_to_primary_manifest(corrupt):
    low = variant("low")
    loo = variant("LOO")
    loo["roles"]["r"].update(override_day="2024-01-02",override_role="p")
    pooled, bindings = rounds.supplement_jobs([low, loo])[0]
    manifest = dict(jobs=[dict(protocol=pooled, bindings=bindings)],
        requests=[dict(role="r",peer="p",variant=low),dict(role="r",peer="p",variant=loo,loo_day="2024-01-02")])
    orders.verify_supplement_bindings(pooled, manifest)
    pooled["roles"][bindings["LOO"]["r"]].update(corrupt)
    with pytest.raises(ValueError, match="override_differs"):
        orders.verify_supplement_bindings(pooled, manifest)
