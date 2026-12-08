"""Directional stock fills, anonymous mixed lots, statutory costs and shared market P11."""

import json
import os
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_stock_execution import ROW, account_binding, pack_market

ROOT = Path(__file__).resolve().parents[2]
CASE = "worker_orders::tests::stock_trend_fixture_replay_audit"


def fixture(
    root, days, codes, shard, grids, *, ids=None, actions=(), delisted=None, issues=(), unlimited=None
):
    root.mkdir(parents=True, exist_ok=True)
    ids = list(range(len(codes))) if ids is None else ids
    instruments = [
        dict(
            ledger_id=i,
            exchange="SSE" if i % 2 == 0 else "SZSE",
            face_value=1.0,
            board_lot_rule="star" if i == 2 else "main",
        )
        for i in ids
    ]
    ref = pack_market(
        root / "market.zip",
        sessions=days,
        codes=codes,
        instruments=instruments,
        read_shard=shard,
        actions=actions,
        delisted=delisted,
        action_issues=issues,
        unlimited_evidence=unlimited,
        source_ref={"sha256": "c" * 64, "bytes": 1},
    )
    bindings = [
        account_binding(
            ref,
            scenario,
            [
                dict(formation_date=days[d], ts_code=code, target_weight=w)
                for d, weights in grid.items()
                for code, w in weights.items()
            ],
            days[0],
            days[-1],
            slots,
        )
        for scenario, grid, slots in grids
    ]
    (root / "bindings.json").write_text(json.dumps(bindings))
    return ref


def run(root, workers):
    result = subprocess.run(
        [
            str(ROOT / "ops/backtest_service/cargo.cmd"),
            "test",
            "--offline",
            "--locked",
            "--manifest-path",
            "rust/backtest-service/Cargo.toml",
            "--bin",
            "qr-backtest",
            CASE,
            "--",
            "--exact",
            "--nocapture",
        ],
        cwd=ROOT,
        env=dict(os.environ, QR_STOCK_ENGINE_FIXTURE=str(root), QR_BACKTEST_MAX_WORKERS=str(workers)),
        capture_output=True,
        text=True,
        errors="replace",
    )
    assert result.returncode == 0, (result.stdout + result.stderr)[-4500:]
    return json.loads((root / str(workers) / "metrics.json").read_text())


def prices(days, count, value=10.0):
    rows = np.zeros((days, count), dtype=ROW)
    for name in ("open", "close", "pre_close", "high", "low"):
        rows[name] = value
    rows["adv20"] = 1e9
    rows["volume"] = 10000.0
    rows["up_limit"] = value * 1.2
    rows["down_limit"] = value * 0.8
    rows["limit_status"] = 1
    return rows


def table(root, name, account=0, workers=1):
    return pd.read_parquet(root / str(workers) / f"account-{account}" / (name + ".parquet"))


@pytest.mark.parametrize("offset", [0.0, 0.001])
def test_directional_limits_and_missing_evidence(tmp_path, offset):
    days = pd.bdate_range("2023-08-23", periods=5).strftime("%Y-%m-%d").tolist()
    names = list("ABCDEFG")
    q = prices(5, 7)
    q["open"][2, :5] = [12.0 + offset, 8.0 - offset, 12.0 + offset, 8.0 - offset, 11.99]
    q["limit_status"][2, 5:] = [0, 2]
    q["up_limit"][2, 5:] = q["down_limit"][2, 5:] = np.nan
    q["up_limit"][2, 6], q["down_limit"][2, 6] = (
        100000.0,
        0.01,
    )  # raw vendor placeholders on a proven exempt day
    grid = {0: dict(A=0.12, B=0.12), 1: dict(C=0.12, D=0.12, E=0.12, F=0.12, G=0.12)}
    fixture(
        tmp_path,
        days,
        names,
        lambda a, b: q[:, a:b],
        [("normal", grid, 7)],
        unlimited={"G": {days[2]: "fixture exchange notice"}},
    )
    run(tmp_path, 1)
    orders = table(tmp_path, "orders")
    rows = orders.loc[orders.trade_date == days[2]].set_index("ts_code")
    assert rows.loc["A", "fill_quantity"] < 0 and rows.loc["D", "fill_quantity"] > 0
    assert rows.loc["B", "status"] == rows.loc["C", "status"] == "stock_price_limit"
    assert rows.loc["E", "status"] == "slippage_stock_price_limit"
    assert rows.loc["F", "status"] == "missing_native_limit" and rows.loc["G", "fill_quantity"] > 0
    pos = table(tmp_path, "positions")
    assert len(pos.loc[(pos.trade_date == days[2]) & (pos.ts_code == "B")]) == 1


