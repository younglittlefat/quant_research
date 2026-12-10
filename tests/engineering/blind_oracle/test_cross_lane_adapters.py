from hashlib import sha256
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from ops.blind_oracle.cli import make_oracle
from quant_research_blind_oracle import Ledger, Registry, OracleError
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.adapters.market import FIELDS, WINDOWS
from quant_research_blind_oracle.adapters.trend_etf import TrendETF
from quant_research_blind_oracle.adapters.trend_mainboard import SUPPLEMENT, TrendMainboard
from quant_research_blind_oracle.anonymizer import asset_halves, blind, keyed, real_scores
from quant_research_blind_oracle.evaluator import RustEvaluator, observations
from quant_research_blind_oracle.feedback import LEAK, feedback, rank_ic
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import FORBIDDEN, FUNDAMENTALS, VaultSpec

CONSTRUCTION = dict(top_k=5, volatility_target=.15, rebalance_step=5, weight_cap=.2, mode="long_only")
CODE = "def f(X):\n return fillna(X['return_rank'], 0)"


def formed(adapter, cid, vault, entities, key):
    seed = keyed(key, "campaign", cid)
    tensor, order = blind(adapter.features(cid, vault, entities, seed), entities, seed)
    scores = real_scores(run_signal(CODE,tensor,42), order)
    return adapter.target_weights(cid,vault,entities,scores,CONSTRUCTION)


@pytest.mark.skipif(not os.getenv("BT_ARCHIVE_ROOT"), reason="live NAS archive not configured")
def test_real_mainboard_seed_ledgers():
    from ops.blind_oracle.stock_orders import prepare_stock
    from quant_research_signal_runtime.dynamic_stock_round import packet_cache
    class Slice(TrendMainboard):
        def window(self, vault):
            super().window(vault)
            return "2025-01-02", "2025-04-30"
    lane = Slice()
    vault = VaultSpec("V3-Recent","contaminated_retest")
    entities = tuple(sorted(("000001.SZ","000002.SZ","000333.SZ","000651.SZ","000858.SZ","600000.SH",
                             "600028.SH","600036.SH","600519.SH","601318.SH","601398.SH","601988.SH")))
    universe = lane.universe("smoke",vault)
    assert len(universe)==3407 and all(not s.startswith(("688","689","300","301")) for s in universe)
    assert set(entities) <= set(universe)
    fingerprints, grids, runs = [], [], []
    with packet_cache():
        for key in (b"a"*32,b"b"*32):
            cid = "smoke-"+key[:1].decode()
            target = formed(lane,cid,vault,entities,key)
            grids.append(json.dumps(target.grid, sort_keys=True).encode())
            receipt = RustEvaluator(prepare_stock).run(cid,target)
            runs.append(receipt["run_id"])
            assert receipt["verified_accounts"] == 9 and receipt["formation_authenticated"] is True
            data = observations(receipt,target)
            assert np.ptp(data["net"]) > 0 and np.sum(data["turnover"]) > 0
            diagnostics = rank_ic(target.scores.to_numpy(),data["asset_returns"],entities)
            assert "size_rank" in feedback(data|diagnostics,"dispersion:high>low",3).public()["metrics"]
            hashes = {}
            for row in receipt["accounts"]:
                for t in row["tables"]:
                    raw = Path(t["path"]).read_bytes()
                    assert (sha256(raw).hexdigest(),len(raw)) == (t["sha256"],t["bytes"])
                    hashes[row["role"],row["scenario"],t["name"]] = t["sha256"]
            fingerprints.append(hashes)
            print("verified",receipt["run_id"],receipt["artifact"],len(hashes),sha256(grids[-1]).hexdigest())
    assert len(set(runs)) == 2 and grids[0] == grids[1] and fingerprints[0] == fingerprints[1]

