"""Offline option-B formation, independent worlds and native service re-formation."""

import json
import sys
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signal_runtime.dynamic_stock_round import (
    FractionalPassive,
    SignalWindow,
    _opening_status,
    prepare_cohort,
)
from test_dynamic_stock_engine import check_formed_admission, source_fixture


@pytest.fixture
def rules(tmp_path, monkeypatch):
    import quant_research_signals

    module = "quant_research_signals.engineering_stock_fixture"
    monkeypatch.setattr(
        quant_research_signals, "__path__", [str(tmp_path), *quant_research_signals.__path__]
    )
    path = tmp_path / "engineering_stock_fixture.py"
    path.write_text(
        """
import numpy as np

def hold(price, eligible, prior, control, buy_blocked_limit_up):
    mask = eligible & (~buy_blocked_limit_up | eligible.index.isin(prior))
    held = [s for s in prior if mask[s]]
    if held and not control:
        return held
    scores = (price.iloc[-1] / price.iloc[0]).where(mask).dropna()
    best = scores[scores == scores.max()]
    return list(best.index) if len(best) == 1 else []

def residual(price, eligible, prior, control, market_factor, buy_blocked_limit_up):
    r = np.log(price / price.shift()).iloc[1:]
    x = market_factor.to_numpy()
    if not np.isfinite(x).all() or np.var(x) == 0:
        return []
    beta = r.sub(r.mean()).mul(x-x.mean(),axis=0).mean()/np.var(x)
    alpha = (r.mean() - beta*x.mean()).where(eligible & ~buy_blocked_limit_up)
    winners = alpha[alpha == alpha.max()]
    return list(winners.index) if len(winners) == 1 else []
""",
        encoding="utf8",
    )
    common = dict(
        source_sha256=file_reference(path)["sha256"],
        slots=1,
        step=1,
        lookback=4,
        changes_only=False,
        control=False,
        prior_basis="previous_target",
    )
    yield {
        "candidate": dict(common, function=module + ".hold"),
        "control": dict(
            common, function=module + ".residual", market_factor="anonymous_equal_weight", control=True
        ),
    }
    sys.modules.pop(module, None)


def stock_source(path, days, *, shock=None, split=True):
    """Keep all source records and their member inventory physically inside the test archive."""
    names = ["A.SZ", "B.SZ", "C.SH", "D.SH"]
    source_fixture(path, days, names)
    with ZipFile(path) as archive:
        data = {n: archive.read(n) for n in archive.namelist() if n != "member_hashes.json"}
    directory = json.loads(data["directory.json"])
    for row in directory:
        row["listing"] = "20130101"
    directory[-1].update(board="star", lot_min=200, lot_step=1)
    if len(days) > 29:
        directory[1]["delisting_exclusive"] = days[29].replace("-", "")
    data["directory.json"] = json.dumps(directory).encode()
    calendar = BytesIO()
    with ZipFile(calendar, "w") as prior:
        prior.writestr("pages.json", json.dumps([{"member": "dates.json"}]))
        prior.writestr(
            "dates.json",
            json.dumps(
                {
                    "data": {
                        "fields": ["exchange", "cal_date"],
                        "items": [
                            ["SSE", str(d.date())] for d in pd.bdate_range("2023-01-02", periods=200)
                        ],
                    }
                }
            ),
        )
    data["raw/prior_calendar.zip"] = calendar.getvalue()
    for name in list(data):
        if not name.startswith("market/"):
            continue
        f = pd.read_parquet(BytesIO(data[name]))
        i = f.trade_date.map({d.replace("-", ""): i for i, d in enumerate(days)})
        j = f.entity_id.map(dict(zip(names, range(4))))
        f["circ_mv"] = 10000.0 + j
        f["turnover_rate"] = j + 1.0
        f["ordinary_share"] = f["action_terms_known"] = True
        f["st_state"] = ((i == 22) & (j == 0)).astype(int)
        f["listed"] = (i < 29) | (j != 1)
        f["eligible"] &= f.st_state.eq(0) & f.listed
        f["amount"] = 30000.0
        f["median_amount20_cny"] = 30000000.0
        f.loc[(i == 23) & (j == 2), "suspend_state"] = "full_day"
        f.loc[f.suspend_state.eq("full_day"), "eligible"] = False
        f.loc[(i == 20) & (j == 3) | (i == 21) & (j == 2), "up_limit"] = f.close
        if split:
            after = (i >= 19) & (j == 2)
            f.loc[after, "adj_factor"] = 2.0
            f.loc[after, ["open", "high", "low", "close", "pre_close", "up_limit", "down_limit"]] /= 2.0
        if shock is not None:
            select = (i == shock) & (j == 0)
            f.loc[select, "adj_factor"] *= 2
        data[name] = f.to_parquet(index=False)
    if len(days) > 27:

        def day(i):
            return days[i].replace("-", "")

        data["implemented_dividends.parquet"] = pd.DataFrame(
            [
                dict(
                    entity_id="D.SH",
                    source_code="D.SH",
                    known_at=day(22),
                    record_date=day(24),
                    ex_date=day(25),
                    pay_date=day(26),
                    div_listdate=day(27),
                    cash_div_tax=0.2,
                    stk_bo_rate=0.0,
                    stk_co_rate=1.0,
                    stk_div=1.0,
                    overlapping_implementation=False,
                    source_ref="synthetic disclosure",
                )
            ]
        ).to_parquet(index=False)
    with ZipFile(path, "w") as archive:
        for name, raw in data.items():
            archive.writestr(name, raw)
        archive.writestr(
            "member_hashes.json",
            json.dumps({n: dict(bytes=len(v), sha256=sha256(v).hexdigest()) for n, v in data.items()}),
        )
    return file_reference(path)