@pytest.mark.parametrize("status", [0, 1])
def test_limit_up_carry_cannot_reopen_unfilled_seat(tmp_path, status):
    days = ["2024-01-02", "2024-01-03", "2024-01-04"]
    q = prices(3, 2)
    q["close"][1, 0] = q["open"][1, 0] = q["high"][1, 0] = 12.
    q["pre_close"][2, 0] = 12.
    q["limit_status"][1, 0] = status
    grid = {0: {"A": 0.2}, 1: {"A": 0.2, "B": 0.2}}
    fixture(tmp_path, days, ["A", "B"], lambda a, b: q[:, a:b], [("normal", grid, 2)])
    run(tmp_path, 1)
    orders = table(tmp_path, "orders")
    a = orders.loc[orders.ts_code.eq("A")]
    assert a.requested_quantity.tolist()[0] > 0
    assert a.requested_quantity.tolist()[1] == 0 and a.fill_quantity.eq(0).all()
    assert orders.loc[orders.ts_code.eq("B"), "fill_quantity"].item() > 0


def test_anonymous_mixed_lot_and_empty_seat(tmp_path):
    days = pd.bdate_range("2024-01-02", periods=4).strftime("%Y-%m-%d").tolist()
    q = prices(4, 5)
    q["open"][1] = [11.8, 11.7, 11.6, 300, 10]
    q["pre_close"][:, 3] = q["close"][:, 3] = 300.0
    q["up_limit"][:, 3] = 350.0
    q["down_limit"][:, 3] = 250.0
    results = []
    for key, names, ids in [
        ("original", ["Z", "Y", "X", "W", "V"], list(range(5))),
        ("renamed", ["S", "R", "Q", "P", "O"], list(reversed(range(5)))),
    ]:
        root = tmp_path / key
        labels = dict(zip(ids, names))
        grids = [
            ("normal", {0: {labels[i]: w for i, w in enumerate([0.35, 0.33, 0.32])}}, 3),
            ("normal", {0: {labels[i]: 0.25 for i in range(4)}}, 4),
        ]
        fixture(root, days, names, lambda a, b: q[:, ids[a:b]], grids, ids=ids)
        run(root, 1)
        order = table(root, "orders").set_index("ts_code")
        assert (order.fill_quantity > 0).all() and (order.fill_quantity < order.requested_quantity).all()
        assert (
            order.loc[labels[2], "fill_quantity"] >= 200 and order.loc[labels[2], "fill_quantity"] % 100 != 0
        )
        assert [int(order.at[labels[i], "fill_quantity"]) for i in (0, 1, 2)] == [2900, 2800, 2812]
        expensive = table(root, "orders", 1).set_index("ts_code")
        assert expensive.loc[labels[3], "requested_quantity"] == 0 and labels[4] not in expensive.index
        inverse = {s: i for i, s in labels.items()}
        frames = []
        for name in ("orders", "targets", "positions", "accounting", "daily_equity"):
            frame = table(root, name)
            if "ts_code" in frame:
                frame.ts_code = frame.ts_code.map(inverse)
            if "target_id" in frame:
                frame.target_id = frame.target_id.map(
                    lambda t: t.split(":")[0] + ":" + str(inverse[t.split(":")[1]])
                )
            frames.append(frame)
        results.append(frames)
    for left, right in zip(*results):
        pd.testing.assert_frame_equal(left, right, check_exact=True)


