"""Daily formation cutoff, evidence parity and provider-failure regressions."""
from pathlib import Path
from types import SimpleNamespace
import os

import numpy as np
import pandas as pd
import pytest

from quant_research_signals.live import aer228, banks, fire, t43, top1
from quant_research_signals.fire_deployed import BANK_CODES
from test_aer_deployed import _inputs

IDENTITY = {"signal_module_sha256": "fixture", "quant_research_commit": "fixture"}


def test_top1_prefix_and_future_perturbation():
    prices, macros = _inputs()
    day = "2022-07-01"
    def run(daily, other):
        return top1.generate(day, daily=daily, identity=IDENTITY, **other)
    expected = run({k: f.loc[f.trade_date <= day] for k, f in prices.items()},
                   {k: f.loc[f.trade_date <= day] for k, f in macros.items()})
    assert expected == run(prices, macros)
    for frame in [*prices.values(), *macros.values()]:
        frame.loc[frame.trade_date > day, frame.columns != "trade_date"] = -999
    assert run(prices, macros) == expected


def test_label_must_end_before_score_formation_and_synthetic_endpoint():
    dates = pd.bdate_range("2019-10-01", "2020-02-07")
    frame = pd.DataFrame({"trade_date": dates, "year": dates.year, "x": np.arange(len(dates)),
                          "future": np.sin(np.arange(len(dates)))})
    spec = SimpleNamespace(feature_columns=("x",), target_column="future", min_train_rows=10, ridge_lambda=1.)
    day = pd.Timestamp("2020-01-16")
    def score(data, asof, terminal):
        predictions, _ = top1.predictions(data, spec, dates, asof, terminal)
        return predictions.set_index("trade_date").at[day, "model_score"]
    expected = score(frame, day, day + pd.Timedelta(days=1))
    maturity = frame.trade_date.shift(-21)
    for cutoff, terminal in [(day, dates[-1]), (dates[-1], day)]:
        altered = frame.copy()
        altered.loc[maturity >= day, "future"] = 1e9
        assert score(altered, cutoff, terminal) == expected
    altered.loc[maturity == dates[dates.get_loc(day)-1], "future"] = 1e9
    assert score(altered, day, dates[-1]) != expected


@pytest.fixture(scope="module")
def archived_top1_sources():
    import hashlib
    import io
    import json
    from quant_research_signal_runtime import aer_deployed as source
    from quant_research.adapters.central import CentralStore

    if os.environ.get("QR_LIVE_DEPLOYMENT_REPLAY") != "1":
        pytest.skip("set QR_LIVE_DEPLOYMENT_REPLAY=1 for NAS-backed deployment regressions")
    archive = Path("//FNOS/quant/backtesting_archive")
    store = CentralStore(archive_root=archive)
    def read(ref):
        digest = ref["sha256"]
        tail = Path("quant_research/objects/sha256") / digest[:2] / digest[2:4] / digest
        candidates = (Path(ref.get("path", "")), archive/tail, archive/"quant_research/research/four-lane-rust"/tail)
        path = next((p for p in candidates if p.is_file()), None) or store.resolve(digest)
        data = Path(path).read_bytes()
        assert len(data) == ref["bytes"] and hashlib.sha256(data).hexdigest() == digest
        return data
    root = Path(__file__).resolve().parents[1]
    input_ref = json.loads((root/"ops/aer_base/through-2026-09-30.json").read_bytes())["input_ref"]
    manifest = json.loads(read(json.loads(read(input_ref))["source_ref"]))
    tables = {name: pd.read_parquet(io.BytesIO(read(entry["ref"]))) for name, entry in manifest["tables"].items()}
    return ({code: source._price(tables["daily_" + code], code) for code in source.signal.REQUIRED_CODES},
            {key: source._macro(tables[key], key) for key in ("lpr","shibor","yields","hsgt")})


@pytest.mark.parametrize(("day","weights"), [
    ("2020-01-15", {}), ("2020-01-16", {}), ("2020-01-17", {}),
    ("2023-02-03", {"510300.SH": .75, "512100.SH": .25})])
def test_repaired_c889_changed_dates(day, weights, archived_top1_sources):
    daily, macro = archived_top1_sources
    assert top1.generate(day, identity=IDENTITY, daily=daily, **macro)["target_weights"] == weights


def test_overlay_uses_only_observations_at_close():
    dates = pd.bdate_range("2024-01-01", periods=84)
    rng = np.random.default_rng(24)
    returns = pd.DataFrame(rng.normal(0,.01,(84,44)), index=dates, columns=aer228.RISK_CODES)
    returns[aer228.GOLD] = -returns[aer228.BOND]*.8
    observed = returns.notna()
    day = dates[70]
    def target(r, o):
        return aer228.generate(day, base_weights={aer228.BOND:1.}, risk_returns=r, observed=o, identity=IDENTITY)
    expected = target(returns.loc[:day], observed.loc[:day])
    assert expected == target(returns, observed)
    assert expected["target_weights"] == {aer228.GOLD:.5, aer228.BOND:.5}
    returns.loc[returns.index > day] = 1e5
    observed.loc[observed.index > day] = False
    assert expected == target(returns, observed)