@pytest.mark.skipif(not os.getenv("BT_ARCHIVE_ROOT"), reason="live NAS archive not configured")
@pytest.mark.parametrize("start,end", [("2011-01-04", "2011-06-30"), ("2013-06-03", "2013-07-25"), ("2013-12-20", "2014-01-15")])
def test_real_early_stock_adjudications(start, end):
    from io import BytesIO
    class Slice(TrendMainboard):
        def window(self, vault):
            return start, end

    lane = Slice(SUPPLEMENT)
    vault = VaultSpec("V1", "contaminated_retest")
    early = start.startswith("2011")
    conv = start == "2013-06-03"
    names = ("000001.SZ", "600102.SH", "600455.SH") if early else (
            ("000001.SZ", "000738.SZ", "000010.SZ") if conv else ("000001.SZ", "000751.SZ", "600074.SH"))
    target = formed(lane, "m0c-"+start, vault, names, b"e"*32)
    dates = target.returns.index.tolist()
    assert (dates[0], dates[-1]) == (start, end)
    # Carry the suspended or corporate-action name in the execution union.
    weights = {start: {names[0]: .2, names[1]: .2}}
    if early:
        weights["2011-05-13"] = {names[2]: .2}
        i = dates.index("2011-05-16")
        assert target.features["halted"][i, 2] and not target.features["can_buy"][i, 2]
    elif conv:
        weights["2013-07-19"] = {names[2]: .2}
    else:
        weights["2014-01-08"] = {names[2]: .2}
    target.grid = target.base = target.neighbor = weights
    receipt = RustEvaluator().run("m0c-"+start, target, vault="V1")
    assert receipt["verified_accounts"] == 9 and receipt["formation_authenticated"]
    def book(account, name):
        table, = [t for t in account["tables"] if t["name"] == name+".parquet"]
        raw = Path(table["path"]).read_bytes()
        assert (sha256(raw).hexdigest(), len(raw)) == (table["sha256"], table["bytes"])
        return pd.read_parquet(BytesIO(raw))

    _, matrix, actions, issues, _, _ = target.cache["stock_panel"]
    if early:
        quote = matrix[i, names.index("600455.SH")]
        assert quote["halt_status"] == 2 and np.isnan(quote["open"]) and np.isnan(quote["close"])
        account, = [a for a in receipt["accounts"] if (a["role"], a["scenario"]) == ("candidate", "normal")]
        orders = book(account, "orders")
        rejected = orders[orders.trade_date.eq(pd.Timestamp("2011-05-16")) & orders.ts_code.eq("600455.SH")]
        assert rejected.status.tolist() == ["suspended"] and rejected.fill_quantity.tolist() == [0]
    elif conv:
        # M0d adjudicated 000010.SZ (3-for-1 conversion) & 000738.SZ (0.062 cash) must execute without issues.
        assert not any(r["ts_code"] in ("000010.SZ", "000738.SZ") for r in issues)
        match = [r for r in actions if r["ts_code"] == "000010.SZ" and r["record_date"] == "2013-07-17"]
        assert len(match) == 1 and match[0]["share_ratio"] == 3.0
        account, = [a for a in receipt["accounts"] if (a["role"], a["scenario"]) == ("candidate", "normal")]
        credits = book(account, "corporate_actions")
        rows = credits[credits.ts_code.eq("000738.SZ")]
        assert len(rows) > 0 and rows.event_id.nunique() == 1 and rows.cash.gt(0).all()
    else:
        assert not any(r["ts_code"] == "000751.SZ" for r in actions + issues)
        assert [r["error"] for r in issues if r["ts_code"] == "600074.SH" and
                r.get("record_date") == "2013-12-27"] == ["unresolved_adjudicated_corporate_action"]
        for account in receipt["accounts"]:
            credits = book(account, "corporate_actions")
            assert len(credits) == 0 or not credits.ts_code.eq("000751.SZ").any()
            issues_book = book(account, "corporate_action_issues")
            block = issues_book.loc[issues_book.event_id.eq("600074.SH-2013-12-27-None")]
            assert block.error.tolist() == ["unresolved_adjudicated_corporate_action"]
    print("M0c/d", start, end, receipt["run_id"], receipt["artifact"], receipt["verified_accounts"])


LANES = [TrendMainboard,TrendETF,AERETF]


