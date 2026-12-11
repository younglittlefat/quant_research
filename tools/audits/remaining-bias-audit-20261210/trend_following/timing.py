"""Read-only replay of the open-timing and historical universe evidence."""
from argparse import ArgumentParser
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from threading import local
from zipfile import ZipFile

import pyarrow.parquet as parquet
from pymysql.err import OperationalError
from quant_research.adapters.etf_source_capture import directory, read_pages

from quant_research_backtest_service.historical_replacement import read_active_replacement
from quant_research_backtest_service.qualification import (
    _T43_ACCOUNT_FULL_SESSION_BAR,
    _TREND_FULL_SESSION_BAR,
)
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
LANE = "trend_following"
HISTORICAL = "reports/spiral-full-reaudit-20261208/summary.json"
TS88 = "reports/trend-ts88-09-debiased-20261207/summary.json"
HARDCODE = "reports/lookahead-audit-20261207/README.md"
BAD = "unusable_hard_lookahead"
PATCH = "unusable_hindsight_patching"
SURVIVOR = "unusable_survivor_exposed"
CLEAN = "verified_debiased"
LIMITED = "audit_limited"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def ref_hash(ref):
    return (ref or {}).get("sha256")


def local_ref(relative):
    raw = (REPO / relative).read_bytes()
    return {"path": relative, "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def ref_key(ref):
    return (ref["sha256"], ref.get("path"), ref.get("bytes"))


def row_value(row):
    return {key: (None if isinstance(value, float) and not math.isfinite(value) else
                  value.isoformat() if hasattr(value, "isoformat") else value)
            for key, value in row.items()}


def table_ref(table, account_refs, kind):
    desc = table["tables"][kind]
    ref = account_refs[kind]
    require(ref["sha256"] == desc["sha256"], "普通账表与账户清单摘要不符")
    return ref


class Audit:
    def __init__(self):
        self._thread = local()
        self.history = json.loads((REPO / HISTORICAL).read_bytes())["trend"]
        self.history_ref = local_ref(HISTORICAL)

    @property
    def reader(self):
        if not hasattr(self._thread, "reader"):
            self._thread.reader = ObservatoryData()
        return self._thread.reader

    def batch(self, cells):
        with self.reader.store.batch_connections():
            return [self.cell(cell) for cell in cells]

    def blob(self, ref):
        raw = self.reader.resolve_ref(ref).read_bytes()
        require(sha256(raw).hexdigest() == ref["sha256"] and len(raw) == ref.get("bytes", len(raw)),
                f"归档对象摘要或字节数不符 {ref['sha256']}")
        return raw

    @lru_cache(maxsize=128)
    def cached_json(self, digest, path, size):
        ref = {"sha256": digest}
        if path:
            ref["path"] = path
        if size is not None:
            ref["bytes"] = size
        return json.loads(self.blob(ref).decode("utf-8-sig"))

    def doc(self, ref):
        return self.cached_json(*ref_key(ref))

    def table(self, ref, columns=None):
        return parquet.read_table(BytesIO(self.blob(ref)), columns=columns, use_threads=False).to_pylist()

    @lru_cache(maxsize=64)
    def source(self, digest):
        source = self.blob({"sha256": digest}).decode("utf-8-sig")
        return {"sha256": digest, "opening_guard_lines": [
            number for number, line in enumerate(source.splitlines(), 1)
            if "valuation_only" in line and "volume <=" in line and "high" in line and "low" in line
        ]}

    @lru_cache(maxsize=64)
    def publication(self, record_key, revision):
        with self.reader.store.connection() as connection, connection.cursor() as cursor:
            prefix = self.reader.store.prefix
            cursor.execute(f"SELECT JSON_EXTRACT(body,'$.closeout_ref') FROM {prefix}record "
                           "WHERE kind='research_session' AND record_key=%s AND revision=%s",
                           (record_key, revision))
            row = cursor.fetchone()
        require(row and row[0], "冻结任务版本没有结案回执")
        closeout_ref = json.loads(row[0])
        closeout = self.doc(closeout_ref)
        return closeout_ref, closeout["result_ref"], self.doc(closeout["result_ref"])

    def prefix_readback(self, cell, out):
        closeout_ref, publication_ref, publication = self.publication(cell["record_key"], cell["revision"])
        require(publication["run_id"] == cell["run_id"] and any(
            d.get("comparison_id") == cell["comparison_id"] and
            ref_hash(d.get("result_ref")) == out["result_sha256"] for d in publication["deliveries"]),
            "信号前缀证据未绑定当前比较结果")
        prefix_ref = next(r for r in publication["evidence_refs"] if Path(r["path"]).name == "prefixes.json")
        probes = self.doc(prefix_ref)
        cohort, role = out["formation"]["cohort"], cell["item_id"]
        if "formation_role_checks" in probes:
            detail = {"candidate_formation_count": probes["formation_role_checks"][cohort][role],
                      "distinct_membership_dates_full_task": probes["distinct_membership_dates"]}
        elif isinstance(probes[cohort], dict):
            detail = {"candidate_formation_count": len(probes[cohort][role]),
                      "first_date": probes[cohort][role][0], "last_date": probes[cohort][role][-1]}
        else:
            detail = {"constituent_prefix_sample_dates": probes[cohort]}
        out["prefix_readback"] = {"closeout_ref": closeout_ref, "publication_ref": publication_ref,
                                  "prefix_ref": prefix_ref, **detail}

    def etf_directory(self, ref):
        with ZipFile(BytesIO(self.blob(ref))) as packet:
            metadata = json.loads(packet.read("metadata.json"))
            master = packet.read("raw/master.zip")
            master_ref = metadata["source_versions"]["master.zip"]
            require(ref_hash(master_ref) == sha256(master).hexdigest(), "ETF 历史目录摘要不符")
            names = directory(BytesIO(master))
            return {"source_packet": ref, "master_ref": master_ref, "instruments": len(names),
                    "observed_dated_delistings": sum(bool(x["delist_date"]) for x in names),
                    "coverage": metadata["coverage"], "totals": metadata["totals"],
                    "limitations": metadata["limitations"]}

    def etf_open_probe(self, out):
        first = out["first_fill"]
        manifest = self.doc(out["manifest_ref"])
        root = Path(out["manifest_ref"]["path"]).parent
        ref = {"path": str(root / "targets.parquet"), "sha256": manifest["tables"]["targets"]["sha256"]}
        weights = [r["target_weight"] for r in self.table(ref)
                   if (r["formation_date"], r["ts_code"]) == (first["formation_date"], first["ts_code"])]
        require(len(weights) == 1, "ETF 首成交缺唯一冻结目标权重")
        with ZipFile(BytesIO(self.blob(out["formation"]["source_packet"]))) as packet:
            security = first["ts_code"] + ".zip"
            member = packet.read("raw/" + security)
            source = json.loads(packet.read("metadata.json"))["source_versions"][security]
            require(sha256(member).hexdigest() == source["sha256"], "ETF 行情成员摘要不符")
        days = {first[k].replace("-", "") for k in ("formation_date", "trade_date")}
        quotes = {row["trade_date"]: row for p, rs in read_pages(BytesIO(member)) if p["api"] == "fund_daily"
                  for row in rs if row["trade_date"] in days}
        formation_quote = quotes[first["formation_date"].replace("-", "")]
        trade_quote = quotes[first["trade_date"].replace("-", "")]
        close, opening = formation_quote["close"], trade_quote["open"]
        require(first["trade_date"] == min(r["trade_date"] for r in self.table(out["orders_ref"])),
                "ETF 样本首成交前已有未核委托")
        require(first["side"] == "buy" and opening == first["open"] and
                trade_quote["pre_close"] == close, "ETF 样本首成交与冻结行情口径不符")
        budget = weights[0] * manifest["identity"]["initial_cash"]
        quantity = int(budget / close // 100) * 100
        require(first["requested_quantity"] == quantity, "ETF 首单不能按形成收盘价复现")
        return {"target_ref": ref, "quote_member": source, "formation_quote": formation_quote,
                "opening_quote": trade_quote, "weight": weights[0], "allocation": budget,
                "close_sized_shares": quantity,
                "same_raw_open_sized_shares": int(budget / opening // 100) * 100,
                "same_slipped_open_sized_shares": int(budget / first["execution_price"] // 100) * 100,
                "two_open_worlds": [{"open": price, "fixed_shares": quantity,
                                     "same_open_shares": int(budget / price // 100) * 100}
                                    for price in (close * .96, close * 1.04)]}

    def stock_source(self, ref, samples):
        path = self.reader.resolve_ref(ref)
        require(path.stat().st_size == ref["bytes"], "股票冻结包字节数不符")
        account_checks = {}
        with ZipFile(path) as packet:
            metadata = json.loads(packet.read("metadata.json"))
            inventory = json.loads(packet.read("member_hashes.json"))
            for item, out in samples:
                first = out["first_fill"]
                formed, traded = (first[key][:10].replace("-", "") for key in ("formation", "trade_date"))
                name = "market/" + traded[:6] + ".parquet"
                member = packet.read(name)
                expected = inventory[name]
                digest = ref_hash(expected) if isinstance(expected, dict) else expected
                require(sha256(member).hexdigest() == digest, "股票冻结月行情 SHA 不符")
                columns = ["trade_date", "ticker", "close", "open", "pre_close", "min_buy_qty", "buy_qty_step",
                           "vol", "up_limit", "down_limit"]
                quotes = parquet.read_table(BytesIO(member), columns=columns, use_threads=False,
                                            filters=[("trade_date", "in", [formed, traded]),
                                                     ("ticker", "=", first["ts_code"])]).to_pylist()
                dates = {q["trade_date"]: q for q in quotes}
                require(len(quotes) == len(dates) == 2, "股票代表成交缺唯一冻结行情")
                close, market = dates[formed]["close"], dates[traded]
                require(first["raw_open_price"] == market["open"] and market["pre_close"] == close
                        and first["old_quantity"] == 0 and market["buy_qty_step"] == 100,
                        "股票代表成交与冻结行情或交易单位不符")
                manifest = self.doc(out["manifest_ref"])
                target = {"path": str(Path(out["manifest_ref"]["path"]).parent / "targets.parquet"),
                          "sha256": manifest["tables"]["targets"]["sha256"]}
                target_row = next(t for t in self.table(target, ["target_id", "target_weight", "requested_quantity"])
                                  if t["target_id"] == first["target_id"])
                budget = manifest["identity"]["initial_cash"] * target_row["target_weight"]
                require("20150801" <= traded < "20220429" and manifest["identity"]["cost"] == 1,
                        "股票代表核算只覆盖普通费率样本")
                slip = manifest["identity"]["slippage_bps"] / 10000

                def debit(quantity, price):
                    notional = quantity * price
                    return notional + max(notional * .001, 5.) + notional * .00002

                def affordable(reference):
                    quantity = math.floor(budget / reference / 100) * 100
                    while quantity and debit(quantity, reference * (1 + slip)) > budget + 1e-8:
                        quantity -= 100
                    return quantity

                quantity = affordable(close)
                require(quantity == first["requested_quantity"] == target_row["requested_quantity"],
                        "股票代表首单不能以开盘前价格复现")
                quantity_filled, fill_price = first["fill_quantity"], first["execution_price"]
                require(math.isclose(debit(quantity_filled, fill_price) - quantity_filled * fill_price,
                                     first["fee_cny"], abs_tol=1e-8), "股票代表首单实收费率不符")
                account_checks[item] = {
                    "comparison_id": out["comparison_id"], "result_sha256": out["result_sha256"],
                    "source_member": {"path": name, "sha256": digest, "bytes": len(member)},
                    "target_ref": target, "formation_close": close, "actual_open": market["open"],
                    "allocation": budget, "buy_slippage_bps": slip * 10000,
                    "sized_on_pre_open_reference": quantity,
                    "same_open_sized_including_fees_slip": affordable(market["open"]),
                    "two_open_worlds": [
                        {"open": price, "fixed_pre_open_shares": quantity, "same_open_shares": affordable(price)}
                        for price in (close * .96, close * 1.04)],
                }
        inventory_summary = {
            "source_packet": ref, "sessions": metadata["sessions"],
            "ordinary_share_entities": metadata["ordinary_share_entities"], "roster_status": metadata["roster_status"],
            "clock": metadata["clock"], "limitations": metadata["limitations"],
        }
        return inventory_summary, account_checks

    def guard_probe(self, digest):
        from types import SimpleNamespace

        source = self.blob({"sha256": digest}).decode("utf-8-sig")
        tree = ast.parse(source)
        tests = [node.test for node in ast.walk(tree) if isinstance(node, ast.If)
                 and "valuation_only" in ast.unparse(node.test) and "volume <=" in ast.unparse(node.test)
                 and "high" in ast.unparse(node.test) and "low" in ast.unparse(node.test)]
        require(len(tests) == 1, "冻结实现开盘保护表达式无唯一匹配")
        code = compile(ast.Expression(tests[0]), digest, "eval")
        checks = []
        for volume, high, low in ((10000, 10.1, 9.8), (0, 10.1, 9.8), (10000, 10., 10.)):
            fields = {"valuation_only": False, "pre_close": 10., "high": high, "low": low}
            quote = fields
            if digest == _T43_ACCOUNT_FULL_SESSION_BAR:
                quote = SimpleNamespace(**fields)
                quote.get = fields.get
            blocked = eval(code, {"__builtins__": {"bool": bool, "abs": abs, "float": float}},
                           {"quote": quote, "volume": volume, "op": 10., "opening_rejection": None})
            checks.append({"open": 10., "pre_close": 10., "full_day_volume": volume,
                           "full_day_high": high, "full_day_low": low, "blocked": blocked})
        require([r["blocked"] for r in checks] == [False, True, True],
                "冻结实现的全日量价反例未复现")
        return {"sha256": digest, "expression": ast.unparse(tests[0]), "fixed_open_worlds": checks}

    def account(self, cell, result, review, out):
        cid = cell["comparison_id"]
        role = cell["candidate_role"]
        rs = result.get("accounts") or {}
        if result.get("service_supersession"):
            verified_result, checked = read_active_replacement(
                cell["current_service_result"], result_ref=cell["result_ref"], comparison_id=cid,
                lane=LANE, task_id=cell["run_id"], original_plan_ref=cell["plan_ref"],
                original_review_refs=cell.get("current_service_review_refs", (cell.get("economic_review_ref"),)),
                store=self.reader.store,
            )
            book = checked["accounts"][role]
            bound = verified_result["service_supersession"]["account_refs"][role]
            service = checked["manifest"]
            out["service"] = {
                "run_id": service["run_id"], "environment": service["environment"],
                "build_sha256": service["build_sha256"], "artifact_ref": service["artifact_ref"],
                "verified_accounts": len(checked["accounts"]),
                "original_result_ref": checked["original_result_ref"],
                "opening_limitation": checked["qualification"].get("limitations", {}).get(
                    "opening_full_session_bar_lookahead"),
            }
            return book, {"manifest": bound["manifest_ref"], **bound["tables"]}
        book = rs.get(role)
        account_id = cell.get("candidate_normal_id") or (book or {}).get("account_id")
        require(account_id, "当前交付无可绑定候选普通账户")
        refs = {Path(r["path"]).stem: r for r in review.get("account_refs", [])
                if Path(r.get("path", "")).parent.name == account_id}
        if book is None:
            require(refs.get("manifest"), "旧回执无普通账户清单")
            m = self.doc(refs["manifest"])
            book = {"account_id": account_id, "identity": m["identity"],
                    "manifest_sha256": refs["manifest"]["sha256"]}
        require(book["account_id"] == account_id, "候选普通账户与冻结范围不符")
        if "manifest" not in refs:
            root = Path(cell["account_root"]) / "accounts" / account_id
            refs["manifest"] = {"path": str(root / "manifest.json"), "sha256": book["manifest_sha256"]}
            for key, descriptor in self.doc(refs["manifest"])["tables"].items():
                refs[key] = {"path": str(root / descriptor["file"]), "sha256": descriptor["sha256"]}
        return book, refs

    def opening_book(self, manifest, refs, out):
        kind = "fills" if "fills" in manifest["tables"] else "orders"
        require(kind in manifest["tables"], "原账户为无普通交易表的工程或历史夹具")
        ref = table_ref(manifest, refs, kind)
        orders = self.table(ref)
        require(len(orders) == manifest["tables"][kind]["rows"], "候选普通订单表行数错误")
        out["orders_ref"] = ref
        out["order_rows"] = len(orders)
        submitted = [r for r in orders if r.get("requested_quantity")]
        out["nonzero_orders"] = len(submitted)
        out["full_day_guard_rejections"] = sum(r.get("reason") == "conservative_daily_bar_guard"
                                               for r in submitted)
        opened = [r for r in submitted if r.get("fill_quantity")]
        out["nonzero_fills"] = len(opened)
        if "execution_contract" in manifest["tables"]:
            contract_ref = table_ref(manifest, refs, "execution_contract")
            rows = self.table(contract_ref)
            require(len(rows) == 1, "执行合同表无唯一行")
            out["execution_contract"] = row_value(rows[0])
            out["execution_contract_ref"] = contract_ref
        if not opened:
            return orders, kind
        first = opened[0]
        formation = first.get("formation_date", first.get("formation"))
        out["first_fill"] = row_value(first)
        out["first_fill_formed_before_execution"] = bool(formation and formation < first["trade_date"])
        raw_open = first.get("open", first.get("raw_open_price"))
        if raw_open and first.get("execution_price"):
            out["first_fill_open_slippage_bps"] = (first["execution_price"] / raw_open - 1) * 10000
        return orders, kind

    @lru_cache(maxsize=12)
    def legacy_route(self, period, bridge, provider):
        period_text = self.blob({"sha256": period}).decode("utf-8-sig")
        bridge_text = self.blob({"sha256": bridge}).decode("utf-8-sig")
        require("original_account=engine_ref['sha256']" in period_text and
                "'account_code_ref':engine_ref" in period_text and
                "load_account_engine(self.config['account_code_ref']" in bridge_text and
                "self.engine.replay(" in bridge_text,
                "原行情回放入口没有绑定原账户实现")
        if provider:
            text = self.blob({"sha256": provider}).decode("utf-8-sig")
            require("self.engine.replay(" in text and "open_target_policy=policy" in text,
                    "旧恢复入口没有绑定原同开盘定量")

    def dated_legacy(self, manifest, refs, out):
        identity = manifest["identity"]
        source_ids = identity.get("sources", {})
        contract = out.get("execution_contract", {})
        engine_src = identity.get("computation_files", {}).get("markets/trend_account.py")
        if engine_src == _TREND_FULL_SESSION_BAR and not contract.get("opening_guard"):
            out["opening_source"] = self.source(engine_src)
        elif source_ids.get("original_account") == _T43_ACCOUNT_FULL_SESSION_BAR and (
                contract.get("engine_version") in ("trend_cash_share_v2_decimal", "trend_cash_share_v3_open_target")
                and not contract.get("opening_guard")):
            period = source_ids["period_provider"]
            bridge = source_ids["original_bridge"]
            provider = source_ids.get("legacy_period_provider")
            self.legacy_route(period, bridge, provider)
            out["opening_source"] = {**self.source(_T43_ACCOUNT_FULL_SESSION_BAR),
                                     "period_provider_sha256": period,
                                     "original_bridge_sha256": bridge,
                                     "legacy_provider_sha256": provider}
        if "opening_source" not in out:
            return
        out["hard_opening"] = bool(out["nonzero_fills"] or out["full_day_guard_rejections"])
        out["same_open_sizing_contract"] = contract.get("engine_version") == "trend_cash_share_v3_open_target"
        out["market_quote_sha256"] = source_ids.get("quotes")
        if out["same_open_sizing_contract"]:
            policy = json.loads(contract["open_target_policy_json"])
            out["fixed_universe"] = {"count": len(policy["symbol_order"]), "symbols": policy["symbol_order"],
                                     "historical_coverage": "unknown"}
            if out.get("first_fill", {}).get("side") == "buy":
                first = out["first_fill"]
                ref = table_ref(manifest, refs, "targets")
                matches = [r for r in self.table(ref, ["formation_date", "ts_code", "target_weight"])
                           if (r["formation_date"], r["ts_code"]) == (first["formation_date"], first["ts_code"])]
                if len(matches) == 1:
                    weight = matches[0]["target_weight"]
                    initial_cash = identity["initial_cash"]
                    opening = first["open"]
                    request = math.floor(weight * initial_cash / opening / 100) * 100
                    if request > 0 and request == first["requested_quantity"]:
                        out["same_open_first_fill"] = {"target_ref": ref, "weight": weight, "open": opening,
                                                       "cash_before_first_fill": initial_cash,
                                                       "requested": request,
                                                       "opening_4pct_up_requested":
                                                           math.floor(weight * initial_cash / (opening * 1.04) / 100) * 100}

    def historical(self, cell, result, plan, out):
        prior = self.history["rows"].get(cell.get("item_id"))
        if not prior or not result.get("signed_service"):
            return
        binding = result["signed_service"]
        env_ref = binding["envelope_ref"]
        envelope = self.doc(env_ref)["manifest"]
        frozen = plan.get("delivery_contract", {}).get("base_provider", {}).get("config", {}).get("definition_ref")
        if (ref_hash(frozen) != prior["definition_sha256"] or
                plan.get("strategy_keys", {}).get(cell["item_id"]) != prior["mechanism"]):
            return
        definition = self.doc(frozen)
        require(envelope["task_id"] == cell["run_id"], "历史复核回执任务身份不同")
        require(envelope["artifact_ref"]["sha256"] == ref_hash(binding["artifact_bundle_ref"]),
                "历史账户、回执和归档未闭合")
        require(any((a.get("computation_id") or a.get("account_id")) == out["account_id"]
                    for a in envelope["accounts"]), "既有复核回执无候选普通账户")
        if cell["cohort"] == "continuous":
            original = prior["receipt"]
        else:
            original = self.history["annual_receipts"][str(prior["round"])].get(cell["cohort"], {})
            if ref_hash(original.get("envelope")) != ref_hash(env_ref):
                return
        if any(envelope.get(key) != original.get(key) for key in ("run_id", "build_sha256")):
            return
        if envelope["artifact_ref"]["sha256"] != original.get("archive_sha256"):
            return
        require(any(k in definition for k in ("arms", "strategies", "candidates", "signals", "roles")),
                "冻结定义未见策略角色")
        evidence = {"summary_ref": self.history_ref, "item": cell["item_id"], "definition_ref": frozen,
                    "mechanism": prior["mechanism"], "receipt": original, "envelope_ref": env_ref,
                    "universe": prior["universe"], "U4": prior["U4"], "U6": prior["U6"], "U7": prior["U7"]}
        if cell["item_id"] == "TS88-09":
            evidence["prefix_reference"] = local_ref(HARDCODE)
            evidence["opening_reference"] = local_ref(TS88)
        out["historical_reaudit"] = evidence

    def formed(self, cell, result, plan, review, manifest, orders, kind, out):
        study = self.doc(result["study_ref"])
        identity = manifest["identity"]
        role, cohort = identity["role"], identity["cohort"]
        require(study["task_id"] == cell["run_id"] and role == cell["item_id"] and
                identity["scenario"] == "normal" and
                {"role": role, "cohort": cohort, "scenario": "normal"} in study["accounts"],
                "冻结研究定义未绑定普通账户")
        require(all(ref_hash(study.get(k)) == ref_hash(plan.get(k))
                    for k in ("strategy_ref", "formation_ref", "market_ref")) and
                ref_hash(result["study_ref"]) == ref_hash(plan["study_ref"]), "计划与服务研究引用不同")
        strategy = self.doc(study["strategy_ref"])
        execution = study["source_execution"]
        formation = self.doc(study["formation_ref"])
        runtime = self.doc(study["market_ref"])
        protocol = self.doc(plan["protocol_ref"])
        definition = execution["definition_ref"]
        self.doc(definition)
        require(identity["definition"] == ref_hash(definition) and
                identity["targets"] == ref_hash(formation["targets"]) and
                identity["runtime"] == ref_hash(study["market_ref"]) == ref_hash(execution["runtime_ref"]),
                "候选账户源、定义或冻结目标的版本不符")
        found = None
        for ref in review.get("evidence_refs", []):
            if Path(ref.get("path", "")).name == "verified.json":
                receipt = self.doc(ref)
                if receipt.get("run_id") == result["run_id"]:
                    found = ref, receipt
                    break
        require(found, "当前候选普通账户缺同一作业的已验回执")
        receipt_ref, receipt = found
        attested = [a for a in receipt["accounts"] if a["role"] == role and a["cohort"] == cohort
                    and a["scenario"] == "normal" and a["computation_id"] == out["account_id"]]
        require(len(attested) == 1 and receipt["artifact"] == result["artifact_ref"] and
                receipt["formation_authenticated"] is True and result["qualification"]["formation_authenticated"] is True,
                "服务回执、形成级别或普通账户身份不同")
        attested_ref = next(t for t in attested[0]["tables"] if t["name"] == kind + ".parquet")
        service_orders = self.table(attested_ref)
        require(service_orders == orders, "归档候选普通订单与服务验回订单逐行不符")
        source_hash = ref_hash(runtime.get("packet"))
        require(source_hash and source_hash == protocol["source_sha256"],
                "冻结市场目录与研究合同源不符")
        out["service"] = {"run_id": receipt["run_id"], "environment": receipt["scope"],
                          "build_sha256": receipt["build_sha256"], "artifact_ref": receipt["artifact"],
                          "verified_ref": receipt_ref, "order_ref": attested_ref,
                          "formation_basis": receipt["qualification"]["basis"],
                          "orders_equal": len(orders)}
        out["formation"] = {"study_ref": result["study_ref"], "strategy_ref": study["strategy_ref"],
                            "market_ref": study["market_ref"], "target_ref": formation["targets"],
                            "definition_ref": definition, "protocol_ref": plan["protocol_ref"],
                            "source_packet": runtime["packet"], "cohort": cohort}
        contract = study["formation_contract"]
        if contract == "trend_round":
            require(execution["opening_policy"] == "trend_observed_open_v1" and
                    out.get("execution_contract", {}).get("opening_guard") == "service_supplied",
                    "ETF 已验普通账未使用开盘观察合同")
            require(role in strategy["candidates"], "ETF 候选未列入冻结策略")
            provider = strategy.get("python_sources", {})
            sources = {k: v for k, v in provider.items()
                       if k == role or k.endswith(("dynamic_etf.py", "dynamic_etf_execution.py"))}
            if not sources:
                sources = provider
            for ref in sources.values():
                self.blob(ref)
            out["formation"].update(source_refs=sources, opening_policy=execution["opening_policy"],
                                    universe="dynamic_etf", directory_vintage="current_supplier_history")
        elif contract == "trend_stock_round_v1":
            source = strategy["roles"][role]
            self.blob({"sha256": source["source_sha256"]})
            require(execution["opening_clock"] == "pre_open_v2" and
                    execution["opening_policy"] == "trend_stock_round_v1" and manifest["audit"].get("sized_sessions", 0),
                    "股票已验普通账未通过独立盘前定量核账")
            out["formation"].update(opening_policy=execution["opening_clock"], universe="dynamic_stock",
                                    boards=runtime.get("boards"), source=source,
                                    sized_orders=manifest["audit"]["sized_orders"],
                                    directory_vintage="current_supplier_history")
        else:
            raise ValueError(f"未识别形成合同 {contract}")
    def cell(self, cell):
        cid, role = cell["comparison_id"], cell["candidate_role"]
        out = {"comparison_id": cid, "result_sha256": ref_hash(cell.get("result_ref")),
               "cohort": cell["cohort"], "delivery_status": cell["status"], "role": role}
        try:
            result = self.doc(cell["result_ref"])
            require(result.get("delivery_comparison_id", cid) == cid, "结果比较号与冻结范围不符")
            out["result_verified"] = True
            if result.get("status") == "blocked" or cell["status"] != "completed":
                out["blocked_reason"] = result.get("reason", "原交付无完成账户")
                return out
            review = self.doc(cell["economic_review_ref"])
            require(review.get("comparison_id", cid) == cid, "复盘比较号与冻结范围不符")
            plan = self.doc(cell["plan_ref"]) if cell.get("plan_ref") else {}
            book, refs = self.account(cell, result, review, out)
            mref = refs["manifest"]
            manifest = self.doc(mref)
            identity = manifest["identity"]
            require(mref["sha256"] == book["manifest_sha256"] and identity == book["identity"] and
                    manifest["audit"]["status"] == "passed", "清单身份或审计与候选普通账不符")
            window = identity.get("account_window")
            require(not window or (window["start"], window["end"]) == (cell["start"], cell["end"]),
                    "候选普通账户窗口不符")
            out.update(account_id=book["account_id"], manifest_ref=mref, engine=identity.get("engine"),
                       initial_cash=identity.get("initial_cash"), manifest_verified=True)
            orders, kind = self.opening_book(manifest, refs, out)
            if (out.get("service", {}).get("opening_limitation") or {}).get("status") == "confirmed":
                proof = out["service"]["opening_limitation"]
                original = self.doc(out["service"]["original_result_ref"])
                account = original["accounts"][role]["identity"]
                digest = (account.get("sources", {}).get("original_account") or
                          account.get("computation_files", {}).get("markets/trend_account.py"))
                require(digest in proof["proof_sha256"] and
                        digest in (_TREND_FULL_SESSION_BAR, _T43_ACCOUNT_FULL_SESSION_BAR),
                        "签回账户的原候选角色未绑定前视实现")
                out["opening_source"] = self.source(digest)
                out["hard_opening"] = bool(out["nonzero_fills"] or out["full_day_guard_rejections"])
            elif not result.get("study_ref"):
                self.dated_legacy(manifest, refs, out)
            if result.get("signed_service"):
                self.historical(cell, result, plan, out)
            if result.get("study_ref"):
                self.formed(cell, result, plan, review, manifest, orders, kind, out)
                self.prefix_readback(cell, out)
                out["formed_verified"] = True
        except (KeyError, StopIteration, OSError, RuntimeError, ValueError, OperationalError) as exc:
            out["blocked_reason"] = f"{type(exc).__name__}: {exc}"
        return out


def strategy_verdict(strategy, cells):
    old = strategy.get("lookahead") or {}
    previous = old.get("status")
    confirmed = [c for c in cells if c.get("hard_opening")]
    old_bound = [c for c in cells if c.get("historical_reaudit")]
    formed = [c for c in cells if c.get("formed_verified")]
    blocked = [c["comparison_id"] for c in cells if c.get("blocked_reason")]
    status, badge, affected = LIMITED, "审计受限", []
    reason = f"已读回 {sum(bool(c.get('result_verified')) for c in cells)}/{len(cells)} 份当前结果，"
    reason += f"验回 {sum(bool(c.get('manifest_verified')) for c in cells)} 份候选普通账户清单。"
    if old_bound and previous in (PATCH, SURVIVOR):
        status, badge = previous, old["badge"]
        affected = [c["comparison_id"] for c in old_bound]
        reason += f"原复核与 {len(old_bound)} 格冻结定义及服务归档一致。"
        if previous == PATCH:
            reason += old.get("detail", "")
        else:
            reason += "历史固定名册的同期全市场覆盖未知，原复核保留已暴露窗口限制。"
    elif confirmed:
        status, badge = BAD, "不可用 · 开盘全日量价前视"
        affected = [c["comparison_id"] for c in confirmed]
        num = sum(c["full_day_guard_rejections"] for c in confirmed)
        reason += f"{len(confirmed)} 格当前普通账按历史开盘模拟读取当日全日高低价或成交量。"
        same_open = sum(bool(c.get("same_open_sizing_contract")) for c in confirmed)
        if same_open:
            badge = "不可用 · 开盘同价定量及全日量价"
            samples = sum(bool(c.get("same_open_first_fill")) for c in confirmed)
            reason += f"其中 {same_open} 格还用开盘价及开盘市值确定委托量，{samples} 格首单可按原价和目标复现。"
        reason += f"记录 {num} 笔日线保护拒绝，该理由可由多项条件触发。净收益影响未估计。"
    elif formed and len(formed) == len(cells):
        status, badge = CLEAN, "经核去偏 · 动态历史池"
        etf = formed[0]["formation"]["universe"] == "dynamic_etf"
        reason += f"{len(formed)} 格均绑定冻结策略、历史目录、普通账户及从服务验回的订单。"
        reason += ("ETF 历史池含已退出基金，收盘定量后用开盘观察合同撮合。"
                   if etf else "股票历史池含已退市载体，盘前委托数量由独立核账复核。")
        reason += "结案前缀记录已绑定当前结果。认证范围为已冻结数据及账户，供应商历史首发版本和真实开盘深度待证。"
    else:
        reason += "形成或执行时点证据尚不足以判定本策略当前账户。"
    return {"strategy_id": strategy["id"], "item_id": strategy["item_id"],
            "status": status, "badge": badge, "reason": reason,
            "previous_status": previous, "affected_comparisons": affected, "blocked_comparisons": blocked,
            "evidence": cells}


def representative_probes(audit, pairs):
    examples = {}
    broken = {}
    full_bar_sources = {r["opening_source"]["sha256"] for _, r in pairs if r.get("hard_opening")}
    for source in sorted(full_bar_sources):
        try:
            examples[source] = audit.guard_probe(source)
        except (KeyError, OSError, RuntimeError, ValueError) as exc:
            broken[source] = str(exc)
    pairs_by_item = {cell.get("item_id"): result for cell, result in pairs if cell["cohort"] == "continuous"}
    sample = pairs_by_item.get("TS89-01")
    if sample and sample.get("formed_verified"):
        examples["dynamic_etf_universe"] = audit.etf_directory(sample["formation"]["source_packet"])
        for item in ("TS89-01", "TS90-01", "TS91-01", "TS92-01", "TS93-01"):
            current = pairs_by_item.get(item, {})
            if not current.get("formed_verified") or not current.get("first_fill"):
                continue
            try:
                probe = audit.etf_open_probe(current)
                examples[item] = {"comparison_id": current["comparison_id"],
                                  "result_sha256": current["result_sha256"], **probe}
            except (KeyError, OSError, RuntimeError, ValueError) as exc:
                broken[item] = str(exc)
    stock = [(item, pairs_by_item[item]) for item in ("TS94-01", "TS103-01")
             if pairs_by_item.get(item, {}).get("formed_verified")]
    if stock:
        try:
            examples["dynamic_stock_universe"], checks = audit.stock_source(
                stock[0][1]["formation"]["source_packet"], stock)
            examples.update(checks)
        except (KeyError, OSError, RuntimeError, ValueError) as exc:
            broken["dynamic_stock"] = str(exc)
    ts88 = pairs_by_item.get("TS88-09")
    if ts88 and ts88.get("historical_reaudit"):
        summary = json.loads((REPO / TS88).read_bytes())
        check = summary["opening_clock"]
        require(ts88["first_fill"] == check["first_order"], "TS88 已回读首单与历史核账不符")
        examples["TS88-09"] = {"comparison_id": ts88["comparison_id"],
                               "result_sha256": ts88["result_sha256"], "reference": local_ref(TS88),
                               **check, "historical_signal_prefix_weights": 25085}
    return examples, broken


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--sample", nargs="+", help="Inspect named strategies and print JSON")
    parser.add_argument("--supplement-probes", action="store_true",
                        help="Rebuild representative probes from exact account readback already written")
    parser.add_argument("--retry-blocked", action="store_true",
                        help="Retry cells with incomplete readback from the same frozen scope")
    args = parser.parse_args()
    raw = (HERE / "scope.json").read_bytes()
    scope = json.loads(raw)
    require(scope["lane"] == LANE, "审计范围不是趋势线")
    strategies = [s for s in scope["strategies"] if not args.sample or s["item_id"] in args.sample]
    members = {s["id"] for s in strategies}
    relevant = [c for c in scope["comparisons"] if c["candidate_id"] in members]
    require(args.sample or len(relevant) == len(scope["comparisons"]), "审计范围存在未绑定策略的比较")
    audit = Audit()
    prior = {}
    if args.supplement_probes or args.retry_blocked:
        output = HERE / "timing.json"
        result = json.loads(output.read_bytes())
        require(result["scope_sha256"] == sha256(raw).hexdigest(), "代表复核范围已改变")
        results = {row["comparison_id"]: row for group in result["rows"] for row in group["evidence"]}
        require(set(results) == {cell["comparison_id"] for cell in relevant}, "代表复核范围不完整")
        require(all(results[cell["comparison_id"]]["result_sha256"] == ref_hash(cell["result_ref"])
                    for cell in relevant), "代表复核结果摘要不符")
        if args.supplement_probes:
            result["representative_probes"], result["probe_limits"] = representative_probes(
                audit, [(c, results[c["comparison_id"]]) for c in relevant])
            for row, strategy in zip(result["rows"], strategies, strict=True):
                require(row["strategy_id"] == strategy["id"], "策略范围顺序已改变")
                row.update(strategy_verdict(strategy, row["evidence"]))
            write_result(result)
            return
        prior = {cid: entry for cid, entry in results.items() if not entry.get("blocked_reason")}
    evidence = defaultdict(list)
    pairs = []
    counts = Counter({key: 0 for key in (
        "result_verified", "manifest_verified", "hard_opening", "historical_reaudit", "formed_verified",
        "blocked_reason", "same_open_sizing_contract", "same_open_first_fill", "full_day_guard_rejections")})
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = [c for c in relevant if c["comparison_id"] not in prior]
        batches = [pending[offset:offset + 64] for offset in range(0, len(pending), 64)]
        retry = (entry for batch in pool.map(audit.batch, batches) for entry in batch)
        for index, cell in enumerate(relevant, 1):
            observed = prior[cell["comparison_id"]] if cell["comparison_id"] in prior else next(retry)
            evidence[cell["candidate_id"]].append(observed)
            pairs.append((cell, observed))
            for key in counts.keys() - {"full_day_guard_rejections"}:
                counts[key] += bool(observed.get(key))
            if observed.get("hard_opening"):
                counts["full_day_guard_rejections"] += observed["full_day_guard_rejections"]
            if index % 100 == 0:
                print(f"{index}/{len(relevant)} {dict(counts)}", flush=True)
    rows = [strategy_verdict(s, evidence[s["id"]]) for s in strategies]
    probes, probe_limits = representative_probes(audit, pairs)
    result = {
        "source_revision": scope["source_revision"], "scope_sha256": sha256(raw).hexdigest(),
        "coverage": {"strategies": len(strategies), "comparisons": len(relevant), **counts,
                     "strategy_status": dict(Counter(s["status"] for s in rows))},
        "boundary": "冻结结果、候选普通账、服务回执和历史来源的只读取证。未运行新账户、未更改生产状态。",
        "representative_probes": probes, "probe_limits": probe_limits,
        "rows": rows,
    }
    if args.sample:
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    else:
        write_result(result)


def write_result(result):
    data = (json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()
    (HERE / "timing.json").write_bytes(data)
    print(result["coverage"], sha256(data).hexdigest(), flush=True)


if __name__ == "__main__":
    main()
