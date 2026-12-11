"""Read archived AER timing evidence and run signal/one-order probes, without account replay."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path, PureWindowsPath

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from quant_research.adapters.storage import Snapshot, write_json
from quant_research.continuity.execution import ECONOMIC_MODULES, provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
LEGACY_ENGINE = WORKSPACE / "src/quant_research/markets/etf_account.py"
LEGACY_SHA = "d2726fab1b8602be20280af2775d280d03c7987ee4cdaca57a9f378ed738f7b2"
TOP1_SHA = "a9d2f870d9920cb19e66cb71a810b6388420acf534d6f8c35ba06ba615c50c5c"
WALK_FORWARD = ("scripts/research/adaptive_etf_rotation/attribution/"
                "adaptive_etf_rotation_state_model_walk_forward_audit.py")
CALIBRATION = WORKSPACE / "reports/live-deployed-strategies-audit-20261208"
GOLD_BOND_TRIAL = "AER228-GOLD_BOND_COVARIANCE-DEVELOPMENT"
AER241_RECOVERY = ("reports/all-lane-period-coverage-20261006/"
                   "native-AER24105-2026-required-participation-failure-read-20261014/read-refs.json")


def read_json(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def frozen_file(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"冻结源摘要不符：{path}")
    return raw.decode("utf-8-sig")


def run_excerpt(source, name, symbols, namespace):
    """Execute selected definitions from an already hash-verified source."""
    module = ast.parse(source)
    definitions = [node for node in module.body if (
        isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in symbols
        or isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in symbols for target in node.targets
        )
    )]
    exec(compile(ast.Module(body=definitions, type_ignores=[]), name, "exec"), namespace)
    return namespace


@lru_cache(maxsize=1)
def clock_kernel():
    source = frozen_file(LEGACY_ENGINE, LEGACY_SHA)
    tree = ast.parse(source)
    tradable = next(node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "tradable")
    shares = next(node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                  and ast.unparse(node.targets[0]) == "desired[code]"
                  and "math.floor" in ast.unparse(node.value))
    return [compile(ast.Expression(node.value), str(LEGACY_ENGINE), "eval") for node in (tradable, shares)]


def open_probe():
    tradable, shares = clock_kernel()
    reference = {"math": math, "open_nav": 100_500, "requested_weights": {"ETF": 0.5}, "code": "ETF"}
    worlds = []
    for opening, volume in [(9.60, 1000), (10.40, 1000), (9.60, 0), (9.60, math.nan)]:
        bindings = {**reference, "open_price": opening, "volume": volume}
        worlds.append({"open": opening, "volume": volume if math.isfinite(volume) else None,
                       "legacy_order_qty": eval(shares, bindings), "legacy_eligible": eval(tradable, bindings)})
    assert [world["legacy_order_qty"] for world in worlds[:2]] == [5200, 4800]
    assert [world["legacy_eligible"] for world in worlds] == [True, True, False, False]
    return {"check": "U5", "scope": "原冻结 Python 单笔定量及判定表达式",
            "source_sha256": LEGACY_SHA, "source_lines": [279, 285, 306, 326, 339],
            "worlds": worlds, "preclose_reference_qty_at_10": 5000}


def top1_probe(legacy_repo):
    source = frozen_file(legacy_repo / WALK_FORWARD, TOP1_SHA)
    module = run_excerpt(source, WALK_FORWARD, {
        "WalkForwardModelSpec", "fit_ridge_predict", "walk_forward_predictions"
    }, {"pd": pd, "np": np, "dataclass": dataclass, "__name__": __name__})
    days = pd.bdate_range("2017-01-02", periods=860)
    feature = np.sin(np.arange(len(days)) / 9)
    def make_targets(nav):
        return pd.Series(nav).shift(-20) / pd.Series(nav) - 1

    baseline_nav = np.full(len(days), 1.0)
    decision = pd.Timestamp("2020-01-02")
    future_nav = baseline_nav.copy()
    future_nav[(days > decision) & (days.year == 2020)] *= 1.5
    past_nav = baseline_nav.copy()
    past_nav[(days >= "2019-10-01") & (days <= decision)] *= 1.5
    spec = module["WalkForwardModelSpec"]("clock_probe", "fixture", ("x",))

    def score(nav, *, purge, truncate=False):
        frame = pd.DataFrame({"trade_date": days, "year": days.year, "x": feature,
                              "future_excess_20d": make_targets(nav)})
        label_end = frame["trade_date"].shift(-20)
        if purge:
            pre_year = frame["trade_date"] < pd.Timestamp("2020-01-01")
            frame.loc[pre_year & (label_end >= pd.Timestamp("2020-01-01")), "future_excess_20d"] = np.nan
        if truncate:
            # Legacy prediction requires a known target on the scoring row itself.
            # Two duplicated marks in production do not make a real 20-day label.
            frame = frame.loc[frame["trade_date"] <= decision].copy()
            frame.loc[label_end > decision, "future_excess_20d"] = np.nan
            train = frame.dropna(subset=["future_excess_20d"]).loc[lambda t: t["year"] < 2020]
            return float(module["fit_ridge_predict"](
                train=train, test=frame.loc[frame["trade_date"] == decision],
                feature_columns=spec.feature_columns, target_column=spec.target_column,
                ridge_lambda=spec.ridge_lambda,
            )[0][0])
        pred, _ = module["walk_forward_predictions"](frame, spec)
        return float(pred.loc[pred["trade_date"] == decision, "model_score"].iloc[0])

    scores = {"legacy_full": score(baseline_nav, purge=False),
              "legacy_future_perturbed": score(future_nav, purge=False),
              "purged_full": score(baseline_nav, purge=True),
              "purged_future_perturbed": score(future_nav, purge=True),
              "asof_prefix": score(baseline_nav, purge=False, truncate=True),
              "asof_known_perturbed": score(past_nav, purge=False, truncate=True)}
    assert not np.isclose(scores["legacy_full"], scores["legacy_future_perturbed"])
    assert scores["purged_full"] == scores["purged_future_perturbed"] == scores["asof_prefix"]
    assert not np.isclose(scores["asof_known_perturbed"], scores["asof_prefix"])
    return {"check": "U1/U2", "decision": str(decision.date()), "source_sha256": TOP1_SHA,
            "scores": scores, "fixture": "合成净值调用原滚动拟合；不计入逐日前缀账户",
            "original_real_readback": str((CALIBRATION / "README.md").relative_to(WORKSPACE))}


def first_file(archive, ref):
    """Check original and tracked-repository paths before the central digest lookup."""
    if old := ref.get("path"):
        windows = PureWindowsPath(old)
        parts = windows.parts
        if parts and parts[0] and parts[0][0].lower() == "d" and len(parts) > 3:
            if parts[1].lower() == "git" and parts[2].lower().startswith("quant-research"):
                local = WORKSPACE.joinpath(*parts[3:])
                if local.is_file() and sha256(local.read_bytes()).hexdigest() == ref["sha256"]:
                    return local
    return archive.resolve_ref(ref)


def short_ref(ref):
    return {k: ref[k] for k in ("path", "sha256") if k in ref}


class Audit:
    def __init__(self):
        self.archive = ObservatoryData()

    def blob(self, ref):
        path = first_file(self.archive, ref)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("被冻结对象摘要核验失败")
        if "bytes" in ref and ref["bytes"] != len(raw):
            raise ValueError("被冻结对象字节数不符")
        return raw

    def document(self, ref):
        return json.loads(self.blob(ref).decode("utf-8-sig"))

    @lru_cache(maxsize=96)
    def plan(self, path, digest):
        plan = self.document({"path": path, "sha256": digest})
        refs = plan.get("candidate", {}).get("config", {})
        source = plan.get("candidate", {}).get("entrypoint")
        result = {"sha256": digest, "source_identities": plan.get("source_identities", {}),
                  "decision_roles": plan.get("target_directions", {}),
                  "source_fields": sorted(k for k, v in refs.items() if isinstance(v, dict) and "sha256" in v)}
        if source:
            result["provider"] = short_ref(source)
            try:
                raw = self.blob(source)
                tree = ast.parse(raw)
                result["provider_definitions"] = {
                    n.name: {"line": n.lineno, "args": [a.arg for a in n.args.args]}
                    for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("prepare", "generate")
                }
            except Exception as error:
                result["provider_read_error"] = str(error)
        if not source:
            jobs = plan.get("account_jobs") or []
            result["job_count"] = len(jobs)
            result["archived_target_route"] = (plan.get("historical_supplement") or {}).get("schema")
        return result

    @lru_cache(maxsize=24)
    def panel(self, path, digest):
        raw = self.blob({"path": path, "sha256": digest})
        return pd.read_parquet(BytesIO(raw))

    def provider_input(self, ref):
        return self.panel(ref.get("path", ""), ref["sha256"]).copy(deep=True)

    def snapshot_quotes(self, config, refs):
        root = Path(config["snapshot_root"])
        manifest = read_json(root / "manifest.json")
        if canonical_hash(manifest) != config["snapshot_identity"]:
            raise ValueError("行情快照清单摘要不同")
        entry = manifest["entries"]["etf_quotes"]
        refs["snapshot_etf_quotes"] = {"path": str(root / entry["file"]), "sha256": entry["sha256"]}
        return self.provider_input(refs["snapshot_etf_quotes"])

    @staticmethod
    def date_panel(frame, date_column="trade_date"):
        if date_column in frame:
            frame = frame.set_index(date_column)
        frame.index = pd.to_datetime(frame.index)
        return frame

    def account_targets(self, row, account):
        root = Path(row["account_root"]) / "accounts" / account["account_id"]
        manifest = self.document({"path": str(root / "manifest.json"),
                                  "sha256": account["manifest_sha256"]})
        if manifest["identity"] != account["identity"]:
            raise ValueError("归档目标账户身份不同")
        targets, digest = self.table(root, "frozen_targets", manifest)
        return self.date_panel(targets, "formation_date"), digest

    def signal_cell(self, row):
        """Probe an exact trial provider only when the normal account's targets can be regenerated."""
        out = {"result_sha256": row["result_ref"]["sha256"], "comparison_id": row["comparison_id"]}
        try:
            result = self.document(row["result_ref"])
            plan = self.document(result["plan_ref"])
            provider = plan["candidate"]
            config = provider["config"]
            ref = provider["entrypoint"]
            out["provider"] = short_ref(ref)
            source = self.blob(ref)
            tree = ast.parse(source)
            fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "generate")
            args = [arg.arg for arg in fn.args.args]
            if not {"base", "returns", "observed"} <= set(args):
                raise ValueError("冻结入口需要专用输入适配")
            supported = {"base", "returns", "observed", "kind", "role", "amount",
                         "amounts", "quotes", "ranges", "gap_quotes", "locations", "panels"}
            if set(args) - supported:
                raise ValueError("冻结入口还有专用输入 " + ", ".join(set(args) - supported))
            # Load the original declarations, including unpacked constants and
            # named parent providers. Only generate() is called in this audit.
            mapped = dict(provider.get("dependency_modules", {}))
            for dep in provider["dependencies"]:
                name = ECONOMIC_MODULES.get(Path(dep["path"]).name)
                if name:
                    mapped.setdefault(name, dep)
            mounted = {name: {**dep, "path": str(first_file(self.archive, dep))}
                       for name, dep in mapped.items()}
            audit_provider = {**provider, "dependencies": list(mounted.values()),
                              "dependency_modules": mounted, "dependency_mode": "frozen"}
            module = {"__name__": "frozen_aer_probe", "__file__": ref["path"]}
            with provider_dependencies(audit_provider, WORKSPACE):
                exec(compile(source, ref["path"], "exec"), module)
            prepare = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "prepare")
            prepare_source = ast.unparse(prepare)
            accounts = result["account_refs"]
            role = row["candidate_role"]
            candidate = accounts[role + ":normal"]
            base_account = accounts[row["base_role"] + ":normal"]
            base, base_sha = self.account_targets(row, base_account)
            original, original_sha = self.account_targets(row, candidate)
            refs = {k: config[k] for k in ("risk_returns_ref", "observed_ref")}
            returns = self.date_panel(self.provider_input(refs["risk_returns_ref"]))
            observed = self.date_panel(self.provider_input(refs["observed_ref"]))
            kwargs = dict(base=base, returns=returns, observed=observed)
            if "kind" in args:
                kwargs["kind"] = config["kind"]
            if "role" in args:
                kwargs["role"] = config["role"]
            if "quotes" in args and config.get("quote_ref"):
                refs["quote_ref"] = config["quote_ref"]
                kwargs["quotes"] = self.date_panel(self.provider_input(refs["quote_ref"])).sort_index()
            elif "quotes" in args:
                if "snapshot.table('etf_quotes')" in prepare_source:
                    raw = self.snapshot_quotes(config, refs)
                    raw = raw[raw.ts_code.isin(module["CARRIERS"])].copy()
                    raw.trade_date = pd.to_datetime(raw.trade_date)
                    kwargs["quotes"] = {field: raw.pivot(index="trade_date", columns="ts_code", values=field)
                                        for field in ("raw_open", "raw_close", "raw_pre_close", "raw_amount")}
                else:
                    kwargs["quotes"] = {}
            if "gap_quotes" in args:
                refs["gap_quotes_ref"] = config["gap_quotes_ref"]
                kwargs["gap_quotes"] = self.date_panel(self.provider_input(refs["gap_quotes_ref"]))
            quote_fields = set(args) & {"amounts", "ranges", "locations", "panels"}
            if quote_fields and config.get("quote_ref"):
                refs["quote_ref"] = config["quote_ref"]
                raw = self.provider_input(refs["quote_ref"])
                if "range_panel" in module:
                    kwargs["ranges"] = module["range_panel"](raw)
                if "quote_panels" in module:
                    if "panels" in quote_fields and "make_panels(" in prepare_source:
                        snapshot = Snapshot(Path(config["snapshot_root"]))
                        if snapshot.identity != config["snapshot_identity"]:
                            raise ValueError("冻结辅助行情快照身份不同")
                        adapter = module["aer_actual"].ActualDailyETF(
                            snapshot, base, row["initial_cash"], {})

                        def resolve_input(reference, workspace):
                            refs[reference["path"]] = reference
                            return first_file(self.archive, reference)

                        module["verify_ref"] = resolve_input
                        transformed = module["make_panels"]({"adapter": adapter}, config, WORKSPACE)
                        out["auxiliary_scope"] = "原准备函数形成宏观、事件与执行资格输入。本探针只认证所述ETF收益和掩码扰动。"
                    else:
                        transformed = module["quote_panels"](raw)
                        for name, reference in config.get("nonprice_refs", {}).items():
                            refs[name] = reference
                            transformed[name] = module["source_frame"](self.provider_input(reference))
                    if "panels" in quote_fields:
                        kwargs["panels"] = transformed
                    else:
                        node = next(n for n in ast.walk(prepare) if isinstance(n, ast.Assign)
                                    and isinstance(n.value, ast.Call)
                                    and isinstance(n.value.func, ast.Name)
                                    and n.value.func.id == "quote_panels")
                        names = [part.id for part in node.targets[0].elts]
                        kwargs.update(zip(names, transformed))
                if "amounts" in quote_fields and "amounts" not in kwargs:
                    quote_amounts = raw.pivot(index="trade_date", columns="ts_code", values="raw_amount")
                    kwargs["amounts"] = self.date_panel(quote_amounts).sort_index()
            for name in ("amount", "amounts"):
                if name in args and config.get("turnover_amount_ref"):
                    refs["turnover_amount_ref"] = config["turnover_amount_ref"]
                    kwargs[name] = self.date_panel(self.provider_input(refs["turnover_amount_ref"]))
            if "amount" in args and "amount" not in kwargs:
                kwargs["amount"] = None
                if config["kind"] == "participation_budget":
                    q = self.snapshot_quotes(config, refs)
                    kwargs["amount"] = q.pivot(index="trade_date", columns="ts_code", values="raw_amount")
            out.update(kind=config["kind"], inputs={k: v["sha256"] for k, v in refs.items()},
                       original_target_sha256=original_sha, base_target_sha256=base_sha)

            def generate(inputs):
                target, formation = module["generate"](**inputs)
                return (target[role] if isinstance(target, dict) else target), formation

            recreated, formation = generate(kwargs)
            out["archive_days"] = len(original)
            if not recreated.index.equals(original.index) or set(recreated.columns) != set(original.columns):
                raise ValueError("再生成与原账目标轴不同")
            original = original.reindex(columns=recreated.columns)
            out["archive_max_weight_gap"] = float((recreated - original).abs().to_numpy().max())
            if out["archive_max_weight_gap"] > 1e-10:
                raise ValueError("再生成与原账目标有差异，停止外推")
            active = formation.loc[formation["risk_ready"], "formation_date"]
            active = sorted(pd.DatetimeIndex(active).intersection(base.index[:-1]))
            if not active:
                raise ValueError("无已就绪的可探测形成日")
            changed = (base - recreated).abs().max(axis=1) > 1e-10
            active = [d for d in active if changed.at[d]] or active
            day = active[len(active) // 2]

            def prefix(frame):
                if isinstance(frame, dict):
                    return {k: prefix(v) for k, v in frame.items()}
                if not isinstance(frame, pd.DataFrame):
                    return frame
                if "available_at" in frame:
                    cutoff = (day + pd.Timedelta(days=1)).tz_localize("Asia/Shanghai")
                    frame = frame.loc[pd.to_datetime(frame["available_at"], utc=True).lt(cutoff)]
                    if "trade_date" not in frame and not isinstance(frame.index, pd.DatetimeIndex):
                        return frame
                if isinstance(frame.index, pd.DatetimeIndex):
                    return frame.loc[frame.index <= day]
                if "trade_date" in frame:
                    return frame.loc[pd.to_datetime(frame["trade_date"]).le(day)]
                raise ValueError("输入表无可定位的日期轴")

            truncated, _ = generate({k: prefix(v) for k, v in kwargs.items()})
            # Keep the source of every row at or before T byte-equivalent in this world.
            future_return = returns.copy()
            future_return.loc[future_return.index > day] += 0.25
            future_mask = observed.copy()
            keep_observed = config["kind"] == "virtual_cushion_budget"
            if not keep_observed:
                future_mask.loc[future_mask.index > day] = False
            future, _ = generate({**kwargs, "returns": future_return, "observed": future_mask})
            known_return = returns.copy()
            before = known_return.index.get_loc(day) - 1
            known_return.iloc[before] += 0.25
            known_mask = observed.copy()
            if not keep_observed:
                known_mask.loc[known_return.index[before]] = False
            known, _ = generate({**kwargs, "returns": known_return, "observed": known_mask})
            out.update(decision=day, positive_control_date=known_return.index[before],
                       tested_prefix_rows=len(truncated),
                       perturbation=("保持实有报价掩码，指定日期ETF收益加0.25" if keep_observed else
                                     "指定日期ETF收益加0.25并将观察掩码置False") + "。未来扰动作用于T后，正对照作用于T前一日。",
                       prefix_max_weight_gap=float((truncated - recreated.loc[:day]).abs().to_numpy().max()),
                       future_max_weight_gap=float((future.loc[:day] - recreated.loc[:day]).abs().to_numpy().max()),
                       known_max_weight_gap=float((known.loc[day] - recreated.loc[day]).abs().max()))
            if out["prefix_max_weight_gap"] > 1e-10 or out["future_max_weight_gap"] > 1e-10:
                out["status"] = "fail"
            elif out["known_max_weight_gap"] > 1e-10:
                out["status"] = "pass"
            else:
                out["status"] = "limited"
            return out
        except Exception as error:
            return {**out, "status": "limited", "reason": str(error)}

    def table(self, root, key, manifest, columns=None):
        ref = manifest["tables"][key]
        raw = self.blob({"path": str(root / ref["file"]), "sha256": ref["sha256"]})
        table = pq.read_table(BytesIO(raw), columns=columns, use_threads=False)
        if table.num_rows != ref["rows"]:
            raise ValueError(f"{key} 行数与原表清单不符")
        return table.to_pandas(use_threads=False), ref["sha256"]

    def account(self, row, account, role):
        identity = account["identity"]
        engine = identity.get("engine")
        clock = identity.get("execution_session") or {}
        engine_hash = (identity.get("computation_files") or {}).get("markets/etf_account.py")
        account_id = account["account_id"]
        digest = account["manifest_sha256"]
        root = Path(row["account_root"]) / "accounts" / account_id
        out = {"role": role, "account_id": account_id, "manifest_sha256": digest,
               "engine": engine, "execution_sha256": engine_hash, "clock": clock.get("clock"),
               "delay": identity.get("delay"), "source_identities": identity.get("sources", {})}
        try:
            manifest = self.document({"path": str(root / "manifest.json"), "sha256": digest})
            if identity != manifest["identity"]:
                raise ValueError("结果内账户身份与已核摘要的清单不同")
            out["manifest_verified"] = True
            orders, orders_sha = self.table(root, "order_ledger", manifest)
            out["orders"] = {"sha256": orders_sha, "rows": len(orders)}
            receipt_ref = manifest["tables"].get("formation_receipt")
            if receipt_ref:
                columns = [c for c in receipt_ref["columns"] if c in (
                    "formation_date", "source_qualified", "information_clock",
                    "risk_ready", "base_fallback", "kind", "role")]
                formation, proof_sha = self.table(root, "formation_receipt", manifest, columns)
                out["formation"] = {"sha256": proof_sha, "rows": len(formation)}
                for field in sorted(set(columns) - {"formation_date"}):
                    out["formation"][field] = {
                        str(key): int(value) for key, value in formation[field].value_counts(dropna=False).items()
                    }
            if orders.empty:
                return out
            fields = ["trade_date", "signal_date", "ts_code", "side", "requested_shares",
                      "filled_shares", "execution_price", "reason"]
            if not set(fields) <= set(orders):
                out["orders"]["schema"] = orders.columns.tolist()
                return out
            fills = orders.loc[orders["filled_shares"] > 0, fields]
            out["orders"]["fills"] = len(fills)
            out["orders"]["full_session_volume_rejections"] = int(
                orders["reason"].eq("missing_open_or_zero_volume").sum())
            out["orders"]["date_lags"] = self.order_lags(identity, orders)
            if out["orders"]["date_lags"].get("unmatched"):
                confirmed, session_sha = self.table(root, "daily_equity", manifest, ["trade_date"])
                out["orders"]["date_lags"] = self.order_lags(identity, orders, confirmed["trade_date"])
                out["orders"]["date_lags"]["calendar_sha256"] = session_sha
            if not fills.empty:
                out["orders"]["first_fill"] = fills.iloc[0].to_dict()
            if engine_hash == LEGACY_SHA:
                out["clock_finding"] = "legacy_open_price_sizing_full_session_volume"
                out["open_sizing_sample"] = self.first_sizing(root, manifest, orders)
        except Exception as error:
            out["read_error"] = str(error)
        return out

    @staticmethod
    def order_lags(identity, orders, calendar=None):
        if calendar is None:
            calendar = identity.get("decision_dates") or []
        sessions = pd.DatetimeIndex(pd.to_datetime(calendar))
        if not len(sessions) or sessions.has_duplicates:
            return {"calendar_available": False}
        formation = sessions.get_indexer(pd.to_datetime(orders["signal_date"]))
        execution = sessions.get_indexer(pd.to_datetime(orders["trade_date"]))
        known = (formation >= 0) & (execution >= 0)
        return {"unmatched": int((~known).sum()),
                "session_counts": dict(Counter(map(int, (execution - formation)[known])))}

    def first_sizing(self, root, manifest, orders):
        """Verify the shares of a fresh opening directly from the archived inputs."""
        first = orders[orders["trade_date"] == orders["trade_date"].min()]
        first_buys = first[first["side"] == "buy"]
        if first_buys.empty:
            return {}
        order = first_buys.iloc[0]
        code = order["ts_code"]
        targets, target_sha = self.table(root, "frozen_targets", manifest, ["formation_date", code])
        equity, equity_sha = self.table(root, "daily_equity", manifest,
                                        ["trade_date", "open_nav_cny", "position_count"])
        prior = equity.loc[equity["trade_date"] < order["trade_date"]]
        if prior.empty or int(prior.iloc[-1]["position_count"]) != 0:
            return {}
        nav = float(equity.loc[equity["trade_date"] == order["trade_date"], "open_nav_cny"].iloc[0])
        weight = float(targets.loc[targets["formation_date"] == order["signal_date"], code].iloc[0])
        price = float(order["execution_price"])
        if not math.isfinite(price) or price <= 0:
            return {}
        _, shares = clock_kernel()
        calculated = eval(shares, {"math": math, "open_nav": nav, "open_price": price,
                                   "code": code, "requested_weights": {code: weight}})
        return {"order": order.to_dict(), "weight": weight, "open_nav": nav,
                "targets_sha256": target_sha, "equity_sha256": equity_sha,
                "from_same_open": calculated, "observed_exact": calculated == order["requested_shares"]}

    def cell(self, row):
        ref = row["result_ref"]
        cell = {"comparison_id": row["comparison_id"], "cohort": row["cohort"],
                "result_sha256": ref["sha256"], "status": row["status"], "accounts": []}
        try:
            if row.get("current_service_result"):
                service = self.archive._result_projection({**row, "lane": "adaptive_etf_rotation"})
                cell["verified_service_projection"] = sorted(service)
                return cell
            result = self.document(ref)
            cell["result_verified"] = True
            if result.get("service_run_id"):
                cell["embedded_service_run_id"] = result["service_run_id"]
            if current := result.get("delivery_comparison_id"):
                if current != row["comparison_id"]:
                    raise ValueError("结果内比较编号与网站范围不符")
            plan_ref = row.get("plan_ref") or result.get("plan_ref")
            if plan_ref:
                try:
                    cell["plan"] = self.plan(plan_ref.get("path", ""), plan_ref["sha256"])
                except Exception as error:
                    cell["plan_error"] = str(error)
            if row["status"] != "completed":
                return cell
            role = row["candidate_role"]
            accounts = result.get("accounts") or result.get("account_refs")
            if not isinstance(accounts, dict):
                return cell
            base_accounts = result.get("base_accounts", {})
            selected = [(role, accounts.get(role) or accounts.get(role + ":normal"))]
            base_role = row["base_role"]
            base = base_accounts.get("base:" + role) or accounts.get(base_role + ":normal")
            if base and cell["result_sha256"] == "dd4e05289a80135851194c990c47c9c1d22ab84859e9c2d93ccfa355ba2e2a0c":
                selected.append((base_role, base))
            cell["accounts"] = [self.account(row, account, key) for key, account in selected
                                if isinstance(account, dict) and account.get("manifest_sha256")]
        except Exception as error:
            cell["read_error"] = str(error)
            if row.get("item_id") == "AER241-05" and row["cohort"] == "cash_start_2026":
                self.recover_blocked_aer241(row, cell)
        return cell

    def recover_blocked_aer241(self, row, cell):
        """Read surviving proof without replacing the missing current failure result."""
        audited = read_json(WORKSPACE / AER241_RECOVERY)["refs"]
        exact = next(ref for ref in audited if ref["sha256"] == row["result_ref"]["sha256"])
        keys = ("plan_ref", "workload_ref")
        recovery = {"indexed_missing_result": exact, "index": AER241_RECOVERY}
        for key in keys:
            ref = row[key]
            try:
                self.document(ref)
                recovery[key] = short_ref(ref)
            except Exception as error:
                recovery[f"{key}_error"] = str(error)
        manifest = next(ref for ref in audited if ref["path"].endswith("/manifest.json"))
        try:
            doc = self.document(manifest)
            account = {"account_id": Path(manifest["path"]).parent.name, "identity": doc["identity"],
                       "manifest_sha256": manifest["sha256"]}
            recovery["partial_account"] = self.account(row, account, "partial_candidate")
            recovery["boundary"] = "已核原失败格的首份部分账，保留中央当前结果缺失和阻断状态。"
        except Exception as error:
            recovery["manifest_error"] = str(error)
        cell["partial_recovery"] = recovery


def summarize(strategy, refs, cells):
    completed = [c for c in cells if c["status"] == "completed"]
    manifests = [a for c in cells for a in c["accounts"] if a.get("manifest_verified")]
    affected = [c for c in completed if any(
        a.get("clock_finding") and (
            a.get("open_sizing_sample", {}).get("observed_exact")
            or a.get("orders", {}).get("full_session_volume_rejections")
        ) and a.get("role", "").removesuffix(":normal") in ("information", "candidate")
        for a in c["accounts"]
    )]
    legacy = [c for c in completed if any(
        a.get("execution_sha256") == LEGACY_SHA and a.get("manifest_verified")
        for a in c["accounts"]
    )]
    status = "fail" if affected else "limited"
    reason = (f"{len(affected)} 个当前比较格的候选普通账实单复现了开盘同价定量或全日量阻断。"
              if affected else "尚缺将开盘时钟判定或逐候选信号反例绑定到当前结果的完整证据。")
    if legacy:
        reason += f" 共 {len(legacy)} 格的候选账户清单绑定可重放的旧开盘实现。"
    reason += f" 已核 {sum(bool(c.get('result_verified')) for c in cells)}/{len(cells)} 个结果，{len(manifests)} 份普通账清单。"
    return {"strategy_id": strategy["id"], "item_id": strategy["item_id"], "status": status,
            "reason": reason, "evidence": cells, "result_refs": refs,
            "checks_not_established": ["全部形成字段的历史首发及修订版本",
                                        "上游逐策略完整输入截断与扰动",
                                        "同期清盘／合并基金总体覆盖",
                                        "开盘盘口逐笔可成交性"]}


def add_calibration(summary):
    prior = read_json(CALIBRATION / "summary.json")
    top1 = prior["strategies"]["adaptive_etf_rotation_top1"]["source_probes"]
    aer228 = prior["strategies"]["aer228_05_gold_bond"]["source_probes"]
    pair_sha = prior["registered_deliveries"]["aer_pair"]["sha256"]
    shared = next((cell for row in summary["rows"] for cell in row["evidence"]
                   if cell["result_sha256"] == pair_sha), None)
    if not shared or not shared.get("result_verified"):
        return
    summary["calibration"]["historical_and_current"] = {
        "prior_audit": str((CALIBRATION / "summary.json").relative_to(WORKSPACE)),
        "prior_audit_sha256": sha256((CALIBRATION / "summary.json").read_bytes()).hexdigest(),
        "paired_current_comparison": shared["comparison_id"],
        "paired_current_result_sha256": pair_sha,
        "top1_base_manifest_sha256": prior["account_references"]["aer/base:candidate"]["manifest"]["sha256"],
        "scope": "Top1是该格已核对的真实父仓，不是网站范围的候选策略ID",
        "top1_whole_window_real_probe": {key: top1[key] for key in
                                        ("inspected", "threshold_flips", "max_difference", "source_recompute")},
        "top1_scope_boundary": "整段滚动模型可被未到期标签改写；中央父仓记为逐日前缀，未将整段反例判作中央目标泄漏",
        "aer228_overlay_prior_probe": {"batch": aer228["batch"],
                                      "panel_manifest_sha256": aer228["panel_manifest_sha256"],
                                      "samples": aer228["samples"]},
    }


def refresh_status(output):
    for index, original in enumerate(output["rows"]):
        row = summarize({"id": original["strategy_id"], "item_id": original["item_id"]},
                        original["result_refs"], original["evidence"])
        probes = original.get("signal_probes", [])
        if probes:
            row["signal_probes"] = probes
        if any(check["status"] == "fail" for check in probes):
            row["status"] = "fail"
            row["reason"] += " 冻结信号还出现截至形成日的截断差异或未来扰动反例。"
        if passes := sum(check["status"] == "pass" for check in probes):
            row["reason"] += f" {passes} 格冻结试验重建原目标并通过指定日期的前缀、未来扰动与历史灵敏度检查。"
        output["rows"][index] = row
    add_calibration(output)
    all_cells = [cell for row in output["rows"] for cell in row["evidence"]]
    accounts = [account for cell in all_cells for account in cell["accounts"]]
    service_matches = bind_service_receipts(all_cells)
    output["coverage"] = {
        "comparisons": len(all_cells),
        "result_objects_hash_verified": sum(bool(c.get("result_verified")) for c in all_cells),
        "ordinary_service_receipts_with_identical_timing_tables": service_matches,
        "ordinary_manifests_hash_verified": sum(bool(a.get("manifest_verified")) for a in accounts),
        "ordinary_orders_same_open_replayed": sum(
            bool(a.get("open_sizing_sample", {}).get("observed_exact")) for a in accounts),
        "ordinary_unmapped_signals": sum(a.get("orders", {}).get("date_lags", {}).get("unmatched", 0)
                                         for a in accounts),
        "evidence_limit": "只读取当前格所绑定的普通候选账，另读取AER228连续格的Top1父仓。"
                          "U1/U2覆盖列明的信号位置及输入，其余格保留归档目标证据。"
                          "U5是旧账户方法的缺陷，未测净收益偏差，也未复建盘前委托或新账户。",
    }


def bind_service_receipts(cells):
    """Bind the Root's verified service readback to the exact archived timing tables."""
    path = HERE / "service-verify.json"
    if not path.is_file():
        return 0
    receipts = {r["comparison_id"]: r for r in read_json(path)}
    source_sha = sha256(path.read_bytes()).hexdigest()
    matches = 0
    for cell in cells:
        receipt = receipts.get(cell["comparison_id"])
        if receipt is None:
            continue
        if receipt["result_sha256"] != cell["result_sha256"]:
            raise ValueError("服务回执的结果摘要与该比较格不同")
        candidate = next(a for a in cell["accounts"] if a["role"].removesuffix(":normal") == "candidate")
        signed = next(a for a in receipt["accounts"]
                      if a["role"] == "candidate" and a["scenario"] == "normal")
        tables = {Path(r["path"]).name: r["sha256"] for r in signed["evidence"]}
        exact = (candidate["account_id"] == signed["computation_id"]
                 and candidate["orders"]["sha256"] == tables["order_ledger.parquet"]
                 and candidate["formation"]["sha256"] == tables["formation_receipt.parquet"])
        cell["verified_service_receipt"] = {
            "readback": path.name, "readback_sha256": source_sha,
            "run_id": receipt["run_id"], "environment": receipt["environment"],
            "build_sha256": receipt["build_sha256"], "artifact": receipt["artifact"],
            "candidate_normal_timing_tables_match": exact,
        }
        matches += int(exact)
    return matches


_PROCESS_AUDIT = None


def signal_worker(row):
    global _PROCESS_AUDIT
    if _PROCESS_AUDIT is None:
        _PROCESS_AUDIT = Audit()
    return _PROCESS_AUDIT.signal_cell(row)


def add_signal_probes(scope, output, workers):
    rows = {row["strategy_id"]: row for row in output["rows"]}
    eligible = [c for c in scope["comparisons"] if c.get("trial_id")
                and c["status"] == "completed" and not c.get("current_service_result")]
    eligible.sort(key=lambda c: (c.get("trial_id") != GOLD_BOND_TRIAL, c["comparison_id"]))

    def should_probe(c):
        # Read each candidate's own known definition. Campaigns replay saved targets.
        # A result for a trial is not propagated to its annual/continuous campaign cells.
        current = next((cell for cell in rows[c["candidate_id"]]["evidence"]
                        if cell["comparison_id"] == c["comparison_id"]), {})
        plan = current.get("plan", {})
        sig = plan.get("provider_definitions", {}).get("generate", {}).get("args", [])
        return {"base", "returns", "observed"} <= set(sig)

    selected = [c for c in eligible if should_probe(c)]
    existing = {check["comparison_id"]: check for row in rows.values()
                for check in row.get("signal_probes", []) if check["status"] in ("pass", "fail")}
    selected = [c for c in selected if c["comparison_id"] not in existing]
    print(f"exact provider signal probes: {len(selected)} of {len(eligible)} trial cells", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for index, (comparison, check) in enumerate(zip(selected, pool.map(signal_worker, selected)), 1):
            strategy = rows[comparison["candidate_id"]]
            prior = strategy.get("signal_probes", [])
            strategy["signal_probes"] = [p for p in prior if p["comparison_id"] != check["comparison_id"]] + [check]
            if index % 10 == 0:
                print(f"{index}/{len(selected)} signal probes", flush=True)
    output["signal_probe_summary"] = {
        "eligible_trial_cells": len(eligible), "attempted": len(selected) + len(existing),
        "unattempted": len(eligible) - len(selected) - len(existing),
        "by_status": dict(Counter(check["status"] for row in rows.values()
                                 for check in row.get("signal_probes", []))),
    }
    refresh_status(output)


def write_output(path, result):
    write_json(path, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", type=Path, default=HERE / "scope.json")
    parser.add_argument("--out", type=Path, default=HERE / "timing.json")
    parser.add_argument("--legacy-repo", type=Path, default=WORKSPACE.parent / "backtesting")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--signals-only", action="store_true", help="Enrich an existing timing.json")
    parser.add_argument("--skip-signals", action="store_true", help="Write the archive readback first")
    parser.add_argument("--refresh-existing", action="store_true", help="Refresh calibration and recovered failure evidence")
    args = parser.parse_args()
    scope = read_json(args.scope)
    audit = Audit()
    if args.refresh_existing:
        result = read_json(args.out)
        if result["scope_sha256"] != sha256(args.scope.read_bytes()).hexdigest():
            raise ValueError("无法为其他范围的结果刷新证据")
        by_comparison = {c["comparison_id"]: c for c in scope["comparisons"]}
        original_cells = [cell for row in result["rows"] for cell in row["evidence"]]
        recovery = [by_comparison[c["comparison_id"]] for c in original_cells if (
            c.get("read_error") or any(
                a.get("orders", {}).get("date_lags", {}).get("unmatched")
                and not a["orders"]["date_lags"].get("calendar_sha256") for a in c["accounts"]
            )
        )]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            recovered = {c["comparison_id"]: c for c in pool.map(audit.cell, recovery)}
        for row in result["rows"]:
            row["evidence"] = [recovered.get(cell["comparison_id"], cell) for cell in row["evidence"]]
        refresh_status(result)
        write_output(args.out, result)
        if not args.signals_only:
            return
    if args.signals_only:
        result = read_json(args.out)
        if result["scope_sha256"] != sha256(args.scope.read_bytes()).hexdigest():
            raise ValueError("无法为其他范围的结果附加信号探针")
        add_signal_probes(scope, result, args.workers)
        write_output(args.out, result)
        return
    calibration = {"U5": open_probe(), "top1": top1_probe(args.legacy_repo)}
    by_strategy = defaultdict(list)
    for row in scope["comparisons"]:
        by_strategy[row["candidate_id"]].append(row)
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for strategy in scope["strategies"]:
            comparisons = by_strategy[strategy["id"]]
            cells = list(pool.map(audit.cell, comparisons))
            refs = list({ref["sha256"]: short_ref(ref) for row in comparisons
                         if (ref := row.get("result_ref"))}.values())
            rows.append(summarize(strategy, refs, cells))
            if len(rows) % 20 == 0:
                print(f"{len(rows)}/{len(scope['strategies'])}", flush=True)
    result = {"scope_sha256": sha256(args.scope.read_bytes()).hexdigest(),
              "source_revision": scope["source_revision"], "calibration": calibration, "rows": rows}
    refresh_status(result)
    write_output(args.out, result)
    if not args.skip_signals:
        add_signal_probes(scope, result, args.workers)
        write_output(args.out, result)
    print(dict(Counter(row["status"] for row in rows)), flush=True)


if __name__ == "__main__":
    main()