def fixture_lane(cls):
    lane = cls()
    entities = tuple(f"600{i:03}.SH" for i in range(16)) if cls == TrendMainboard else tuple(
               f"510{i:03}.SH" for i in range(16))
    lane.symbols = lambda vault: entities
    def bars(columns, start, end):
        dates = pd.bdate_range(end=start, periods=22).append(pd.bdate_range(start,end,periods=None)[1:101])
        dates = dates.append(pd.DatetimeIndex([end])).strftime("%Y-%m-%d").unique()
        rng = np.random.default_rng(41)
        shape = (len(dates),len(entities))
        def frame(x):
            return pd.DataFrame(x,index=dates,columns=entities).loc[:,list(columns)]
        price = frame(np.exp(rng.normal(0,.012,shape).cumsum(axis=0)))
        mask = price.lt(0)
        mask.iloc[::9,0] = True
        return dict(price=price,close=price,open=price,pre_close=price.shift(),high=price*1.01,low=price*.99,
                    factor=price**0,amount=frame(rng.uniform(100,10000,shape)),size=price*1000 if cls==TrendMainboard else None,
                    halted=mask,up=price.lt(0),down=price.lt(0),tradable=~mask)
    lane.bars = bars
    return lane


def test_ohlcv_fields_use_trailing_quotes_and_eligible_daily_ranks():
    from quant_research_blind_oracle.adapters.market import ohlcv_features
    from quant_research_blind_oracle.schema import MARKET_FEATURES
    rng = np.random.default_rng(13)
    shape = (80, 6)
    df = pd.DataFrame
    close = df(rng.uniform(10, 20, shape))
    factor = df(rng.uniform(.9, 1.1, shape))
    high, low = close + rng.random(shape), close - rng.random(shape)
    low.iloc[64, 2] = high.iloc[64, 2] = close.iloc[64, 2]
    low.iloc[64, 3] = high.iloc[64, 3] + 1
    amount = df(rng.uniform(50, 500, shape))
    opening, previous = close * rng.uniform(.95, 1.05, shape), close.shift(1)
    price = close * factor
    bars = dict(close=close, price=price, factor=factor, high=high, low=low, open=opening,
                pre_close=previous, amount=amount, tradable=close.gt(0), halted=close.lt(0))
    bars["halted"].iloc[64, 5] = True
    clusters = np.tile([1, 1, 2, 2, 0, 1], (len(close), 1))
    all_fields = ohlcv_features(bars, clusters, close.index)
    prefix = ohlcv_features({k:v.iloc[:65] for k,v in bars.items()}, clusters[:65], close.index[:65])
    assert set(all_fields) == set(MARKET_FEATURES)
    for k in prefix:
        np.testing.assert_array_equal(all_fields[k][:65], prefix[k])
    r = price.pct_change()
    sigma = r.iloc[45:65].std()
    spread = (high-low).where(low.le(close) & close.le(high))
    today = r.iloc[64]
    relative = today - today.groupby(clusters[64]).transform("mean")
    expected = dict(vol_ratio_5_20=r.iloc[60:65].std()/sigma, intraday_range_rank=(spread/close).iloc[60:65].mean(skipna=False),
                    amount_ratio_5_20=amount.iloc[60:65].mean()/amount.iloc[45:65].mean(),
                    cluster_rel_return_rank=relative.where(clusters[64]>0),
                    gap_return_rank=(opening.iloc[64]/previous.iloc[64]-1)/sigma,
                    close_pos_in_range=((close-low)/spread.where(spread>0)).iloc[60:65].mean(skipna=False))
    for h in (20, 60):
        expected[f"drawdown_{h}_rank"] = price.iloc[64]/(high*factor).iloc[65-h:65].max()-1
        expected[f"return_{h}_rank"] = price.iloc[64]/price.iloc[64-h]-1
    for k, values in expected.items():
        values = values.mask(bars["halted"].iloc[64])
        if k != "close_pos_in_range":
            values = values.rank(pct=True)
        np.testing.assert_allclose(all_fields[k][64], values, err_msg=k)


def test_legacy_frozen_campaign_only_supplies_its_original_fields():
    from quant_research_blind_oracle.schema import MARKET_FEATURES
    lane = TrendMainboard()
    oracle = make_oracle(ledger=Ledger(sqlite3.connect(":memory:")), adapters=Registry({lane.name:lane}),
                         evaluator=RustEvaluator(), master_key=b"o"*32)
    config = lane.config(budgets=dict(V1=1,V2=1),threshold=0., noise_scale=.1,c5_baseline=0,finalist_limit=1)
    config["features"] = sorted(set(FIELDS) - set(MARKET_FEATURES))
    oracle.init_campaign("legacy", **config)
    def submit(code):
        return oracle.submit("legacy", code, CONSTRUCTION, "Dispersion raises excess returns.", "dispersion:high>low", "V0")
    assert oracle.get_feedback("legacy", submit(CODE)["trial_id"]) == {"status":"valid"}
    with pytest.raises(OracleError, match="SIGNAL_PermissionError"):
        submit(CODE.replace("return_rank", "gap_return_rank"))
    oracle.ledger.store.close()


