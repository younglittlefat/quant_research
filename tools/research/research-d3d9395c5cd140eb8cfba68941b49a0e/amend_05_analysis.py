"""Add concrete two-sector downside interpretation before first economic review."""
from pathlib import Path

from quant_research.adapters.storage import read_json, write_json

root = Path.cwd().resolve()
path = root / "reports/research-d3d9395c5cd140eb8cfba68941b49a0e/candidates/AER243-05/analysis.json"
analysis = read_json(path)
assert "本项专属判断：" not in analysis["decision"]
analysis["decision"] += (
    " 本项专属判断：546个形成日中消费的估计下行损失较小503日、医疗43日；"
    "普通新规则段消费均重13.339%对固定各半12.352%，医疗11.446%对12.297%。"
    "医疗载体本身净损益-2600.19元，候选相对控制的医疗贡献差+379.44元，"
    "消费贡献差仅+20.05元，说明当前相对改善主要与少配亏损更重的医疗同时发生，"
    "不能认作半方差未来预测力。三情景虽均胜同资产固定各半且20bps未反向，"
    "相对真实Base却为-4.064/-0.064/-3.812个百分点；"
    "普通波动6.953%略高于控制6.924%，最大回撤-11.513%只比控制-11.574%浅0.061个百分点，"
    "保护作用不足以主张稳定减险。普通现金75.215%与控制75.351%近似，"
    "总成交110对101笔、费用913.15对855.94元，增益已计费但幅度小。"
    "对固定控制目标事件10、有效成交事件8、设计功效60.389%，均不足原12/80%资格。"
    " 最小重开条件是独立事前封存两个行业的首发收益、无负样本处理与开盘可成交量，"
    "不调63日半方差公式，在同cohort固定各半、旧收盘位置规则和真实Base三情景中"
    "逐次核对实际消费/医疗整手变化；只有净收益、波动及回撤同时改善并通过原事件、"
    "42活动日、80%功效及PIT/容量门，才可重新评估。"
)
write_json(path, analysis)
