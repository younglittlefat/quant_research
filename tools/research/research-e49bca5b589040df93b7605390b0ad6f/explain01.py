"""Check why negative covariance days exceed positive gold target days."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import read_json, write_json

root = Path.cwd().resolve()
run = 'research-e49bca5b589040df93b7605390b0ad6f'
art = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
folder = art / 'candidates/AER240-01'
receipt = pd.read_parquet(folder / 'target-receipt-information.parquet')
receipt['formation_date'] = pd.to_datetime(receipt.formation_date)
receipt = receipt.loc[receipt.risk_ready].set_index('formation_date')
base = pd.read_parquet(folder / 'evaluation/targets-deployed.parquet')
base['trade_date'] = pd.to_datetime(base.trade_date)
base = base.set_index('trade_date')
candidate = pd.read_parquet(folder / 'evaluation/targets-information.parquet')
candidate['trade_date'] = pd.to_datetime(candidate.trade_date)
candidate = candidate.set_index('trade_date')
common = receipt.index.intersection(base.index).intersection(candidate.index)
negative = receipt.loc[common, 'condition'].astype(bool)
nonbond = base.loc[common].sum(axis=1) - base.loc[common, '511260.SH']
positive = candidate.loc[common, '518880.SH'].gt(1e-8)
rows = {
    'ready_formation_days': int(len(common)),
    'negative_covariance_days': int(negative.sum()),
    'negative_with_base_nonbond_sleeve': int((negative & nonbond.gt(1e-8)).sum()),
    'negative_without_base_nonbond_sleeve': int((negative & nonbond.le(1e-8)).sum()),
    'candidate_positive_gold_target_days': int(positive.sum()),
    'positive_gold_target_outside_negative': int((positive & ~negative).sum()),
    'negative_with_nonbond_but_no_gold_target': int((negative & nonbond.gt(1e-8) & ~positive).sum()),
}
assert rows['negative_covariance_days'] == 345
assert rows['negative_with_base_nonbond_sleeve'] == rows['candidate_positive_gold_target_days'] == 50
assert rows['negative_with_nonbond_but_no_gold_target'] == 0
write_json(report / 'receipts/01-conditional-sleeve.json', rows)
review = read_json(folder / 'evaluation/development-review.json')
summary = review['account_summary']['roles']
candidate_pnl = summary['information:normal']['periods']['new_rule']['asset_pnl_cny']
parent_pnl = summary['matched:normal']['periods']['new_rule']['asset_pnl_cny']
text = (
    '# AER240-01：负协方差状态与黄金实仓的差别\n\n'
    f"已观察的546个形成日中，负协方差状态为{rows['negative_covariance_days']}日；"
    f"其中{rows['negative_without_base_nonbond_sleeve']}日实际Base除511260外的可分配风险袖为零，"
    f"只有{rows['negative_with_base_nonbond_sleeve']}日可以形成正黄金目标。"
    '这解释了状态日与目标日的差距，并非295日下单失败。普通原生账黄金新信号买11次、正持有50日。\n\n'
    f"新规则段黄金自身净贡献候选{candidate_pnl.get('518880.SH', 0.0):+.2f}元，"
    f"精确父{parent_pnl.get('518880.SH', 0.0):+.2f}元；"
    '候选对父的黄金贡献差为负。含长债核心的整套规则在普通和延迟相对父收益增加，'
    '但高成本相对父转负，三情景均落后真实Base约0.34至0.41个百分点；'
    '因此本次没有证据支持核心保留叠加黄金在全组合净值上稳健增值，也不能从策略差额单独'
    '识别黄金增量，因为被替换的原风险袖、现金、整手、费率和风险封顶同时变化。\n\n'
    '最小改变判断的检查应预先固定同一保留核心、风险上限、资金与执行时钟，在新增且独立的'
    '来源合格窗口，对比原实际Base风险袖与黄金替换袖的原生账户，并分别报告黄金与被替换资产'
    '的净贡献、现金和费用；须重新满足原12目标/有效事件、42活动收益日、1pp/80%功效、'
    'PIT首发版本、开盘容量和未来确认。旧609日已经曝光，不用重调本定义。\n'
)
(report / 'candidates/AER240-01/interpretive-addendum.md').write_text(text, encoding='utf-8')
print(rows)