@pytest.mark.parametrize("first_date", ["2015-07-28", "2022-04-26", "2023-08-23"])
def test_historical_fee_boundaries(tmp_path, first_date):
    days = pd.bdate_range(first_date, periods=9).strftime("%Y-%m-%d").tolist()
    q = prices(len(days), 2)
    grid = {i: {"A": 0.4, "B": 0.4} if i % 2 == 0 else {"A": 0.0, "B": 0.0} for i in range(len(days) - 1)}
    fixture(tmp_path, days, ["A", "B"], lambda a, b: q[:, a:b], [(s, grid, 2) for s in ("normal", "cost")])
    run(tmp_path, 1)
    for account, bps in enumerate((25, 50)):
        rows = table(tmp_path, "orders", account)
        for r in rows[rows.fill_quantity != 0].itertuples():
            n = abs(r.fill_quantity)
            day = str(pd.Timestamp(r.trade_date).date())
            value = n * 10 * (1 + (1 if r.fill_quantity > 0 else -1) * bps / 10000)
            transfer = (
                (n * 0.0003 if r.ts_code == "A" else value * 0.0000255)
                if day < "2015-08-01"
                else (value * (0.00002 if day < "2022-04-29" else 0.00001))
            )
            stamp = value * (0.001 if day < "2023-08-28" else 0.0005) if r.fill_quantity < 0 else 0.0
            assert r.fee_cny == pytest.approx(max(value * 0.001, 5) + stamp + transfer, abs=1e-9)


def test_corporate_postings_lock_and_delisting(tmp_path):
    days = pd.bdate_range("2024-02-01", periods=9).strftime("%Y-%m-%d").tolist()
    q = prices(9, 2)
    action = dict(
        event_id="A-div",
        ts_code="A",
        record_date=days[2],
        ex_date=days[3],
        pay_date=days[5],
        pay_session=days[5],
        share_available_date=days[6],
        cash_per_share=0.3,
        share_ratio=0.1,
        taxable_bonus_per_share=0,
        source_ref="exchange notice",
    )
    issue = dict(
        event_id="B-exit",
        ts_code="B",
        ex_date=days[5],
        exposure_basis="ownership_at_delisting",
        error="unknown_delisting_proceeds",
        source_ref="delisting notice",
    )
    grid = {0: {"A": 0.4, "B": 0.4}, 2: {"A": 0.0, "B": 0.4}, 5: {"A": 0.0, "B": 0.0}}
    fixture(
        tmp_path,
        days,
        ["A", "B"],
        lambda a, b: q[:, a:b],
        [("normal", grid, 2)],
        actions=[action],
        delisted={"B": days[5]},
        issues=[issue],
    )
    run(tmp_path, 1)
    eq = table(tmp_path, "daily_equity").set_index("trade_date")
    assert eq.loc[days[3], "receivable_cny"] > 0 and eq.loc[days[5], "receivable_cny"] == 0
    pos = table(tmp_path, "positions").set_index(["trade_date", "ts_code"])
    assert pos.loc[(pd.Timestamp(days[3]), "A"), "position_after"] > 0
    assert pos.loc[(pd.Timestamp(days[6]), "A"), "position_after"] == 0
    assert pos.loc[(pd.Timestamp(days[6]), "B"), "position_after"] > 0
    assert eq.loc[days[6], "market_value_cny"] == 0
    assert table(tmp_path, "corporate_action_issues")["affects_positions"].any()
    from quant_research_signal_runtime.dynamic_etf_round import account_results

    books = [dict(name=f.name) for f in (tmp_path / "1" / "account-0").glob("*.parquet")]
    summary = account_results(
        dict(accounts=[dict(role="fixture", scenario="normal", tables=books)]),
        table_reader=lambda row, name: table(tmp_path, name),
    )
    wealth = summary["fixture", "normal"][0]["C9"]["wealth"]
    assert wealth["taxes"] == 234.0 and wealth["direct_stock_dividend"] == 1170.0


