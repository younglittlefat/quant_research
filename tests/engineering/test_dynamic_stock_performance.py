"""Stock pipeline regression cases P12-P16 on isolated engineering inputs."""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
import os
import subprocess
from zipfile import ZipFile

import numpy as np
import pandas as pd
import psutil
import pytest

from quant_research_signal_runtime import dynamic_stock_round as stock
from quant_research_signal_runtime import resource_governor as governor
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from test_dynamic_stock_engine import fixture, prices
from test_dynamic_stock_round import stock_source, replace_members, rules as rules


def worker_settings():
    from threadpoolctl import threadpool_info

    return (
        [os.environ[k] for k in governor.THREAD_VARS],
        psutil.Process().nice(),
        [p["num_threads"] for p in threadpool_info()],
    )


def test_p12_headroom(monkeypatch):
    monkeypatch.delenv("QR_BACKTEST_MAX_WORKERS", raising=False)
    idle = governor.HostResources(32 * governor.GIB, 20 * governor.GIB, 28, 38, 12)
    for host, workers, reason in [
        (idle, 4, "within_headroom"),
        (replace(idle, cpu_busy_pct=65), 2, "cpu_busy_throttled"),
        (replace(idle, cpu_busy_pct=80), 1, "high_cpu_busy"),
        (replace(idle, memory_load_pct=88), 1, "high_memory_load"),
        (replace(idle, avail_ram_bytes=5 * governor.GIB), 1, "ram_reserve_clamped"),
        (None, 1, "telemetry_unavailable_fallback_single"),
    ]:
        result = governor.decide_workers(host, 9, governor.GIB)
        assert (result["workers"], result["reason"]) == (workers, reason)
        if host:
            assert result["reserve_ram_bytes"] == 6 * governor.GIB
    with ProcessPoolExecutor(1, initializer=governor.background_worker) as pool:
        env, priority, threads = pool.submit(worker_settings).result()
    assert env == ["1"] * 4 and all(n == 1 for n in threads)
    if os.name == "nt":
        assert priority == psutil.BELOW_NORMAL_PRIORITY_CLASS


def test_p13_scans_and_pool_reuse(tmp_path, monkeypatch):
    days = pd.bdate_range("2024-01-02", periods=22).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    ref = stock_source(path, days)
    roles = {"full": dict(signal="equal", slots=4, step=1, lookback=1)}
    scans, builds = [], []
    verify, build = stock._verify_stream, np.lib.format.open_memmap

    def count_scan(*args):
        scans.append(1)
        return verify(*args)

    def count_map(name, *args, **kwargs):
        if kwargs.get("mode") == "w+":
            builds.append(name)
        return build(name, *args, **kwargs)

    monkeypatch.setattr(stock, "_verify_stream", count_scan)
    monkeypatch.setattr(np.lib.format, "open_memmap", count_map)
    with stock.packet_cache():
        for start in days[-4:-1]:
            for world in ("normal", "u6", "u7", "prefix"):
                stock.prepare_cohort(
                    path,
                    ref,
                    None,
                    start=start,
                    end=days[-1],
                    roles=roles,
                    face_values={},
                    boards=["main"],
                    world=world,
                )
        assert len(scans) == len(builds) == 1
        stat = path.stat()
        with path.open("r+b") as stream:
            b = stream.read(1)
            stream.seek(0)
            stream.write(bytes([b[0] ^ 1]))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        with pytest.raises(ValueError, match="digest differs"), stock.verified_packet(path, ref):
            pass
        assert len(scans) == 2


def run_world(path, ref, out, days, roles, world, **kwargs):
    theory, factor = {}, {}
    _, grid, calendar = stock.prepare_cohort(
        path,
        ref,
        out,
        start=days[20],
        end=days[-1],
        roles=roles,
        face_values={},
        world=world,
        theory=theory,
        factor_trace=factor,
        **kwargs,
    )
    return grid, calendar, theory, factor, file_reference(out)