def test_registered_service_and_source_tampering(tmp_path, rules):
    check_formed_admission(tmp_path, rules)


def test_future_past_physical_prefix_and_blind_worlds(tmp_path, rules):
    dates = pd.bdate_range("2024-01-02", periods=34).strftime("%Y-%m-%d").tolist()

    def form(label, days, *, shock=None, split=True, **kwargs):
        path = tmp_path / (label + ".zip")
        ref = stock_source(path, days, shock=shock, split=split)
        return prepare_cohort(
            path, ref, None, start=days[20], end=days[-1], roles=rules, face_values={}, **kwargs
        )[1]

    expected = form("base", dates)
    assert expected["candidate"][dates[20]] == {"C.SH": 1.0}
    assert expected["candidate"][dates[21]] == {"C.SH": 1.0}
    assert expected["candidate"][dates[23]] != {"C.SH": 1.0}
    assert form("unadjusted_action_equivalent", dates, split=False) == expected
    assert form("past", dates, shock=20)["candidate"][dates[20]] == {"A.SZ": 1.0}
    future = form("future", dates, shock=27)
    for world in ("prefix", "u6", "u7"):
        assert form(world, dates, world=world) == expected
    for stop in range(22, len(dates)):
        prefix = form(str(stop), dates[:stop])
        for role in rules:
            assert prefix[role] == {d: w for d, w in expected[role].items() if d < dates[stop - 1]}
            assert {d: w for d, w in future[role].items() if d < dates[27]} == {
                d: w for d, w in expected[role].items() if d < dates[27]
            }
    excluded = form("excluded", dates, excluded_symbol="C.SH")
    assert excluded["candidate"][dates[20]] != expected["candidate"][dates[20]]
    assert all("C.SH" not in w for g in excluded.values() for w in g.values())


def test_prior_membership_factor_and_missing_terminal_mark():
    from quant_research_signal_runtime.dynamic_stock_round import market_increment

    previous = np.array([10.0, 20.0, 30.0])
    current = np.array([11.0, 24.0, 99.0])
    mask = np.array([True, True, False])
    assert market_increment(previous, current, mask) == pytest.approx((np.log(1.1) + np.log(1.2)) / 2)
    assert market_increment(previous[::-1], current[::-1], mask[::-1]) == market_increment(
        previous, current, mask
    )
    assert market_increment(previous[:1], current[:1], mask[:1]) == pytest.approx(np.log(1.1))
    current[1] = np.nan
    assert np.isnan(market_increment(previous, current, mask))


def test_fractional_equal_at_next_open_and_missing_mark():
    index = FractionalPassive(["a", "b"])

    def session(day, opening, closing):
        frame = pd.DataFrame(
            dict(open=opening, close=closing, adj_factor=1.0, listed=True, suspend_state="no_event",
                 limit_state="native", up_limit=30, down_limit=5),
            index=["a", "b"],
        )
        index.session(day, frame, pd.Series(0, index=frame.index))

    session("01", [10, 20], [10, 20])
    index.pending = {"a": 0.5, "b": 0.5}
    session("02", [20, 20], [22, 24])
    assert index.nav == pytest.approx(1.15)
    session("03", [22, 24], [np.nan, 24])
    assert index.problem.startswith("03")


def test_fractional_directional_limits_and_locked_sale():
    index = FractionalPassive(["a", "b"])
    frame = pd.DataFrame(dict(open=[10., 10.], close=10., adj_factor=1., listed=True,
                              suspend_state="no_event", limit_state="native",
                              up_limit=[12., 10.], down_limit=8.), index=["a", "b"])
    index.pending = {"a": 0.5, "b": 0.5}
    index.session("01", frame, pd.Series(0, index=frame.index))
    assert list(index.units) == [0.05, 0.] and index.cash == 0.5
    frame["open"] = [8., 10.]
    frame["up_limit"] = 12.
    index.pending = {"b": 1.}
    index.session("02", frame, pd.Series(0, index=frame.index))
    assert list(index.units) == pytest.approx([0.05, 0.05])
    assert index.cash == pytest.approx(0)


@pytest.mark.parametrize("timing, executable", [
    ("13:00-15:00", True), ("09:30-10:00,14:06-14:55", False),
    ("09:31-10:00", True), ("unknown", False), ("13:00-15:00,?", False), ("", False),
])
def test_600747_opening_auction_from_raw_day(timing, executable):
    symbol = "600747.SH"
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        archive.writestr("pages.json", json.dumps([{"api": "suspend_d", "member": "suspend_d-4.json"}]))
        archive.writestr("suspend_d-4.json", json.dumps({"data": {
            "fields": ["ts_code", "trade_date", "suspend_timing", "suspend_type"],
            "items": [[symbol, "20150203", timing, "S"]],
        }}))
    frame = pd.DataFrame(dict(open=6.25, close=6.50, adj_factor=1., listed=True,
                              suspend_state="timed_halt" if timing else "uncertain_halt",
                              limit_state="native", up_limit=6.88, down_limit=5.63), index=[symbol])
    status = _opening_status(frame.suspend_state, "2015-02-03",
                             {"raw/days/20150203.zip": raw.getvalue()}.__getitem__, {symbol: symbol})
    assert (status.at[symbol] == 0) == executable
    index = FractionalPassive([symbol])
    index.pending = {symbol: 1.0}
    index.session("2015-02-03", frame, status)
    assert index.units.at[symbol] == pytest.approx(1 / 6.25 if executable else 0)
    assert index.cash == pytest.approx(0 if executable else 1)