@pytest.mark.parametrize("symbol,ledger_id,weight,record,ratio,delivered", [
    ("300601.SZ", 1, 0.0105, 100, 0.4974568, 49),
    ("688766.SH", 2, 0.02025, 201, 0.4, 80),
])
def test_trend_fractional_bonus_ledger(tmp_path, symbol, ledger_id, weight, record, ratio, delivered):
    days = pd.bdate_range("2024-02-01", periods=5).strftime("%Y-%m-%d").tolist()
    q = prices(len(days), 1)
    event = dict(event_id="bonus", ts_code=symbol, record_date=days[2], ex_date=days[3],
                 pay_date=days[4], pay_session=days[4], share_available_date=days[4],
                 cash_per_share=0, share_ratio=ratio, taxable_bonus_per_share=0,
                 source_ref="fixture exchange notice")
    fixture(tmp_path, days, [symbol], lambda a, b: q[:, a:b],
            [("normal", {0: {symbol: weight}}, 1)], ids=[ledger_id], actions=[event])
    run(tmp_path, 1)
    actions = table(tmp_path, "corporate_actions")
    row, = actions[actions.phase == "ex_entitlement"].itertuples()
    assert (row.entitled_quantity, row.shares) == (record, delivered)
    assert row.fractional_share_lower_bound_loss == record * ratio - delivered


def test_stock_shared_market_p11(tmp_path):
    days = pd.bdate_range("2023-01-02", periods=250).strftime("%Y-%m-%d").tolist()
    names = [f"S{i:05d}" for i in range(5000)]

    def shard(first, end):
        level = 8 + np.arange(first, end) * 0.013 + np.arange(250)[:, None] * 0.003
        return prices(250, end - first, level)

    grids = [
        (
            scenario,
            {
                d: {names[(d * 17 + r * 3 + k * 1200) % 5000]: 0.25 for k in range(4)}
                for d in range(0, 248, 13)
            },
            4,
        )
        for r in range(5)
        for scenario in ("normal", "cost", "delay")
    ]
    ref = fixture(tmp_path, days, names, shard, grids)
    one = run(tmp_path, 1)
    many = run(tmp_path, 4)
    assert one["market_reads"] == many["market_reads"] == 1 and one["accounts"] == 15
    assert 0 < one["peak_working_set_bytes"] < 2**30 and 0 < many["peak_working_set_bytes"] < 2**30
    assert sum(map(len, one["tables"])) == 120 and one["tables"] == many["tables"]
    for i, refs in enumerate(one["tables"]):
        for name in refs:
            pd.testing.assert_frame_equal(
                table(tmp_path, name, i), table(tmp_path, name, i, 4), check_exact=True
            )
    print(
        json.dumps(
            {
                "market": ref,
                "single": {k: v for k, v in one.items() if k != "tables"},
                "multi": {k: v for k, v in many.items() if k != "tables"},
            }
        )
    )


def test_implemented_notices_respect_alias_and_announcement_dates():
    from quant_research_signal_runtime.dynamic_stock_round import _actions

    days = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]
    old = dict(
        entity_id="issuer",
        source_code="OLD",
        known_at="20240102",
        record_date="20240103",
        ex_date="20240104",
        pay_date="20240105",
        cash_div_tax=0.25,
        stk_bo_rate=0.0,
        stk_co_rate=0.0,
        stk_div=0.0,
        div_listdate=None,
        overlapping_implementation=False,
        source_ref="original",
    )
    later_ticker = dict(old, source_code="NEW", source_ref="backfill", cash_div_tax=0.50)
    unannounced = dict(old, known_at="20250102", record_date=None, ex_date=None)

    def decode(rows):
        return _actions(pd.DataFrame(rows), ["issuer"], days, {}, {"OLD": "20000101", "NEW": "20250101"})

    actions, issues = decode([later_ticker, old, unannounced])
    assert not issues and len(actions) == 1 and actions[0]["source_ref"] == "original"
    assert actions[0]["cash_per_share"] == 0.25
    actions, issues = decode([dict(old, overlapping_implementation=True)])
    assert not actions and len(issues) == 1


