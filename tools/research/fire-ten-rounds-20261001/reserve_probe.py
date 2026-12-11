"""Read original FIRE53-05 accounts; explain the native reserve flag without reruns."""
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
NAME = "fire-ten-rounds-20261001"
RUN = "research-41468a318fe14560a5a9fbc754ffa919"
CHILD = Path("D:/git/quant-research-fire-ten-20261001-05")
SESSION = CHILD / "artifacts/research-sessions" / RUN
RESULT = SESSION / "campaign/bank_fire_cashflow/items/FIRE53-05/result.json"
SOURCE = ROOT / "src/quant_research/markets/cash_account.py"


def main():
    result = read_json(RESULT)
    cache = RunStore(SESSION / "campaign/_accounts")
    output = ROOT / "artifacts" / NAME / "round-06-reserve-probe.json"
    report = ROOT / "reports" / NAME / "round-06-reserve-addendum.md"
    receipt = report.parent / "receipts/round-06-reserve-addendum-archive.json"
    assert not output.exists() and not report.exists() and not receipt.exists()
    rows = []
    for role in ("candidate_withdrawal", "candidate_withdrawal_cost"):
        ref = result["accounts"][role]
        book, manifest = cache.load_account(ref["account_id"], ref["identity"], required=True)
        daily = book["daily_equity"]
        bad = daily.loc[daily["reserve_breach"].astype(bool)]
        selected = {}
        for table in ("daily_equity", "orders", "corporate_actions", "accounting"):
            data = book[table].copy()
            dates = data["trade_date"].astype(str).str[:10]
            view = data.loc[(dates >= "2024-06-28") & (dates <= "2024-07-10")].copy()
            view["trade_date"] = view["trade_date"].astype(str)
            for column in view.select_dtypes(include=["datetime", "datetimetz"]).columns:
                view[column] = view[column].astype(str)
            selected[table] = view.to_dict("records")
        assert len(bad) == 6
        assert bad["trade_date"].astype(str).str[:10].tolist() == [
            "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05", "2024-07-08", "2024-07-09"]
        rows.append({"role": role, "account_ref": ref, "native_reserve_breach_days": len(bad), "window": selected})
    source = SOURCE.read_text(encoding="utf-8")
    formula = '"reserve_breach": bool(withdrawal and cash < max(0., reserve-monthly_due)-1e-6)'
    assert formula in source
    write_json(output, {"run_id": RUN, "candidate": "FIRE53-05", "method": "native accounts read only; no rerun or evaluator change", "result_ref": reference(RESULT), "engine_ref": reference(SOURCE), "native_formula": formula, "accounts": rows})
    raw = reference(output)
    report.write_text(f'''# 第6轮前置补注：FIRE53-05的储备旗标与现金衔接

这是对[原前置建议](round-06-guidance.md)的增补。父直接读取FIRE53-05普通/双费提款原账，未重跑、未更改公式、门槛或资格。原账与源码诊断原件SHA：`{raw["sha256"]}`，路径`artifacts/{NAME}/round-06-reserve-probe.json`。

两提款情景的原生`reserve_breach`均为6天：2024年7月2、3、4、5、8、9日。源码`cash_account.py`按日终现金判定，但阈值为`max(0, reserve - monthly_due)`，不是每天固定8万元；7月1日当月应付3468元，当日阈值76532元，现金79142.09元（普通）并未触发；7月2日应付归零、阈值回到8万元，同一余额才触发。应保留原6天，不把它改写成固定8万元的日终短缺天数。

普通情景6月28日现金103835.36元。7月1日再平衡净买约19644元，费税1581.26元，收盘前余额82610.09元，随后提款3468元，日终79142.09元。7月4日003040实付501.60元，余额79643.69元；7月10日603227实付1450元，余额81093.69元，旗标消失。双费情景同六日，7月2/3余额78989.69元，7月4至9日79491.29元。六个触发日均无订单、无新增强卖、无未付提款。

7月1日确有603227停牌退出未成交，但不能据此独断归因为停牌，也不能把短缺直接归因于发行人的经营现金质量。改进必须在既有来源、60交易日政策日历与原合同内明确实际经济动作，例如对已知提款留出可执行预算；单纯新增诊断不算候选，不得改公共现金引擎、月度提款程序、储备定义或科学门。金额路径和停牌因果仍需同池、同仓位规则的必要对照。已知这六日是旧窗探索信息，不能再作为独立未来确认。

`reserve_refill`在月初按交易前现金发起，买单现金上限保留8万元；股息在收盘入账、随后提款，最后才计算上述旗标。策略目标预算与月度提款衔接是可研究的问题，原生执行顺序与评价器保持。不得通过只针对这六日的补丁或阈值调整宣称新机制。
''', encoding="utf-8")
    refs = [raw, reference(report), reference(Path(__file__)), reference(SOURCE), reference(RESULT)]
    store = CentralStore()
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref["sha256"] for ref in refs)
    write_json(receipt, {"refs": refs, "archive": archived, "NAS_readback": True, "no_account_rerun": True})
    store.archive_evidence([reference(receipt)], ROOT)
    store.resolve(reference(receipt)["sha256"])
    print("reserve probe and addendum archived; both native six-day counts preserved", flush=True)


if __name__ == "__main__":
    main()