@pytest.mark.parametrize("halt", ["timed_halt", "uncertain_halt"])
@pytest.mark.parametrize("factor", [1.0, 2.0])
def test_600785_locked_open_is_independent_of_afternoon_first_print(halt, factor):
    symbol = "600785.SH"
    names = [symbol, "other"]

    def replay(afternoon):
        index = FractionalPassive(names)
        index.units.at[symbol] = 1.0
        index.cash = 50.0
        index.mark.at[symbol] = 26.55
        index.pending = {"other": 0.5}
        frame = pd.DataFrame(dict(open=[afternoon, 10.], close=[30., 10.],
                                  pre_close=[26.55 / factor, 10.], adj_factor=[factor, 1.],
                                  listed=True, suspend_state=[halt, "no_event"],
                                  limit_state="native", up_limit=40., down_limit=5.), index=names)
        index.session("2015-09-15", frame, pd.Series([1, 0], index=names))
        assert index.problem is None
        assert index.nav == pytest.approx(50. + 30. * factor)
        return index.units.at["other"].hex()

    assert replay(29.21) == replay(26.55) == ((50. + 26.55) * 0.5 / 10.).hex()


def test_fractional_full_halt_and_effective_delisting():
    index = FractionalPassive(["locked", "other"])
    index.units.at["locked"] = 1.
    index.cash = 50.
    frame = pd.DataFrame(dict(open=[np.nan, 10.], close=[np.nan, 10.],
                              pre_close=[13.275, 10.], adj_factor=[2., 1.],
                              listed=True, suspend_state=["full_day", "no_event"],
                              limit_state="native", up_limit=40., down_limit=5.), index=index.units.index)
    status = pd.Series([2, 0], index=frame.index)
    index.session("01", frame, status)
    assert index.nav == 76.55 and index.problem is None
    index.pending = {"other": 1.}
    frame.loc["locked", "listed"] = False
    index.session("02", frame, status, ["locked"])
    assert list(index.units) == [0., 5.] and index.nav == 50.
    assert index.delisting_marks == [("02", "locked")]

    missing = FractionalPassive(frame.index)
    missing.units.at["locked"] = 1.
    frame.loc["locked", ["pre_close", "listed"]] = [np.nan, True]
    missing.session("01", frame, status)
    assert missing.problem == "01: missing held closing mark"


def test_full_width_window_peak():
    import os
    import subprocess

    names = [f"s{i}" for i in range(5482)]
    window = SignalWindow(names, 278, {"all": lambda **kwargs: ()})
    row = pd.DataFrame(
        {k: np.arange(5482, dtype=float) + 1 for k in window.values if k != "price"}, index=names
    )
    row = row.assign(
        eligible=True,
        listed=True,
        adj_factor=1.0,
        up_limit=row.close + 1,
        limit_state="native",
        suspend_state="no_event",
    )
    for i in range(278):
        window.append(pd.Timestamp("2020-01-01") + pd.Timedelta(days=i), row)
    rule = dict(lookback=277, slots=1, market_factor="anonymous_equal_weight")
    window.choose("all", rule, lambda **kwargs: (), frozenset(), prefix=True)
    if os.name == "nt":
        peak = int(
            subprocess.check_output(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64",
                ]
            )
        )
    else:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
            1 if sys.platform == "darwin" else 1024
        )
    assert peak < 2 * 1024**3
    print(f"5482 x 278 all panels, single process peak working set {peak} bytes")