def test_fire_realized_ex_date_implementation_notice_and_no_future_margin():
    day = pd.Timestamp("2026-11-02")
    dates = pd.bdate_range(day, periods=22)
    events = pd.DataFrame({"ts_code": BANK_CODES[:3], "imp_ann_date": ["20261029", "20261103", "20261015"],
                           "ex_date_dt": pd.to_datetime(["2026-10-30","2026-10-30","2026-11-03"])})
    basics = pd.DataFrame({"ts_code":BANK_CODES,"date":day,"pb":1., "dv_ttm":2., "total_mv":1e9})
    finance = pd.DataFrame({"ts_code":BANK_CODES,"ann_date_dt":day,"roa":.01})
    def run(calendar, margin, div):
        return fire.generate(day, identity=IDENTITY, calendar=calendar, monthly_basics=basics,
                    finance=finance, listed_dates=pd.Series(pd.Timestamp("2000-01-01"), index=BANK_CODES),
                    bank_returns=pd.DataFrame(0., index=calendar, columns=BANK_CODES),
                    dividend_events=div, market_margin=margin, bank_margin=margin)
    margin = pd.Series(np.arange(1.,len(dates)), index=dates[1:])
    current = run(dates, margin, events)
    assert current == run(dates[:1], margin.iloc[:0], events.iloc[[0,2]])
    margin *= -1e10
    assert current == run(dates, margin, events)
    weights = current["target_weights"]
    assert BANK_CODES[0] not in weights and all(s in weights for s in BANK_CODES[1:3])
    assert current["metadata"]["margin_pressure"] == 0.


def test_ranked_bank_roster_prefix_and_lot_sizing():
    roster = [dict(rank=i, symbol=s, available_date="20211231") for i,s in enumerate(BANK_CODES,1)]
    day = "2026-12-07"
    quotes = {s:dict(price=12.25, trade_date=day) for s in BANK_CODES}
    def run(rows):
        return banks.generate(day, identity=IDENTITY, roster=rows, quotes=quotes, equity=10000, exposure=.95, size=2, lot=100)
    expected = run(list(reversed(roster)))
    assert expected["target_weights"] == {s:.475 for s in BANK_CODES[:2]}
    assert expected["metadata"]["target_shares"] == {s:300 for s in BANK_CODES[:2]}
    future = dict(rank=0, symbol="future", available_date="20261208")
    assert run([future,*roster]) == expected == run([dict(future, rank=-99),*roster])
    assert banks.catch_up("20261202", ("20261130","20261201","20261202"),max_open_days=2)["catch_up_open_day_index"] == 2


def test_t43_pre_anchor_warmup_and_future_prices():
    dates = pd.bdate_range(end="2020-01-07", periods=260)
    price = np.exp(np.cumsum(.0001+.0001*np.cos(np.arange(len(dates)))))
    prices = pd.DataFrame({s:price for s in t43.SYMBOLS}, index=dates)
    day = pd.Timestamp("2020-01-02")
    def run(calendar, panel):
        return t43.generate(day, identity=IDENTITY, sessions=calendar, prices=panel)
    expected = run(dates[dates<=day], prices.loc[:day])
    assert set(expected["target_weights"]) == set(t43.SYMBOLS)
    assert expected == run(dates, prices)
    prices.loc[dates>day] *= 1e9
    assert expected == run(dates, prices)


@pytest.mark.parametrize(("module","strategy_id"), [
    ("banks","bank_income_v2_equal_weight"), ("fire","bank_fire_i9a3_exdiv_reentry_margin_veto"),
    ("top1","adaptive_etf_rotation_top1"), ("aer228","aer228_05_gold_bond"), ("t43","t43_crossasset_opening")])
