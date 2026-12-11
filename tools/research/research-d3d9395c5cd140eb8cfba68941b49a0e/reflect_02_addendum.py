"""Add a specific learning ref to the frozen AER243-02 central reflection."""
from pathlib import Path
import json

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN / "candidates" / "AER243-02"
TID = "AER243-FINANCIAL_UNPRICED_ATTENTION-DEVELOPMENT"
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
old = ledger.status()["state"]["trials"][TID]["reflection"]
assert old and not old.get("pending")
ref = session.reference(REPORT / "decision-addendum.md")
assert ref not in old.get("learning_refs", [])
explanation = (
    "银行净贡献差+899.67元、券商-725.96元，银行均重升、券商降；三情景胜精确父且普通波动/回撤改善，"
    "但仅支持此期少配券商、多配银行的描述性改善，不识别未计价注意力预测力。"
    "普通有效成交11次、功效7.558%，普通和T+2不胜Base。"
)
ledger.reflect({
    **old,
    "trial_id": TID,
    "observed": old["observed"] + " 补充：" + explanation,
    "explanation": old["explanation"] + " 补充：" + explanation,
    "memory_application": old["memory_application"] + " Addendum: " + explanation,
    "next_action": (
        "Preserve frozen 02; reopen only on an independently prespecified first-vintage 63/20 price-volume sample "
        "with T+1/T+2 opening capacity, actual conditional fills, old information parent, fixed-half and Base "
        "nine-account comparisons and original event, power, return and risk gates."
    ),
    "failure_boundary": (
        "Same-period sector-weight, risk-cap, cash, round-lot and cost changes confound the proposed unpriced-attention "
        "mechanism; three-scenario parent improvement is not standalone predictive proof."
    ),
    "learning_refs": old.get("learning_refs", []) + [ref],
})
progress = session.task_progress(ledger)
write_json(ART / "progress.json", progress)
print(json.dumps({"N": progress["N"], "M": progress["M"], "R": progress["R"]}, ensure_ascii=False))