def test_registered_worlds_native_orders_and_all_eight_books(tmp_path, rules):
    from test_dynamic_stock_engine import run, table
    from quant_research_signal_runtime.dynamic_stock_execution import account_binding
    from ops.backtest_service.dynamic_stock_orders import target_rows
    from test_dynamic_etf_performance_regressions import binary
    import subprocess
    import re

    dates = pd.bdate_range("2024-01-02", periods=34).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "stock-source.zip"
    ref = stock_source(path, dates)
    exe = binary.__wrapped__()
    from ops.backtest_service.dynamic_stock_orders import blind_ledger_check
    proof = blind_ledger_check(exe, path, {"packet": ref, "face_values": {}}, rules, dates[20:], tmp_path)
    assert proof["worlds"]["normal"] == proof["worlds"]["u7"]
    results = {}
    for world in ("normal", "u6", "u7"):
        folder = tmp_path / world
        folder.mkdir()
        packet, grids, days = prepare_cohort(
            path,
            ref,
            folder / "market.zip",
            start=dates[20],
            end=dates[-1],
            roles=rules,
            face_values={},
            world=world,
        )
        bindings = [
            account_binding(packet, s, target_rows(grids[r]), days[0], days[-1], rules[r]["slots"])
            for r in rules
            for s in ("normal", "cost", "delay")
        ]
        manifest = folder / "bindings.json"
        manifest.write_text(json.dumps(bindings), encoding="utf8")
        orders = json.loads(
            subprocess.check_output(
                [
                    exe,
                    "form-stock-trend-batch",
                    folder / "market.zip",
                    manifest,
                    file_reference(manifest)["sha256"],
                ]
            )
        )
        report = run(folder, 1)
        inverse = dict(zip(["blind_0", "blind_1", "blind_2", "blind_3"], ["D.SH", "C.SH", "B.SZ", "A.SZ"]))

        def restore(value):
            if world == "u6" and isinstance(value, str):
                return re.sub(r"blind_\d+", lambda m: inverse[m[0]], value)
            if world == "u7":
                if isinstance(value, pd.Timestamp):
                    return value - pd.Timedelta(days=863)
                if isinstance(value, str):
                    if re.match(r"^\d{8}:", value):
                        return (pd.Timestamp(value[:8]) - pd.Timedelta(days=863)).strftime(
                            "%Y%m%d"
                        ) + value[8:]
                    # Source event IDs remain immutable, target IDs contain the projected date.
                    return (
                        re.sub(
                            r"\d{4}-\d\d-\d\d",
                            lambda m: str((pd.Timestamp(m[0]) - pd.Timedelta(days=863)).date()),
                            value,
                        )
                        if value[:10] in days
                        else value
                    )
            return value

        native = [[{k: restore(v) for k, v in order.items()} for order in account] for account in orders]
        tables = {}
        for n, rows in enumerate(report["tables"]):
            for name in rows:
                frame = table(folder, name, n)
                for col in frame:
                    if frame[col].dtype == "object" or pd.api.types.is_datetime64_any_dtype(frame[col]):
                        frame[col] = frame[col].map(restore)
                tables[n, name] = frame
        if world == "normal":
            results = native, tables
            assert any(orders) and any(
                not frame.empty for (n, k), frame in tables.items() if k == "corporate_actions"
            )
        else:
            assert native == results[0]
            for key, frame in tables.items():
                pd.testing.assert_frame_equal(frame, results[1][key], check_exact=True)


def test_batch_freeze_reselects_factor_for_exclusion(tmp_path, rules):
    from types import SimpleNamespace
    from ops.backtest_service.dynamic_stock_orders import prepare_batch
    from ops.backtest_service.admit_research_orders import immutable

    dates = pd.bdate_range("2024-01-02", periods=32).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    packet = stock_source(path, dates)
    passive = dict(signal="equal", slots=4, step=1, lookback=1, screen_limit_up=True)
    spec = dict(
        roles=dict(rules, full=passive, liquid=dict(passive, signal="liquidity", slots=20)),
        candidate_roles=["candidate"],
        control_roles=["control"],
        base_roles=["full", "liquid"],
        controls={"candidate": ["control"]},
        task_id="engineering",
        periods={"early": [dates[20], dates[-1]]},
        face_values={},
        source_sha256=packet["sha256"],
        packet=packet,
        formation_contract="trend_stock_round_v1",
    )

    class Inputs:
        def __init__(self, root):
            self.root = root
            root.mkdir()

        def resolve(self, ref):
            assert ref == packet
            return path

        def pin(self, filename):
            return file_reference(filename)

        def save(self, name, value):
            filename = self.root / (name + ".json")
            immutable(filename, value)
            return self.pin(filename)

    def freeze(name, overrides):
        inputs = Inputs(tmp_path / name)
        protocol = dict(spec, **overrides)
        studies, counts = prepare_batch(
            SimpleNamespace(settings={}), inputs, protocol, inputs.save("protocol", protocol)
        )
        assert counts == {"early": len(dates) - 20} and studies["early"] == inputs.pin(
            inputs.root / "early-study.json"
        )

        def read(key):
            return json.loads((inputs.root / ("early-" + key + ".json")).read_bytes())

        assert read("theory")["full"]["calendar_cagr"] is None or np.isfinite(
            read("theory")["full"]["calendar_cagr"]
        )
        assert read("prefixes")["candidate"] == dates[20:-1]
        return read("factor"), read("grid")

    full, base = freeze("base", {})
    omit, excluded = freeze("exclude", {"excluded_symbol": "C.SH"})
    assert full["sessions"] == omit["sessions"] and full["sha256"] != omit["sha256"]
    assert base["candidate"][dates[20]] == {"C.SH": 1.0}
    assert all("C.SH" not in weights for grid in excluded.values() for weights in grid.values())
    for maturity in (90, 110):
        maturity_roles = {r: dict(rule, listing_sessions=maturity) for r, rule in spec["roles"].items()}
        _, maturity_grids = freeze(str(maturity), {"roles": maturity_roles})
        assert set(maturity_grids) == set(base)
    _, intervention = freeze(
        "loo",
        {
            "roles": dict(
                spec["roles"],
                candidate=dict(rules["candidate"], override_day=dates[20], override_role="control"),
            )
        },
    )
    assert intervention["candidate"][dates[20]] == base["control"][dates[20]]
    assert intervention["control"] == base["control"]
    engineering = dict(
        spec["roles"],
        candidate=dict(
            signal="momentum", slots=1, step=1, lookback=4, override_day=dates[20], override_role="control"
        ),
        control=dict(signal="liquidity", slots=2, step=1, lookback=4),
    )
    factor, builtin = freeze("builtin", {"signals": {}, "roles": engineering})
    assert not factor and builtin["candidate"][dates[20]] == builtin["control"][dates[20]]