def test_daily_wrapper_result_and_import_failure(module, strategy_id, monkeypatch, tmp_path):
    """Exercise production wrappers with copied books and a server-enforced read-only DB session."""
    import hashlib
    import json
    import shutil
    import yaml
    engine = Path("G:/git/backtesting")
    if not engine.is_dir() or os.environ.get("QR_LIVE_DEPLOYMENT_REPLAY") != "1":
        pytest.skip("set QR_LIVE_DEPLOYMENT_REPLAY=1 for local production-wrapper regressions")
    monkeypatch.syspath_prepend(str(engine))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BT_CACHE_ROOT", str(tmp_path/"cache"))
    monkeypatch.setenv("BACKTEST_DATA_CACHE_DIR", str(tmp_path/"market"))
    monkeypatch.setenv("BT_DAILY_SIGNAL_STATE_MYSQL_SYNC", "0")
    monkeypatch.setenv("BT_DAILY_SIGNAL_STATE_MYSQL_READ", "0")
    import pymysql
    from common.mysql_manager import MySQLManager
    from web_api.services import ashare_trading_calendar, quant_research_live as adapter
    from web_api.services.bank_equal_weight_signal_engine import run_bank_equal_weight_daily_signal
    from web_api.services.nominated_daily_signal_engine import run_nominated_daily_signal
    from web_api.services.research_top1_daily_signal_engine import (
        run_bank_fire_i9a3_daily_signal, run_adaptive_etf_top1_daily_signal)
    from web_api.services.daily_signal_strategy_registry import _coerce_strategy

    connect = pymysql.connect
    def readonly(*args, **kwargs):
        return connect(*args, **dict(kwargs, init_command="SET SESSION TRANSACTION READ ONLY"))
    monkeypatch.setattr(pymysql, "connect", readonly)
    monkeypatch.setattr(MySQLManager, "_ensure_schema_initialized", lambda self: None)
    cache = tmp_path/"calendar.json"
    shutil.copyfile(ashare_trading_calendar.DEFAULT_CALENDAR_CACHE_PATH, cache)
    monkeypatch.setitem(ashare_trading_calendar.AShareTradingCalendar.__init__.__kwdefaults__, "cache_path", cache)
    scope = yaml.safe_load((engine/"config/local/daily_signal_scheduler.yaml").read_bytes())
    configs = scope["daily_signal_scheduler"]["strategies"]
    config = _coerce_strategy(next(r for r in configs if r["strategy_id"] == strategy_id))
    book = tmp_path/"book.json"
    with MySQLManager(initialize_schema=False).get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT payload_json FROM daily_signal_portfolio_snapshot "
                    "WHERE strategy_id=%s AND as_of_date=%s ORDER BY id DESC LIMIT 1",
                    (strategy_id, "2026-12-07"))
        book.write_text(cur.fetchone()["payload_json"], encoding="utf8")
    if module == "aer228":
        # The updater advances manifest_latest. Replay the admitted batch by its original digests.
        day = "2026-12-07"
        batch = "e9aaf709a8f31766d86529867bd95c23524cc7a65e76dd554dbe729f64378f2b"
        manifest = dict(batch_id=batch, last_date=day, risk_codes=list(aer228.RISK_CODES))
        for key, digest in {
            "risk_returns":"3e4e5c2d0ed55f304c9d62655ce301948a24e809e0e18bbc4ea4d1e390d4a80a",
            "observed":"f11928009b38e06546da31117cd6c3b251f981cbef5011ad3f6c7fd4d6d49e9f",
        }.items():
            name = f"results/daily_mysql_refresh/strategy_data_dependencies/{strategy_id}/{key}_20261207.parquet"
            manifest[key] = dict(path=name, sha256=digest, batch_id=batch, last_date=day, rows=1318)
        path = tmp_path/"manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf8")
        config.params["risk_panel_manifest"] = str(path)
    imported, identity = adapter.provider(module)
    calls = []
    generate = imported.generate
    def observe(*args, **kwargs):
        calls.append(kwargs["identity"])
        return generate(*args, **kwargs)
    monkeypatch.setattr(imported, "generate", observe)
    runners = dict(banks=run_bank_equal_weight_daily_signal, top1=run_adaptive_etf_top1_daily_signal,
                   fire=run_bank_fire_i9a3_daily_signal, aer228=run_nominated_daily_signal,
                   t43=run_nominated_daily_signal)
    payload = runners[module](settings=SimpleNamespace(pool_root_dir=tmp_path/"pool", data_root_dir=tmp_path/"data"),
                              strategy_config=config, as_of_date="2026-12-07", portfolio_snapshot=str(book), dry_run=True)
    expected_orders = [("518880.SH","sell",200), ("601398.SH","buy",100),
                       ("601939.SH","buy",100), ("601988.SH","buy",100)] if module == "fire" else []
    assert sorted((o["symbol"],o["action"],o["shares"]) for o in payload["result"]["orders"]) == sorted(expected_orders)
    assert calls == [identity]
    assert payload["production_validation"]["status"] == "passed"
    meta = payload["result"]["metadata"]
    assert meta["signal_provider"] == "quant_research_signals" and meta["strategy_id"] == strategy_id
    assert meta["signal_module_sha256"] == hashlib.sha256(Path(imported.__file__).read_bytes()).hexdigest()
    assert meta["quant_research_commit"] == identity["quant_research_commit"]
    def missing(name):
        raise ModuleNotFoundError(name)
    adapter.provider.cache_clear()
    monkeypatch.setattr(adapter, "import_module", missing)
    with pytest.raises(ModuleNotFoundError, match="quant_research_signals.live"):
        adapter.provider(module)