def source_fixture(path, dates, symbols):
    from hashlib import sha256
    from zipfile import ZipFile
    from quant_research_backtest_service.protocol import canonical_bytes
    from quant_research_signal_runtime.dynamic_stock_execution import file_reference

    inventory = {}
    with ZipFile(path, "w") as archive:

        def put(name, raw):
            archive.writestr(name, raw)
            inventory[name] = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())

        put("metadata.json", canonical_bytes({"schema": "qr-stock-source-v1"}))
        put(
            "directory.json",
            canonical_bytes(
                [
                    dict(
                        entity_id=s,
                        ticker=s,
                        identity_state="reconciled",
                        board="main",
                        lot_min=100,
                        lot_step=100,
                        delisting_exclusive=None,
                    )
                    for s in symbols
                ]
            ),
        )
        rows = []
        for i, d in enumerate(dates):
            for j, s in enumerate(symbols):
                px = 10 + i * (j + 1) * 0.01
                rows.append(
                    dict(
                        trade_date=d.replace("-", ""),
                        entity_id=s,
                        open=px,
                        close=px,
                        high=px,
                        low=px,
                        pre_close=px - (j + 1) * 0.01,
                        up_limit=px * 1.1,
                        down_limit=px * 0.9,
                        limit_state="native",
                        listed=True,
                        eligible=True,
                        adj_factor=1.0,
                        vol=100000.0,
                        amount=300000.0 + j * 1000,
                        median_amount20_cny=3e7 + j * 1000,
                        suspend_state="no_event",
                    )
                )
        frame = pd.DataFrame(rows)
        for month, group in frame.groupby(frame.trade_date.str[:6]):
            put("market/" + month + ".parquet", group.to_parquet(index=False))
        put(
            "pool_width.parquet",
            pd.DataFrame({"trade_date": [d.replace("-", "") for d in dates]}).to_parquet(index=False),
        )
        put("implemented_dividends.parquet", pd.DataFrame().to_parquet(index=False))
        archive.writestr("member_hashes.json", canonical_bytes(inventory))
    return file_reference(path)


def test_stock_source_prefix_blindness_and_formed_admission(tmp_path):
    check_formed_admission(tmp_path)