def test_scorecard_and_live_comparison_read_pinned_books(tmp_path):
    from ops.backtest_service.dynamic_stock_round import CONT, EARLY, SCENARIOS, write_report
    from ops.backtest_service.admit_research_orders import immutable
    from quant_research.core.evaluation import metrics

    dates = pd.bdate_range("2020-01-02", periods=8)
    daily = pd.Series([0, 0.01, -0.02, 0.01, 0, 0.02, -0.01, 0.01], index=dates)
    results = {}
    spec = dict(
        round_id="fixture",
        roles={
            "candidate": {"step": 2},
            "control": {"step": 2},
            "full": {"step": 2, "signal": "equal"},
            "liquid": {"step": 2, "signal": "liquidity", "slots": 20},
        },
        candidate_roles=["candidate"],
        controls={"candidate": ["control"]},
        base_roles=["full", "liquid"],
        incumbents={},
    )
    (tmp_path / "studies").mkdir()
    immutable(
        tmp_path / "execution-environment.json",
        dict(environment="engineering-fixture", build_sha256="e" * 64),
    )
    deployed = tmp_path / "incumbents.parquet"
    pd.DataFrame(dict(trade_date=dates, daily_return=daily.values * 0.5)).to_parquet(deployed)
    tables = [dict(name="daily_equity.parquet", path=str(deployed), **file_reference(deployed))]
    origin = tmp_path / "incumbent.json"
    archive = {"sha256": "a" * 64, "bytes": 10}
    immutable(
        origin,
        dict(
            run_id="synthetic-base",
            artifact=archive,
            accounts=[
                dict(role=r, scenario=s, tables=tables) for r in ("family_mix", "t43") for s in SCENARIOS
            ],
        ),
    )
    spec["incumbents"][CONT] = dict(
        receipt=dict(path=str(origin), **file_reference(origin)), run_id="synthetic-base", archive=archive
    )
    for cohort in (CONT, EARLY, "cash_start_2020"):
        results[cohort] = {
            (r, s): (dict(metrics(daily), calendar_cagr=0.15, fees=5.0, slippage=2.0, exposure=0.75), daily)
            for r in spec["roles"]
            for s in SCENARIOS
        }
        folder = tmp_path / "service" / cohort
        folder.mkdir(parents=True)
        immutable(
            folder / "verified.json",
            dict(run_id="synthetic-" + cohort, artifact=archive, formation_authenticated=True),
        )
        immutable(
            tmp_path / "studies" / (cohort + "-theory.json"),
            {"full": dict(limitation=None, total_return=0.0, calendar_cagr=0.0)},
        )
    report = tmp_path / "report"
    grades = {
        "candidate": dict(
            start="2020-01-02",
            full_window=True,
            sessions=len(daily),
            flags={f"C{i}": {"status": "observed"} for i in range(1, 11)},
        )
    }
    write_report(tmp_path, spec, results, grades, report)
    score = json.loads((report / "scorecard.json").read_bytes())
    assert len(score["accounts"]) == 9 and len(score["incumbents"]) == 2
    assert all("decision" in row for row in score["incumbents"])
    assert score["passives"][1]["early_gate"] and score["annual"]["candidate"]["years"] == [
        "cash_start_2020"
    ]
    deployed.write_bytes(deployed.read_bytes() + b"x")
    with pytest.raises(ValueError, match="changed verified table"):
        write_report(tmp_path, spec, results, grades, report)


def test_persistent_worker_executes_newly_pinned_source(rules):
    from inspect import getfile
    from pathlib import Path
    from quant_research_signal_runtime.dynamic_stock_round import stock_functions

    original = stock_functions(rules)
    path = Path(getfile(original["candidate"]))
    path.write_bytes(path.read_bytes() + b"\ndef hold(**kwargs):\n    return ['new-source']\n")
    ref = file_reference(path)
    updated = {r: dict(cfg, source_sha256=ref["sha256"]) for r, cfg in rules.items()}
    assert stock_functions(updated)["candidate"]() == ["new-source"]
    with pytest.raises(ValueError, match="frozen signal source differs"):
        stock_functions(rules)


