"""Add AER243-03 mechanism decision before its first central review."""
from pathlib import Path

from quant_research.adapters.storage import read_json, write_json

root = Path.cwd().resolve()
path = root / "reports/research-d3d9395c5cd140eb8cfba68941b49a0e/candidates/AER243-03/analysis.json"
analysis = read_json(path)
assert "具体机制复核：" not in analysis["decision"]
analysis["decision"] += (
    " 具体机制复核：规则把中证500选为396个形成日，并在普通账户实持396日；"
    "中证500新规则段净贡献-2827.76元；相对固定159919控制，中证500贡献差-2827.76元，由少持159919的贡献差+1907.32元"
    "仅部分抵消。普通成交135对66笔、费用1716.20对956.96元；相对控制普通/成本/T+2净年化均为负。"
    "虽然普通波动5.953%低于控制6.666%，回撤-13.101%却深于控制-10.248%，"
    "故这段原始报价时段分解未体现可交易的相对承接优势，不能将低波动误判为有效择时。"
    "最小重开条件是独立事前封存且能验证除权/分红口径与T收盘可用性的原始OHLC样本，"
    "按原20日公式、固定159919控制及真实Base在同一起账九账户记录实际换仓与T+1/T+2成交容量；"
    "若三情景净收益、回撤和原事件/功效门仍不通过，继续保留失败结论，不重调本定义阈值。"
)
write_json(path, analysis)