def test_vault_panel_reuse_is_immutable_and_scoped():
    lane = fixture_lane(AERETF)
    vault = VaultSpec("V1", "contaminated_retest")
    names = lane.symbols(vault)
    def panel(campaign, view, entities, seed):
        raw = lane.features(campaign, view, entities, seed)
        return raw, lane.blind_panel(raw, entities, seed)[0]
    raw, tensor = panel("a", vault, names, b"a")
    again, same = panel("a", vault, names, b"a")
    assert raw is again and tensor is same
    with pytest.raises(ValueError):
        raw["return_rank"].setflags(write=True)
    for args in (("b", vault, names, b"a"), ("a", vault, names, b"b"),
                 ("a", vault, names[:-1], b"a"), ("a", VaultSpec("V2", "contaminated_retest"), names, b"a")):
        raw, tensor = panel("a", vault, names, b"a")
        other, different = panel(*args)
        assert other is not raw and different is not tensor


def offline_factory():
    from test_sandbox_and_budget import observations as fixture_observations
    def evaluate(cid,vault,target):
        data = fixture_observations()
        # Match every account vector to the admitted vault sessions.
        n = len(target.returns)
        for key, value in list(data.items()):
            if isinstance(value,np.ndarray):
                data[key] = np.resize(value,(n,*value.shape[1:]))
        data["asset_returns"] = target.returns.to_dict("list")
        if target.adapter.tags["asset_class"]=="etf":
            del data["size_rank"]
        return data
    lanes = [fixture_lane(cls) for cls in LANES]
    return make_oracle(ledger=Ledger(sqlite3.connect(os.environ["BLIND_TEST_DATABASE"])),
                       adapters=Registry({a.name:a for a in lanes}),evaluator=evaluate,master_key=b"o"*32)


@pytest.mark.parametrize("cls",LANES)
def test_seed_invariant_targets(cls):
    lane = fixture_lane(cls)
    vault = VaultSpec("V3-Recent","contaminated_retest")
    entities = lane.universe("seed",vault)
    a,b = [formed(lane,"seed",vault,entities,x*32) for x in (b"a",b"b")]
    assert json.dumps(a.grid,sort_keys=True).encode()==json.dumps(b.grid,sort_keys=True).encode()
    for day, seats in a.grid.items():
        assert sum(seats.values()) <= 1 and len(seats)<=5 and all(0<w<=.2 for w in seats.values())
        assert all(a.features["can_buy"][a.returns.index.get_loc(day),entities.index(s)] for s in seats)
    tied = np.ones(b.scores.shape)
    assert not any(lane.target_weights("seed",vault,entities,tied,CONSTRUCTION).grid.values())
    assert set(a.features)==set(FIELDS) and not set(a.features) & (FORBIDDEN | FUNDAMENTALS)
    left,right = asset_halves(entities,keyed(b"a"*32,"campaign","seed"))
    assert not left & right and left | right == set(entities) and abs(len(left)-len(right))<=1


def test_disk_panel_scope_integrity_and_aggressive_construction(tmp_path, monkeypatch):
    monkeypatch.setenv("BLIND_ORACLE_CACHE_DIR", str(tmp_path))
    lane = fixture_lane(TrendMainboard)
    lane.panel_sources = lambda vault: ("fixture-ohlcv",)
    entities = lane.symbols(None)
    vault = VaultSpec("V1", "contaminated_retest")
    raw = lane.features("one", vault, entities, b"a"*32)
    other = fixture_lane(TrendMainboard)
    other.panel_sources = lane.panel_sources
    def miss(*args):
        raise AssertionError("cold build")
    other.bars = miss
    hit = other.features("one", vault, entities, b"a"*32)
    for key in raw:
        assert raw[key].tobytes() == hit[key].tobytes()
        with pytest.raises(ValueError):
            hit[key].flags.writeable = True
    aggressive = dict(CONSTRUCTION, top_k=3, volatility_target=1., weight_cap=.35)
    menu = other.config(menu={k:[v] for k,v in aggressive.items()})["menu"]
    assert menu["top_k"] == (3,)
    t = other.target_weights("one", vault, entities, hit["turnover_rank"], aggressive)
    assert any(len(w) == 3 for w in t.grid.values())
    for campaign, v, cols, seed in (("two", vault, entities, b"a"*32), ("one", vault, entities, b"b"*32),
                                    ("one", vault, entities[::-1], b"a"*32),
                                    ("one", VaultSpec("V2", "contaminated_retest"), entities, b"a"*32)):
        with pytest.raises(AssertionError, match="cold build"):
            other.features(campaign, v, cols, seed)
    panel, = (tmp_path / "features").glob("*/panel.npz")
    panel.chmod(0o600)
    with panel.open("r+b") as f:
        f.write(b"X")
    lane._session.key = None
    with pytest.raises(OracleError, match="SOURCE_DIFFERS"):
        lane.features("one", vault, entities, b"a"*32)


