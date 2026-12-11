"""Add concrete repaired-duration interpretation before first repair economic review."""
from pathlib import Path

from quant_research.adapters.storage import read_json, write_json

root = Path.cwd().resolve()
path = root / "reports/research-d3d9395c5cd140eb8cfba68941b49a0e/candidates/AER243-04-R1/analysis.json"
analysis = read_json(path)
assert "关联修订说明：" not in analysis["decision"]
analysis["controls_and_qualification"] += (
    " 关联修订只将固定各半 matched 十年债的参与语义改为holding，"
    "其新规则段0次买入、普通/成本各持545日、T+2持544日原样披露；"
    "动态候选两债仍按new_trade逐情景通过。原失败AER243-04七账户、blocked trial及更正回执保留，"
    "本R1九路径是同一机制的修复比较，不计第六种独立假设。"
)
analysis["decision"] += (
    " 关联修订说明：原失败已有七本账，现仅修静态matched十年债holding参与声明，"
    "没有改变股损20日公式、70/30久期目标、固定各半目标或成本模型。"
    " 具体机制判断：347个股损形成日与199个平稳形成日让候选五年/十年普通各真实新买30次，"
    "但相对固定两债各半普通/成本/T+2净年化全部落后0.957/2.686/0.688个百分点；"
    "新规则段十年、五年载体净贡献差分别-913.20元、-267.65元。"
    "普通全期总成交135对18笔，费用1182.73对238.49元，"
    "候选普通波动1.702%略高于固定对照1.681%，回撤-3.149%略深于-3.056%。"
    "虽对真实Base三情景为正差，国债资产替换与较低权益风险即可解释大部差异；"
    "同资产去状态控制和旧固定十年强参照均优于候选，故本窗口不支持可交易的股损久期保险溢价。"
    " 对固定对照普通原门通过且1pp功效99.806%仍收益方向为负，不能把全部失败归因于事件太少；"
    "成本和对Base的功效又不足，不得扩大结论到未来。"
    " 最小重开条件：独立首发权益/国债时序与开盘容量下原封20日、70/30规则，"
    "记录多次实际股损与平稳状态切换；同时对固定各半、旧固定十年强参照和真实Base"
    "作同cohort普通/20bps/T+2账，并按原事件、42活动日、80%功效、净收益和风险门判定。"
    "若仍不能净胜同资产控制，保持失败，不把修复作为新候选计数。"
)
write_json(path, analysis)