def check_formed_admission(tmp_path, registered=None):
    from zipfile import ZipFile
    from hashlib import sha256
    from quant_research_backtest_service.protocol import canonical_bytes
    from quant_research_signal_runtime.dynamic_stock_execution import file_reference
    from quant_research_signal_runtime.dynamic_stock_round import prepare_cohort
    from ops.backtest_service.dynamic_stock_orders import form_stock_study, program_identity
    from ops.backtest_service.admit_research_orders import publish_spec
    from test_dynamic_etf_performance_regressions import binary

    exe = binary.__wrapped__()
    days = pd.bdate_range("2024-01-02", periods=45).strftime("%Y-%m-%d").tolist()
    symbols = ["Z.SZ", "Y.SZ", "X.SH"]
    groups = dict(candidate_roles=["candidate"], control_roles=["control"], base_roles=["passive"])
    roles = {
        r: dict(signal=s, slots=n, lookback=4, step=3)
        for r, s, n in [("candidate", "momentum", 1), ("control", "liquidity", 2), ("passive", "equal", 4)]
    }
    roles.update(registered or {})
    packet = tmp_path / "source.zip"
    packet_ref = source_fixture(packet, days, symbols)

    def form(path, ref, start, end, workers):
        return prepare_cohort(
            path, ref, None, start=start, end=end, roles=roles, face_values={}, workers=workers
        )[1]

    dates = days[22:]
    grids = form(packet, packet_ref, dates[0], dates[-1], 2)
    shorter = tmp_path / "prefix.zip"
    short_ref = source_fixture(shorter, days[:-5], symbols)
    prefix = form(shorter, short_ref, dates[0], days[-6], 1)
    assert all({d: w for d, w in grid.items() if d < days[-6]} == prefix[r] for r, grid in grids.items())
    shifted = pd.bdate_range("2025-02-03", periods=45).strftime("%Y-%m-%d").tolist()
    renamed = ["A.SH", "B.SZ", "C.SZ"]
    blind = tmp_path / "blind.zip"
    blind_ref = source_fixture(blind, shifted, renamed)
    other = form(blind, blind_ref, shifted[22], shifted[-1], 1)
    for r, grid in grids.items():
        for d, weights in grid.items():
            assert {renamed[symbols.index(s)]: w for s, w in weights.items()} == other[r][
                shifted[days.index(d)]
            ]
    archive = tmp_path / "archive"
    objroot = archive / "quant_research" / "objects" / "sha256"

    def object_path(ref):
        sha = ref["sha256"]
        return objroot / sha[:2] / sha[2:4] / sha

    def put(raw):
        ref = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
        p = object_path(ref)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        return ref

    def pin(v):
        return put(canonical_bytes(v))

    put(packet.read_bytes())

    class Store:
        def stage_object(self, path, digest):
            r = put(path.read_bytes())
            assert r["sha256"] == digest
            return dict(sha256=digest, byte_size=r["bytes"])

        def register_objects(self, rows):
            assert rows

        def resolve_many(self, sizes, expected_sizes):
            assert sizes == expected_sizes and all(
                object_path({"sha256": k}).stat().st_size == v for k, v in sizes.items()
            )

    matrix = [
        dict(role=r, cohort="engineering", scenario=s) for r in roles for s in ("normal", "cost", "delay")
    ]

    def local(ref):
        return dict(path=str(object_path(ref)), sha256=ref["sha256"])

    formula = "| **candidate**，engineering momentum |" if registered else "|candidate | engineering momentum |"
    proposal = local(put(formula.encode()))
    supplements = {}
    if registered:
        with ZipFile(packet) as source_zip:
            member = "implemented_dividends.parquet"
            digest = sha256(source_zip.read(member)).hexdigest()
        supplements = dict(
            action_adjudications_ref=pin(dict(schema="qr-stock-action-adjudications-v1",
                source_sha256=packet_ref["sha256"], source_member=member, source_member_sha256=digest,
                action_adjudications=[])),
            halt_adjudications_ref=pin(dict(schema="qr-stock-halt-adjudications-v1",
                source_sha256=packet_ref["sha256"], halt_intervals=[])),
        )
    protocol = pin(
        dict(
            task_id="engineering-stock",
            round_number=1,
            source_sha256=packet_ref["sha256"],
            contracts=[proposal], roles=roles, controls={"candidate":["control"]},
            signals={"candidate": {"formula": formula}},
            packet=packet_ref, periods={"engineering":[dates[0],dates[-1]]}, face_values={}, **supplements,
            **groups,
        )
    )
    strategy = dict(
        schema="dynamic_stock_formed_trend_v1",
        roles=roles,
        program=program_identity(),
        protocol_ref=protocol,
        controls={"candidate": ["control"]},
        **groups,
    )
    market = pin(dict(start=dates[0], end=dates[-1], packet=packet_ref, sessions=dates, face_values={}, **supplements))
    contract = "trend_stock_round_v1"
    source = dict(
        schema=contract,
        runtime_ref=market,
        definition_ref=pin(strategy),
        initial_cash=100000,
        cohort="engineering",
        opening_clock="pre_open_v2",
        opening_policy=contract,
        cost_policy=contract,
    )
    study = dict(
        schema="qr-formed-research-study-v1",
        formation_contract=contract,
        lane="trend_following",
        task_id="engineering-stock",
        accounts=matrix,
        matrix_ref=pin(matrix),
        strategy_ref=pin(strategy),
        market_ref=market,
        **groups,
        formation_ref=pin(dict(targets=pin(grids))),
        source_execution=source,
    )
    frozen = object_path(pin(study))
    output = tmp_path / "formation"
    files = {frozen}
    result, proof, cutoff, rows = form_stock_study(
        study, strategy, matrix, frozen, object_path, files, Store(), output, exe, None
    )
    assert all(object_path(ref) in files for ref in supplements.values())
    if registered:
        altered = json.loads(object_path(market).read_bytes())
        altered.pop("halt_adjudications_ref")
        other_ref = pin(altered)
        bad = dict(study, market_ref=other_ref, source_execution=dict(source, runtime_ref=other_ref))
        with pytest.raises(Exception, match="stock_supplement_protocol_differs"):
            form_stock_study(bad, strategy, matrix, object_path(pin(bad)), object_path, set(),
                             Store(), tmp_path / "bad-supplement", exe, None)

    release = tmp_path / "release"
    release.mkdir()
    (release / "installation.json").write_bytes(
        canonical_bytes(dict(environment="engineering", archive_root=str(archive)))
    )
    admission = dict(
        schema="qr-research-order-admission-v2",
        trial_id="synthetic-stock",
        principal="research",
        build_sha256=file_reference(exe)["sha256"],
        formation_ref=proof,
        clock=dict(information_cutoff=cutoff, timezone="Asia/Shanghai", execution_phase="open"),
        **{
            k: result[k]
            for k in (
                "formation_contract",
                "lane",
                "task_id",
                "accounts",
                "strategy_ref",
                "market_ref",
                "source_execution",
            )
        },
    )
    publish_spec(release, output, admission, rows)
    plan = dict(
        schema="qr-backtest-plan-v1",
        trial_id=admission["trial_id"],
        task_id=study["task_id"],
        lane="trend_following",
        runner="historical",
        principals=["research"],
        disclosure="owner",
        definition_sha256="a" * 64,
        plan_revision="b" * 64,
        build_sha256=admission["build_sha256"],
        accounts=matrix,
        execution=dict(
            schema="qr-cash-orders-v1",
            accounts=result["accounts"],
            formation_contract=contract,
            admission_ref=pin(admission),
            source_execution=source,
        ),
    )
    (tmp_path / "plan.json").write_bytes(canonical_bytes(plan))
    report = run(tmp_path, 1)
    assert len(report["accounts"]) == 9 and report["evaluation"]["qualification"]["formation_authenticated"]
    from quant_research.continuity.formed_service_delivery import comparison_spec
    from quant_research.core.experiment import canonical_hash

    index = local(pin({"engineering": pin(study)}))
    period = local(pin(dict(strategy_ids=["candidate"], data_admission_refs=[local(protocol), index])))
    experiment = dict(
        item_id="candidate",
        lane=study["lane"],
        round_number=1,
        sources=packet_ref["sha256"],
        formula=formula,
        mechanism="engineering momentum",
    )
    mandate = dict(sha256="d" * 64, mandate=dict(lane=study["lane"], execution=dict(initial_cash=100000)))
    campaign = dict(
        task_id=study["task_id"],
        lane=study["lane"],
        round_number=1,
        cohort="engineering",
        proposal_ref=proposal,
        protocol_ref=local(protocol),
        study_index_ref=index,
        period_plan_ref=period,
        study_ref=local(pin(study)),
        formation_ref=local(study["formation_ref"]),
        market_ref=local(market),
        strategy_ref=local(pin(strategy)),
        experiments=[experiment],
        mandate_version=0,
        mandate_sha256=mandate["sha256"],
    )
    workload = dict(
        item_id=experiment["item_id"],
        plan_id=canonical_hash(campaign),
        service_plan_ref=local(pin(plan)),
        result_path=str(tmp_path / "result.json"),
    )
    comparison = comparison_spec(
        dict(versions=[mandate]), local(pin(campaign)), local(pin(workload)), tmp_path / "1", tmp_path
    )
    assert len(comparison["accounts"]) == 9 and len(comparison["pairs"]) == 6
    assert len(comparison["required_tables"]) == 8 and "tax_ledger" in comparison["required_tables"]
    changed = dict(grids)
    changed["candidate"] = {}
    bad = dict(study, formation_ref=pin(dict(targets=pin(changed))))
    with pytest.raises(Exception, match="stock_formed_targets_differ"):
        form_stock_study(
            bad,
            strategy,
            matrix,
            object_path(pin(bad)),
            object_path,
            set(),
            Store(),
            tmp_path / "bad",
            exe,
            None,
        )

    if registered:
        from inspect import getfile
        from quant_research_signal_runtime.dynamic_stock_round import stock_functions
        file = Path(getfile(stock_functions(roles)["candidate"]))
        file.write_bytes(file.read_bytes() + b"\n# changed")
        with pytest.raises(ValueError, match="frozen signal source differs"):
            form_stock_study(study,strategy,matrix,frozen,object_path,set(),Store(),tmp_path/"bad-source",exe,None)