def test_broad_liquid_20_base_is_invariant_to_candidate_step_and_top_k(tmp_path, monkeypatch):
    monkeypatch.setenv("BLIND_ORACLE_CACHE_DIR", str(tmp_path))
    lane = fixture_lane(TrendMainboard)
    entities = lane.symbols(None)
    vault = VaultSpec("V1", "contaminated_retest")
    raw = lane.features("r105-base-check", vault, entities, b"b"*32)
    t_fast = lane.target_weights("r105-base-check", vault, entities, raw["return_rank"],
                                 dict(top_k=3, volatility_target=0.95, rebalance_step=1, weight_cap=0.35, mode="long_only"),
                                 base_policy="broad_liquid_20")
    t_slow = lane.target_weights("r105-base-check", vault, entities, raw["return_rank"],
                                 dict(top_k=10, volatility_target=0.5, rebalance_step=20, weight_cap=0.2, mode="long_only"),
                                 base_policy="broad_liquid_20")
    assert t_fast.base == t_slow.base
    assert len(t_fast.base) == len(t_slow.grid) and len(t_fast.base) < len(t_fast.grid)
    assert t_fast.grid != t_slow.grid
    # Main-board broad_liquid_20 must stay <=15 names so 100-share lots on 100,000 CNY capital stay affordable.
    assert max(len(w) for w in t_fast.base.values()) <= 15
    assert all(w >= 0.05 for day in t_fast.base.values() for w in day.values() if w > 0)
    with pytest.raises(OracleError, match="INVALID_BASE_POLICY"):
        lane.target_weights("r105-base-check", vault, entities, raw["return_rank"], CONSTRUCTION, base_policy="bad")