@pytest.mark.parametrize("positive", [True, False])
def test_w2_and_independent_c2_dispatch(tmp_path, monkeypatch, positive):
    from types import SimpleNamespace
    from ops.backtest_service import dynamic_stock_round as driver
    from ops.backtest_service.admit_research_orders import immutable
    from quant_research.core.evaluation import metrics

    cohort = driver.CONT
    studies = tmp_path / "studies"
    source = tmp_path / "service" / cohort
    studies.mkdir()
    (source / "formation").mkdir(parents=True)
    dates = pd.bdate_range("2020-01-02", periods=41)
    labels = dates.strftime("%Y-%m-%d")
    roles = dict(candidate=dict(step=10, parameters={}), control=dict(step=10), full=dict(step=10))
    spec = dict(
        roles=roles,
        candidate_roles=["candidate"],
        candidate_ids=["candidate"],
        controls={"candidate": ["control"]},
        base_roles=["full"],
        signals={"candidate": dict(lineage=[], neighbors={"low": {"step": 9}, "high": {"step": 11}})},
        effective_search_count=3,
        prospective_records=[],
        packet={},
        neighbor_cagr_floor=0.25,
        independent_concentration_probe=True,
    )
    immutable(studies / (cohort + "-market.json"), dict(packet={}))
    market = file_reference(studies / (cohort + "-market.json"))
    grids = {r: {d: {r: 1.0} for d in labels[::10]} for r in roles}
    immutable(studies / (cohort + "-grid.json"), grids)
    shared = {"sha256": "a" * 64, "bytes": 1}
    immutable(
        source / "service-plan.json",
        dict(
            execution=dict(
                source_execution={"runtime_ref": market},
                accounts=[
                    dict(account_identity=dict(identity={"shared_market_ref": shared})) for _ in roles
                ],
            )
        ),
    )
    immutable(
        source / "formation" / "formation.json",
        dict(details=dict(roles=roles, runtime_ref=market, shared_market_ref=shared)),
    )
    accounts = {}
    for role in roles:
        series = pd.Series(0.0, index=dates)
        if role == "candidate":
            series.iloc[4] = 0.01
            series.iloc[15] = 0.05 if positive else -0.10
        m = dict(
            metrics(series),
            calendar_cagr=0.4 if positive else -0.2,
            exposure=0.5,
            C2=dict(status="flagged", top_asset_share=0.75),
            C9=dict(status="observed"),
            asset_pnl={"champion": 75.0, "other": 25.0},
        )
        accounts.update({(role, s): (m, series) for s in driver.SCENARIOS})
    calls = {}

    def substitute(root, spec, label, updates, *, excluded):
        calls[label] = (updates, excluded)
        return dict(supplement=label)

    def observe(client, root, requests, factory):
        return {r["variant"]["supplement"]: dict(calendar_cagr=accounts["candidate","normal"][0]["calendar_cagr"],
                                                 net_excess=0.0) for r in requests}

    monkeypatch.setattr(driver, "supplement_variant", substitute)
    monkeypatch.setattr(driver, "run_supplements", observe)
    grades = driver.diagnostics(tmp_path, spec, {cohort: accounts}, SimpleNamespace(root=studies), None)
    assert calls["candidate-omit"] == ({}, "champion")
    if positive:
        assert calls["candidate-low"][0]["control"]["step"] == 9
        assert calls["candidate-LOO"][0]["candidate"]["override_day"] == labels[10]
        assert grades["candidate"]["flags"]["C1"]["neighbor_mean"] == 0.4
    else:
        assert set(calls) == {"candidate-omit"}


def test_cash_only_seats_have_zero_divergence_and_undefined_search_sharpe():
    from ops.backtest_service.dynamic_stock_round import divergence_event
    from ops.backtest_service.dynamic_etf_round import search_scores

    dates = pd.bdate_range("2020-01-02", periods=41)
    returns = pd.Series(0.0, index=dates)
    census, day = divergence_event({}, {}, 10, returns, returns)
    assert day is None and census["trigger_count"] == 0
    accounts = {(r, "normal"): ({}, returns) for r in ("c", "peer")}
    spec = dict(candidate_ids=["c"], effective_search_count=2)
    scores = search_scores(spec, accounts, {"c": {}, "peer": {}}, None)
    assert scores["c"]["status"] == "unverified" and scores["c"]["dsr"] is None


