"""Correct buy-only count in the frozen AER243-04 partial review without rewriting it."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN / "candidates/AER243-04"
OUT = ART / "candidates/AER243-04/evaluation"
TID = "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT"
old = read_json(REPORT / "partial-native-summary.json")
store = RunStore(OUT / "run")
rows = []
for row in old["rows"]:
    tables, manifest = store.load_account(row["account_id"], required=True)
    shares = tables["order_ledger"].filled_shares
    buys = int(shares.gt(0).sum())
    sells = int(shares.lt(0).sum())
    total = int(shares.ne(0).sum())
    assert buys == row["filled_orders"] and buys + sells == total
    rows.append({
        "role": row["role"], "account_id": row["account_id"], "buy_fills": buys,
        "sell_fills": sells, "total_fills": total,
        "manifest_ref": row["manifest_ref"],
    })
write_json(REPORT / "partial-fill-errata.json", {
    "rows": rows,
    "scope": "Signed native filled_shares: gt(0) buys, lt(0) sells, ne(0) total. Frozen partial-native-summary filled_orders field counted buys only.",
})
lines = [
    "# AER243-04 原部分复盘成交笔数更正", "",
    "原 review-initial-failure.md 表中的“成交笔数”与 partial-native-summary.json 的 filled_orders 实际使用"
    " filled_shares>0，只表示**买入笔数**。原文、原账户及中央初始复盘保持冻结，以下为原生订单账重读后的买入、卖出和非零总成交。"
    "费用、收益、风险与参与结论不因本口径更正而重算。", "",
    "|原角色|买入笔数|卖出笔数|非零总成交笔数|", "|---|---:|---:|---:|",
]
for row in rows:
    lines.append(f"|{row['role']}|{row['buy_fills']}|{row['sell_fills']}|{row['total_fills']}|")
lines += [
    "", "只有完整修复比较才能对候选与固定对照三情景的总成交和费用作有效对比；"
    "原失败固定对照普通仍是545日十年债持有、0次新规则买入，不能因总成交更正而视为符合 new_trade。",
]
(REPORT / "partial-fill-errata.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
trial = ledger.status()["state"]["trials"][TID]
assert trial["status"] == "blocked" and not trial["reflection"]["pending"]
prior = trial["reflection"]
ref = session.reference(REPORT / "partial-fill-errata.md")
json_ref = session.reference(REPORT / "partial-fill-errata.json")
assert ref not in prior["learning_refs"]
explanation = (
    "Initial partial review's filled_orders were buy fills only; signed-order recheck separates buys, sells "
    "and total nonzero fills for all seven preserved paths. Returns, fees and implementation failure unchanged."
)
ledger.reflect({
    **prior,
    "trial_id": TID,
    "observed": prior["observed"] + " Erratum: " + explanation,
    "explanation": prior["explanation"] + " Erratum: " + explanation,
    "memory_application": prior["memory_application"] + " Erratum: " + explanation,
    "failure_boundary": prior["failure_boundary"] + " Total fills are in partial-fill-errata.md, not the original buy-only column.",
    "learning_refs": prior["learning_refs"] + [ref, json_ref],
})
progress = session.task_progress(ledger)
write_json(ART / "progress.json", progress)
print(json.dumps({"rows": rows, "N": progress["N"], "M": progress["M"], "R": progress["R"]}, ensure_ascii=False))