def test_stock_orders_base_slots_decoupled_from_candidate_top_k(monkeypatch, tmp_path):
    from ops.blind_oracle import stock_orders
    captured = {}

    def fake_form(study, strategy, *args, **kwargs):
        captured["roles"] = strategy["roles"]
        raise RuntimeError("STOP_AFTER_ROLES")

    monkeypatch.setattr(stock_orders, "store_for", lambda settings: None)
    monkeypatch.setattr(stock_orders.execution, "file_reference", lambda p: {"sha256": "b" * 64, "bytes": 1})
    source_market = tmp_path / "source-market.json"
    source_market.write_text(json.dumps({"packet": {"sha256": stock_orders.STOCK}, "boards": ["main"],
                                         "face_values": {}}), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(stock_orders, "verified", lambda digest: source_market)
    monkeypatch.setattr(stock_orders, "packed_market", lambda *a, **kw: {"sha256": "c" * 64, "bytes": 1})
    monkeypatch.setattr(stock_orders, "form_stock_books", fake_form)

    class DummyStore:
        def batch_connections(self):
            from contextlib import nullcontext
            return nullcontext()
        def verified_cas_scope(self):
            from contextlib import nullcontext
            return nullcontext()

    monkeypatch.setattr(stock_orders, "store_for", lambda settings: DummyStore())
    client = type("C", (), {"settings": {"build_sha256": "b" * 64}, "release": tmp_path})()
    syms = [f"6000{i:02d}.SH" for i in range(15)]
    targets = type("T", (), {
        "returns": pd.DataFrame(np.zeros((2, 15)), index=["2025-01-02", "2025-01-03"], columns=syms),
        "grid": {"2025-01-02": {s: 0.2 for s in syms[:5]}},
        "base": {"2025-01-02": {s: 1 / 15 for s in syms}},
        "neighbor": {"2025-01-02": {s: 1 / 6 for s in syms[:6]}},
        "construction": dict(top_k=5, volatility_target=0.95, rebalance_step=20, weight_cap=0.2, mode="long_only"),
        "adapter": type("A", (), {"supplement": None})(),
    })()
    with pytest.raises(RuntimeError, match="STOP_AFTER_ROLES"):
        stock_orders.prepare_stock(client, work, "r106-test", targets, vault="V1")
    assert captured["roles"] == {"candidate": {"slots": 5}, "base": {"slots": 15}, "neighbor": {"slots": 6}}


@pytest.mark.parametrize("cls",LANES)
def test_stdio_lifecycle(cls,tmp_path,monkeypatch):
    lane = fixture_lane(cls)
    cid = lane.name
    monkeypatch.setenv("BLIND_TEST_DATABASE",str(tmp_path/"m2.sqlite"))
    oracle = offline_factory()
    config = lane.config(budgets=dict(V1=1,V2=1),threshold=-1000.,noise_scale=.01,c5_baseline=0,finalist_limit=1)
    oracle.init_campaign(cid,**config)
    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ,PYTHONPATH=os.pathsep.join(map(str,(root/"src",root,Path(__file__).parent))))
    argv = [sys.executable,str(root/"ops/blind_oracle/mcp_server.py"),"--campaign",cid,
            "--factory","test_cross_lane_adapters:offline_factory"]
    with subprocess.Popen(argv,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as process:
        def rpc(method,params):
            process.stdin.write(json.dumps(dict(id=1,jsonrpc="2.0",method=method,params=params))+"\n")
            process.stdin.flush()
            return json.loads(process.stdout.readline())["result"]
        def call(tool, **args):
            result = rpc("tools/call",dict(name="oracle_"+tool,arguments=dict(campaign_id=cid,**args)))
            assert not result.get("isError"), result
            body = result["content"][0]["text"]
            assert not LEAK.search(body) and "bt-archive" not in body
            return json.loads(body)
        try:
            rpc("initialize",{})
            desc = call("describe_schema")
            assert desc["tags"] == {k:v for k,v in lane.tags.items() if k != "market"}
            assert oracle.ledger.state(cid)["config"]["tags"] == lane.tags
            assert set(desc["features"]) == set(FIELDS) and len(FIELDS) == 24
            for v in ("V0","V1","V2"):
                trial = call("submit",vault=v,signal_code=CODE,construction=CONSTRUCTION,
                             hypothesis="Dispersion raises excess returns.",regime_prediction="dispersion:high>low")
                report = call("get_feedback",trial_id=trial["trial_id"])
                if v=="V1":
                    assert ("size_rank" in report["metrics"]) == (cls==TrendMainboard)
                elif v=="V2":
                    assert report=={"threshold":"pass"}
            assert call("budget_status")["C5"]==2
        finally:
            process.stdin.close()
    assert len(oracle.seal_finalists(cid))==1 and len(oracle.unseal_v3(cid))==2
    trials = oracle.ledger.audit(cid)["trials"]
    assert len(trials)==5 and all(t["status"]=="done" for t in trials)
    oracle.ledger.store.close()


def test_stock_supplement_seam(tmp_path,monkeypatch):
    import quant_research_blind_oracle.adapters.trend_mainboard as stock
    def pack(name,days):
        path=tmp_path/name
        with ZipFile(path,"w") as z:
            symbols=["600000.SH","300001.SZ","301001.SZ","688001.SH","689001.SH"]
            z.writestr("directory.json",json.dumps([dict(entity_id=s,ticker=s,identity_state="reconciled",
              board="main" if i==0 else "chinext" if i<3 else "star") for i,s in enumerate(symbols)]))
            z.writestr("pool_width.parquet",pd.DataFrame(dict(trade_date=days)).to_parquet(index=False))
            for d in days:
                frame = pd.DataFrame([dict(trade_date=d,entity_id=s,listed=True,close=10,open=10,high=11,low=9,pre_close=10,adj_factor=1,vol=10,
                        amount=100,circ_mv=1000,suspend_state="no_event",limit_state="native",
                        limit_evidence="native",up_limit=10 if d<"2014" else 11,down_limit=9) for s in symbols])
                z.writestr(f"market/{d[:6]}.parquet",frame.to_parquet(index=False))
        return path
    orig=pack("stock.zip",["20140102","20150105","20171229"])
    extra=pack("supplement.zip",["20091231","20100104","20131231"])
    halts = tmp_path/"halts.json"
    halts.write_text(json.dumps(dict(source_sha256=stock.STOCK,halt_intervals=[])))
    digest = sha256(extra.read_bytes()).hexdigest()
    early_halts = tmp_path/"early-halts.json"
    early_halts.write_text(json.dumps(dict(source_sha256=digest,halt_intervals=[])))
    manifest = tmp_path/"manifest.json"
    manifest.write_text(json.dumps({"zip_object":{"sha256":digest,"byte_size":extra.stat().st_size}}))
    monkeypatch.setattr(stock, "SUPPLEMENT", digest)
    paths = {stock.HALTS_EARLY:early_halts,stock.HALTS:halts,stock.STOCK:orig,digest:extra}
    monkeypatch.setattr(stock,"verified",paths.__getitem__)
    monkeypatch.setattr("quant_research_blind_oracle.adapters.market.cas_path", paths.__getitem__)
    monkeypatch.setenv("BLIND_ORACLE_CACHE_DIR", str(tmp_path / "cache"))
    assert TrendMainboard(str(manifest)).supplement == TrendMainboard(digest).supplement == extra
    lane=TrendMainboard(str(extra))
    vault=VaultSpec("V3-Early","contaminated_retest")
    cols=lane.universe("test",vault)
    assert cols==("600000.SH",)
    panel=lane.bars(cols,*lane.window(vault))
    assert list(panel["price"].index)==["2009-12-31","2010-01-04","2013-12-31","2014-01-02","2015-01-05","2017-12-29"]
    assert panel["up"].loc["2013-12-31"].all() and not panel["up"].loc["2014-01-02"].any()
    assert TrendMainboard().window(vault)==WINDOWS["V3-Early"] and lane.window(vault)[0]=="2010-01-04"
    with pytest.raises(OracleError):
        lane.window(VaultSpec("V3-Early","clean_lockbox"))


@pytest.mark.skipif(not os.getenv("BT_ARCHIVE_ROOT"), reason="live NAS archive not configured")
@pytest.mark.parametrize("cls",[TrendETF,AERETF])
def test_real_etf_feedback(cls):
    class Slice(cls):
        def window(self,vault):
            super().window(vault)
            return "2025-01-02","2025-04-30"
    lane=Slice()
    entities=tuple(sorted(AERETF().symbols(None)))
    pool = lane.symbols(None)
    assert len(pool)==(17 if cls==AERETF else 1878) and set(entities)<=set(pool)
    vault = VaultSpec("V3-Recent","contaminated_retest")
    if cls == TrendETF:
        # Empty quote histories and unknown listing dates must survive a full-pool feature read.
        features = lane.features("full-pool",vault,pool,b"c"*32)
        assert features["return_rank"].shape[1] == len(pool) and np.any(~features["can_buy"].any(axis=0))
    target=formed(lane,"etf-smoke",vault,entities,b"c"*32)
    receipt=RustEvaluator().run("etf-smoke",target)
    assert receipt["verified_accounts"]==9
    data=observations(receipt,target)
    data.update(rank_ic(target.scores.to_numpy(),data["asset_returns"],entities))
    report=feedback(data,"dispersion:high>low",3).public()
    assert "size_rank" not in report["metrics"] and data["turnover"].sum()>0
    print("verified",lane.name,receipt["run_id"],receipt["artifact"])


@pytest.mark.skipif(not os.getenv("BT_ARCHIVE_ROOT"), reason="live NAS archive not configured")
@pytest.mark.parametrize("start,end", [("2015-04-01", "2015-04-30"), ("2021-05-06", "2021-07-02")])
def test_real_aer_halted_split_continuity(start, end):
    class SplitSlice(AERETF):
        def window(self, vault):
            super().window(vault)
            return start, end
    lane = SplitSlice()
    vault = VaultSpec("V1", "contaminated_retest")
    entities = lane.symbols(vault)
    target = formed(lane, "aer-split-"+start, vault, entities, b"d" * 32)
    receipt = RustEvaluator().run("aer-split-"+start, target)
    assert receipt["verified_accounts"] == 9
    data = observations(receipt, target)
    assert np.isfinite(data["net"]).all() and float(data["net"].abs().max()) < 0.15