def test_supplement_retains_full_excluded_world_and_reuses_unchanged_bases(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from ops.backtest_service import dynamic_stock_round as driver
    from ops.backtest_service.admit_research_orders import immutable

    cohort = driver.CONT
    source = tmp_path / "service" / cohort
    source.mkdir(parents=True)
    parent = dict(run_id="synthetic", trial_id="original", artifact={"sha256": "a" * 64, "bytes": 1})
    immutable(source / "verified.json", parent)
    immutable(source / "service-plan.json", dict(execution=dict(source_execution={})))
    immutable(source / "prepared.json", dict(definition_sha256="d" * 64))
    spec = dict(
        round_id="fixture",
        periods={cohort: ["a", "b"]},
        candidate_roles=["r", "s"],
        control_roles=["p", "q"],
        controls={"r": ["p"], "s": ["q"]},
        base_roles=["full"],
        roles={r: {} for r in ("r", "s", "p", "q", "full")},
    )
    immutable(tmp_path / "protocol-freeze.json", spec)

    def freeze(client, inputs, declaration, protocol):
        inputs.root.mkdir()
        immutable(inputs.root / (cohort + "-factor.json"), {})
        return {cohort: protocol}, {cohort: 10}

    def fund(client, folder, round_id, studies, counts):
        (folder / "service" / cohort).mkdir(parents=True)
        immutable(folder / "service" / cohort / "service-plan.json", {"execution": {}})
        immutable(folder / "service" / cohort / "verified.json", parent)
        return {cohort: {}}

    monkeypatch.setattr(driver, "MySQLResearchLedger", lambda *a, **k: None)
    monkeypatch.setattr(
        driver, "RoundInputs", lambda root, *a: SimpleNamespace(root=root, pin=file_reference)
    )
    monkeypatch.setattr(driver, "prepare_batch", freeze)
    monkeypatch.setattr(driver, "fund_batch", fund)
    for label, updates, excluded in [
        ("neighbor", {"r": {"step": 9}, "p": {"step": 9}}, None),
        ("omit", {}, "removed"),
    ]:
        driver.supplement(None, tmp_path, spec, label, updates, excluded=excluded)
        frozen = json.loads((tmp_path / "supplements" / label / "protocol-freeze.json").read_bytes())
        assert frozen["parent_run"]["artifact"] == parent["artifact"]
        if excluded:
            assert frozen["roles"] == spec["roles"] and frozen["excluded_symbol"] == excluded
            assert not frozen["passive_references"]
        else:
            assert set(frozen["roles"]) == {"r", "p", "full"}
            assert frozen["passive_references"][cohort]["run_id"] == parent["run_id"]

def replace_members(path, updates):
    with ZipFile(path) as archive:
        members = {n: archive.read(n) for n in archive.namelist() if n != "member_hashes.json"}
    members.update(updates)
    inventory = {n: dict(bytes=len(b), sha256=sha256(b).hexdigest()) for n, b in members.items()}
    with ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
        archive.writestr("member_hashes.json", json.dumps(inventory))
    return file_reference(path), inventory


@pytest.mark.parametrize("status,effect,error", [
    ("resolved", "replace_source_rows_once", None),
    ("resolved", "no_holder_entitlement", None),
    ("void_duplicate", "suppress_source_rows", None),
    ("unresolved", "block_if_exposed", "unresolved_adjudicated_corporate_action"),
    ("resolved", "credit_existing_share_transfer_once", "unsupported_existing_share_transfer_if_exposed"),
])
def test_adjudicated_overlapping_dividends(tmp_path, status, effect, error):
    from quant_research_signal_runtime.dynamic_stock_round import verified_packet, _actions

    path = tmp_path / "source.zip"
    days = ["2017-07-07", "2017-07-10"]
    symbol = "601088.SH"
    source_fixture(path, days, [symbol])
    key = dict(entity_id=symbol, record_date="20170707", ex_date="20170710")
    table = pd.DataFrame([dict(key, cash_div_tax=cash) for cash in (2.51, 2.97)])
    member = "implemented_dividends.parquet"
    ref, inventory = replace_members(path, {member: table.to_parquet(index=False)})
    entry = dict(entity_id=symbol, known_at="2017-07-03", record_date=days[0], ex_date=days[1],
                 pay_date=days[1], share_available_date=None, stk_bo_rate=0, stk_co_rate=0,
                 cash_per_share=2.97 if effect == "replace_source_rows_once" else 0,
                 action_type="existing_share_transfer", adjudication_status=status, account_effect=effect,
                 source_key=key, source_rows=[dict(row_index=i) for i in (0, 1)], source_ref="notice")
    pack = dict(schema="qr-stock-action-adjudications-v1", source_sha256=ref["sha256"],
                source_member=member, source_member_sha256=inventory[member]["sha256"], action_adjudications=[entry])

    def apply():
        with verified_packet(path, ref, action_adjudications=pack) as packet:
            return _actions(packet.dividends, [symbol], days, {}, {}, packet.action_entries)

    actions, issues = apply()
    assert [a["cash_per_share"] for a in actions] == ([2.97] if effect == "replace_source_rows_once" else [])
    assert [i["error"] for i in issues] == ([error] if error else [])
    assert all(i["record_date"] == days[0] for i in issues)
    if error:
        import subprocess
        from test_dynamic_etf_performance_regressions import binary
        from test_dynamic_stock_engine import fixture, prices

        sessions = ["2017-07-05", "2017-07-06", *days]
        quotes = prices(len(sessions), 1)
        for label, target in [("exposed", {symbol: 1.0}), ("cash", {})]:
            folder = tmp_path / label
            fixture(folder, sessions, [symbol], lambda a, b: quotes[:, a:b],
                    [("normal", {0: target}, 1)], issues=issues)
            manifest = folder / "bindings.json"
            result = subprocess.run([binary.__wrapped__(), "inspect-stock-trend-batch", folder / "market.zip",
                                     manifest, file_reference(manifest)["sha256"]], capture_output=True)
            if target:
                assert result.returncode and error.encode() in result.stderr, result.stderr
            else:
                assert result.returncode == 0, result.stderr
    if effect in ("replace_source_rows_once", "no_holder_entitlement"):
        entry["known_at"] = days[0]
        with pytest.raises(ValueError, match="PIT"):
            apply()
        entry["known_at"] = "2017-07-03"
    entry["source_rows"][1]["row_index"] = 2
    with pytest.raises(ValueError, match="source rows"):
        apply()


def test_halt_overlay_and_world_projections(tmp_path, rules):
    from quant_research_signal_runtime.dynamic_stock_round import verified_packet
    from quant_research_signal_runtime.dynamic_stock_execution import ROW

    days = pd.bdate_range("2024-01-02", periods=50).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    stock_source(path, days)
    month = "market/202401.parquet"
    with ZipFile(path) as archive:
        frame = pd.read_parquet(BytesIO(archive.read(month)))
    symbol = "C.SH"
    mask = frame.entity_id.eq(symbol) & frame.trade_date.isin([d.replace("-", "") for d in days[18:21]])
    frame.loc[mask, ["open", "close", "pre_close", "vol", "amount"]] = np.nan
    frame.loc[mask, "eligible"] = False
    # One separate single-day halt followed by a stale frozen eligibility mask.
    other = "A.SZ"
    day20 = frame.entity_id.eq(other) & frame.trade_date.eq(days[20].replace("-", ""))
    resume = frame.entity_id.eq(other) & frame.trade_date.eq(days[21].replace("-", ""))
    frame.loc[day20, ["open", "close", "pre_close", "vol", "amount"]] = np.nan
    frame.loc[day20 | resume, "eligible"] = False
    frame.loc[resume, "median_amount20_cny"] = np.nan
    ref, _ = replace_members(path, {month: frame.to_parquet(index=False)})
    entry = dict(entity_id=symbol, start_date=days[18], end_date=days[19], known_at=days[18],
                 proven_full_session_halt=True, adjudication_status="resolved")
    daily = dict(entry, trade_date=days[20])
    pack = dict(schema="qr-stock-halt-adjudications-v1", source_sha256=ref["sha256"],
                halt_intervals=[entry], halt_adjudications=[daily, dict(daily, entity_id=other)])
    roles = dict(rules, passive=dict(signal="equal", slots=4, step=1, lookback=1))
    factors, grids, books = [], [], []
    with verified_packet(path, ref, halt_adjudications=pack) as packet:
        index = FractionalPassive([symbol])
        index.cash = 0
        index.units.at[symbol] = 1
        index.mark.at[symbol] = 11.0
        for day, panel in packet.days(["202401"], days[18], days[20]):
            index.session(day, panel, _opening_status(panel.suspend_state, day, packet.read, {}))
            assert index.nav == 11.0 and index.problem is None

        for world in ("normal", "u6", "u7"):
            output = tmp_path / (world + ".zip")
            theory, factor = {}, {}
            _, grid, projected = prepare_cohort(packet, ref, output, start=days[14], end=days[-1],
                                                roles=roles, face_values={}, world=world, theory=theory,
                                                factor_trace=factor)
            assert theory["passive"]["limitation"] is None
            factors.append(factor)
            with ZipFile(output) as archive:
                meta = json.loads(archive.read("metadata.json"))
                rows = np.frombuffer(archive.read("quotes/0.bin"), ROW).reshape(len(projected), -1)
            real = {i["ledger_id"]: code for i, code in zip(meta["instruments"], meta["codes"])}
            if world == "normal":
                base = real.copy()
            aliases = {code: base[i] for i, code in real.items()}
            grids.append({r: {days[14 + projected.index(d)]: {aliases[k]: w for k, w in weights.items()}
                              for d, weights in events.items()} for r, events in grid.items()})
            col = [aliases[c] for c in meta["codes"]].index(symbol)
            books.append(rows[:, col].tobytes())
            assert list(rows["halt_status"][4:7, col]) == [2, 2, 2]
            assert rows["adv20"][7, col] == 17 * 30000000 / 20
    assert grids[0] == grids[1] == grids[2] and factors[0] == factors[1] == factors[2]
    assert other in grids[0]["passive"][days[21]]
    assert books[0] == books[1] == books[2]
    entry["known_at"] = days[19]
    with pytest.raises(ValueError, match="PIT"), verified_packet(path, ref, halt_adjudications=pack):
        pass
    entry["known_at"] = entry["start_date"] = days[17]
    with pytest.raises(ValueError, match="conflicts with traded quote"), verified_packet(path, ref, halt_adjudications=pack) as packet:
        list(packet.days(["202401"], days[17], days[17]))


def test_inductive_prefix_exact_and_future_quote_counterexample(tmp_path, monkeypatch, rules):
    from quant_research_signal_runtime.dynamic_stock_round import verified_packet, _VerifiedPacket

    days = pd.bdate_range("2024-01-02", periods=36).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    ref = stock_source(path, days)
    kwargs = dict(start=days[20], end=days[-1], roles=dict(rules, full=dict(lookback=1, slots=4, step=1, signal="equal")), face_values={})

    def uncached_days(packet, months, first, last):
        for month in months:
            frame = pd.read_parquet(BytesIO(packet.read(f"market/{month}.parquet")))
            frame = frame.loc[frame.trade_date.between(first.replace("-", ""), last.replace("-", ""))]
            for date, group in frame.groupby("trade_date"):
                yield pd.Timestamp(date).date().isoformat(), group.set_index("entity_id")

    with verified_packet(path, ref) as packet:
        factors, trace = {}, {}
        with monkeypatch.context() as patch:
            patch.setattr(_VerifiedPacket, "days", uncached_days)
            baseline = prepare_cohort(packet, ref, tmp_path / "uncached.zip", cutoff_factors=factors,
                                      factor_trace=trace, **kwargs)
        verified_reads = []
        original_read = packet.read

        def counted_read(name):
            verified_reads.append(name)
            return original_read(name)

        monkeypatch.setattr(packet, "read", counted_read)
        cached_trace = {}
        got = prepare_cohort(packet, ref, tmp_path / "cached.zip", world="prefix",
                             physical_targets=baseline[1], expected_factors=factors, factor_trace=cached_trace,
                             **kwargs)
        assert got == baseline and trace == cached_trace
        assert (tmp_path / "uncached.zip").read_bytes() == (tmp_path / "cached.zip").read_bytes()

        packet.frames.clear()
        assert prepare_cohort(packet, ref, None, **kwargs)[1] == baseline[1]
        months = [name for name in verified_reads if name.startswith("market/")]
        assert len(months) == len(set(months)) == 2

        def leaked_days(packet, months, first, last):
            # Deliberately screen today's seats with tomorrow's close.
            stream = iter(uncached_days(packet, months, first, last))
            prev = next(stream, None)
            for current in stream:
                day, frame = prev
                if day == days[24]:
                    frame = frame.assign(eligible=frame.eligible & current[1].close.gt(0))
                yield day, frame
                prev = current
            if prev is not None:
                day, frame = prev
                yield day, frame.assign(eligible=False) if day == days[24] else frame

        monkeypatch.setattr(_VerifiedPacket, "days", leaked_days)
        leaked_factors = {}
        _, leaked, _ = prepare_cohort(packet, ref, None, cutoff_factors=leaked_factors, **kwargs)
        with pytest.raises(ValueError, match="Physical prefix targets differ: " + days[24]):
            prepare_cohort(packet, ref, None, physical_targets=leaked, expected_factors=leaked_factors,
                           world="prefix", **kwargs)