def test_p14_month_windows_and_spawned_worlds(tmp_path):
    days = pd.bdate_range("2024-01-02", periods=56).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    ref = stock_source(path, days)
    from quant_research_signals import dynamic_stock_microstructure

    roles = {
        "full": dict(signal="equal", slots=4, step=2, lookback=1),
        "liquid": dict(signal="liquidity", slots=1, step=3, lookback=2),
        "quiet": dict(
            function=dynamic_stock_microstructure.__name__ + ".quiet_supply",
            source_sha256=file_reference(dynamic_stock_microstructure.__file__)["sha256"],
            slots=1,
            step=3,
            lookback=40,
        ),
    }
    with stock.verified_packet(path, ref) as packet:
        directory = {r["entity_id"]: r for r in packet.intervals}
        names = pd.Index(list(directory))
        listings, positions = stock.listing_positions(packet, directory, names)
        trailing = []
        for month in ("202401", "202402", "202403"):
            matrix, index = packet.rebuilt_month(month, names, 100, listings, positions, (False, None, 100))
            for day, frame in packet.days([month], days[0], days[-1]):
                f = frame.reindex(names)
                trailing.append(
                    (1000 * f.amount).where(f.listed).mask(f.suspend_state.eq("full_day"), 0).to_numpy()
                )
                history = np.asarray(trailing[-20:])
                median = pd.Series(np.median(history, axis=0), index=names)
                valid = (
                    f.listed
                    & f.ordinary_share
                    & f.vol.gt(0)
                    & f.close.gt(0)
                    & f.amount.gt(0)
                    & f.action_terms_known
                    & f.st_state.eq(0)
                    & f.suspend_state.isin(["no_event", "resumption"])
                    & (positions[day] - listings + 1 >= 100)
                    & (len(history) == 20)
                    & np.isfinite(history).all(0)
                    & ((history > 0).sum(0) >= 18)
                )
                eligible = valid & median.ge(max(20e6, median[valid].quantile(0.2)))
                np.testing.assert_array_equal(matrix[index[day]]["median"], median)
                np.testing.assert_array_equal(matrix[index[day]]["eligible"], eligible)
            del matrix
    worlds = ("normal", "prefix", "u6", "u7")
    n = governor.decide_workers(governor.sample_host(), 2, governor.GIB)["workers"]
    with ProcessPoolExecutor(n, initializer=governor.background_worker) as pool:
        futures = {
            w: pool.submit(
                run_world, path, ref, tmp_path / (w + ".zip"), days, roles, w, rebuild_membership=True
            )
            for w in worlds
        }
        # Golden results generated by the pre-change 71bb94c3 frozen runtime.
        # ZIP timestamps vary in the synthetic source. Compare its derived
        # metadata and quote bytes separately from the upstream packet reference.
        normal = "ec4e16e374a7bfb0264241719f097da6fe75d3d451970a501de8cf335b50e6bc"
        golden = dict(
            normal=normal,
            prefix=normal,
            u6="6d7856079d31ed711d138c3c19424508c2c4af586a593c1b86657eb207ed4ce5",
            u7="0cfe75a2acfadd60fb8b3ad71b28ff556d27ab3435c286e7736db9385f79b033",
        )
        for w in worlds:
            result = futures[w].result()
            assert result == run_world(
                path, ref, tmp_path / (w + "-serial.zip"), days, roles, w, rebuild_membership=True
            )
            with ZipFile(tmp_path / (w + ".zip")) as archive:
                metadata = json.loads(archive.read("metadata.json"))
                assert metadata.pop("source_ref") == ref
                shards = [
                    sha256(archive.read(k)).hexdigest()
                    for k in sorted(archive.namelist())
                    if k != "metadata.json"
                ]
            projection = json.dumps(
                [*result[:-1], metadata, shards], sort_keys=True, separators=(",", ":")
            ).encode()
            assert sha256(projection).hexdigest() == golden[w]


def test_p15_project_before_percentile_and_factor(tmp_path, rules):
    days = pd.bdate_range("2024-01-02", periods=37).strftime("%Y-%m-%d").tolist()
    roles = dict(
        rules,
        full=dict(signal="equal", slots=4, step=2, lookback=1),
        liquid=dict(signal="liquidity", slots=1, step=2, lookback=1),
    )
    published = []
    for clean in (False, True):
        path = tmp_path / f"source-{clean}.zip"
        stock_source(path, days)
        with ZipFile(path) as archive:
            directory = json.loads(archive.read("directory.json"))
            directory[2]["board"] = "chinext"
            excluded = {r["entity_id"] for r in directory if r["board"] != "main"}
            updates = {
                "directory.json": json.dumps(
                    [r for r in directory if not clean or r["entity_id"] not in excluded]
                ).encode()
            }
            for member in archive.namelist():
                if member.startswith("market/"):
                    frame = pd.read_parquet(BytesIO(archive.read(member)))
                    mask = frame.entity_id.isin(excluded)
                    if clean:
                        frame = frame.loc[~mask]
                    else:
                        frame.loc[mask, "amount"] *= 100
                        frame.loc[
                            mask & frame.trade_date.str[-1].isin(["1", "3", "5", "7", "9"]), "close"
                        ] *= 100
                    updates[member] = frame.to_parquet(index=False)
        ref, _ = replace_members(path, updates)
        target = tmp_path / f"market-{clean}.zip"
        published.append(run_world(path, ref, target, days, roles, "normal", boards=["main"])[:-1])
        with ZipFile(target) as archive:
            metadata = json.loads(archive.read("metadata.json"))
            assert not set(metadata["codes"]) & excluded
        from ops.backtest_service.dynamic_stock_orders import target_rows
        from quant_research_backtest_service.daily import daily_release
        from quant_research_signal_runtime.dynamic_stock_execution import account_binding

        grid, calendar = published[-1][:2]
        bindings = [
            account_binding(
                file_reference(target),
                "normal",
                target_rows(events),
                calendar[0],
                calendar[-1],
                roles[r]["slots"],
            )
            for r, events in grid.items()
        ]
        manifest = tmp_path / f"bindings-{clean}.json"
        manifest.write_text(json.dumps(bindings))
        native = json.loads(
            subprocess.check_output(
                [
                    daily_release() / "qr-backtest.exe",
                    "inspect-stock-trend-batch",
                    target,
                    manifest,
                    file_reference(manifest)["sha256"],
                ]
            )
        )
        assert any(book["orders"] for book in native["books"])
        for book in native["books"]:
            for table in ("targets", "orders", "positions"):
                assert all(row["ts_code"] not in excluded for row in book[table])
        assert all(
            not set(weights) & excluded for grid in published[-1][0].values() for weights in grid.values()
        )
    assert published[0] == published[1]
    assert stock.board_scope({}) == {}
    for invalid in (None, [], "main", ["star"], ["main", "main"]):
        with pytest.raises(ValueError, match="boards"):
            stock.board_scope({"boards": invalid})


def test_p16_native_two_cash_formations_and_locked_residual(tmp_path, rules):
    from ops.backtest_service.dynamic_stock_orders import target_rows
    from quant_research_backtest_service.daily import daily_release
    from quant_research_signal_runtime.dynamic_stock_execution import account_binding
    from test_dynamic_stock_engine import source_fixture

    days = pd.bdate_range("2024-01-02", periods=6).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "source.zip"
    source_fixture(path, days, ["A", "B"])
    # Gate uses an anonymous close-time feature. Two consecutive OFF days
    # exercise changes_only in the producer before testing the native account.
    signal_file = tmp_path / "engineering_stock_fixture.py"
    with signal_file.open("a") as stream:
        stream.write(
            "\ndef cash_gate(price,eligible):\n"
            "    return list(eligible[eligible].index) if price.iloc[-1].max()>9 else []\n"
        )
    with ZipFile(path) as archive:
        frame = pd.read_parquet(BytesIO(archive.read("market/202401.parquet")))
    for i in (2, 3):
        frame.loc[frame.trade_date.eq(days[i].replace("-", "")), "close"] = 8.0
    source_ref, _ = replace_members(path, {"market/202401.parquet": frame.to_parquet(index=False)})
    role = dict(
        function="quant_research_signals.engineering_stock_fixture.cash_gate",
        source_sha256=file_reference(signal_file)["sha256"],
        changes_only=True,
        slots=2,
        lookback=1,
        step=1,
    )
    _, grids, _ = stock.prepare_cohort(
        path, source_ref, None, start=days[0], end=days[-1], roles={"gate": role}, face_values={}
    )
    assert list(grids["gate"]) == [days[1], days[2], days[4]]
    targets = target_rows(grids["gate"])
    assert [r["target_weight"] for r in targets if r["formation_date"] == days[2]] == [0.0, 0.0]
    quotes = prices(6, 2)
    for field in ("open", "low", "high", "close"):
        quotes[field][3, 0] = quotes["down_limit"][3, 0]
    ref = fixture(tmp_path, days, ["A", "B"], lambda a, b: quotes[:, a:b], [])
    manifest = tmp_path / "bindings.json"
    manifest.write_text(json.dumps([account_binding(ref, "normal", targets, days[0], days[-1], 2)]))
    binary = daily_release() / "qr-backtest.exe"
    assert (
        file_reference(binary)["sha256"]
        == json.loads((binary.parent / "installation.json").read_bytes())["build_sha256"]
    )
    result = json.loads(
        subprocess.check_output(
            [
                binary,
                "inspect-stock-trend-batch",
                tmp_path / "market.zip",
                manifest,
                file_reference(manifest)["sha256"],
            ]
        )
    )
    (book,) = result["books"]
    orders = {(r["trade_date"], r["ts_code"]): r for r in book["orders"]}
    buy = orders[days[2], "A"]["fill_quantity"]
    locked = orders[days[3], "A"]
    assert buy > 0 and (locked["requested_quantity"], locked["fill_quantity"], locked["status"]) == (
        -buy,
        0,
        "stock_price_limit",
    )
    assert not any(d == days[4] for d, s in orders)
    assert orders[days[5], "B"]["fill_quantity"] > 0
    for i in (3, 4):
        assert (
            next(r for r in book["positions"] if r["trade_date"] == days[i] and r["ts_code"] == "A")[
                "position_after"
            ]
            == buy
        )
    for row in book["daily_equity"]:
        assert row["nav_cny"] == row["cash_cny"] + row["market_value_cny"]


def test_p14_strict_panel_median_bits():
    rng = np.random.default_rng(42)
    for length in (1, 5, 20, 35):
        values = rng.normal(size=(length, 42))
        values[0, 0] = np.nan
        values[:, 1] = -0.0
        values[:, 2] = np.inf
        values[:, 3] = -np.inf
        values[::2, 4] = 0.0
        values[1::2, 4] = -0.0
        plain = pd.DataFrame(values)
        fast = stock._FloatSignalPanel(values)
        for panel in (fast, fast.iloc[::-1], fast.where(fast.gt(-1))):
            expected = pd.DataFrame(panel).median(skipna=False)
            actual = panel.median(skipna=False)
            np.testing.assert_array_equal(actual.to_numpy().view("u8"), expected.to_numpy().view("u8"))
