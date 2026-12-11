"""Adapt the prior generic native-book explainer to current mechanisms before further reviews."""
from pathlib import Path

ROOT = Path("D:/git/quant-research-aer-ten-20260930-08")
OLD = "research-b6236fd1897e41b797c8c23148980d9f"
NEW = "research-725ec2dc664145598be516f7f71d94b5"
source = (ROOT / "tools/research" / OLD / "analyze.py").read_text(encoding="utf-8")
destination = ROOT / "tools/research" / NEW / "analyze.py"
assert not destination.exists()
source = source.replace(OLD, NEW).replace("AER231", "AER232")
head, rest = source.split("if d['kind'] == 'drawdown_gold_reserve':", 1)
tail = "write_json(rp/'analysis.json',analysis)" + rest.split("write_json(rp/'analysis.json',analysis)", 1)[1]
source = head + """notes = {
    'gold_hedge_efficacy': ('黄金储备仅在近63日股金负协方差时启用，不能把父策略说成全仓黄金。', '相关符号无法认证未来对冲有效性。'),
    'duration_loss_defense': ('五年/十年国债ETF价格回撤比较不直接观测收益率曲线；静态必要控制为各半持有。', '整手成本和长债机会成本需同看。'),
    'producer_pair_reversion': ('515210钢铁与515220煤炭均是生产者股票ETF；这只检验相对股价回归，不观测煤价、原料利润或已证均衡。', '同池顺势控制隔离择向，但仍有仓位与费用路径差。'),
    'style_volatility_regime': ('近20日ETF已实现波动是T收盘历史统计，不是未来风险或公司质量；静态同池各半是必要控制。', '低波选择若总偏向一腿应由原生目标/持仓核对。'),
    'turnover_capitulation': ('159919的raw_amount为ETF二级市场成交额千元，40日滚动比率无单位，控制共享价格下跌门而不读取成交额。', '成交额不能当作净申购、成分股换手或资金流。'),
}
analysis['hypothesis'] += ' ' + notes[d['kind']][0]
analysis['decision'] += ' ' + notes[d['kind']][1]
""" + tail
source = source.replace("def pct(x):", """CODES={
 'gold_hedge_efficacy': {'159919.SZ','518880.SH'},
 'duration_loss_defense': {'511010.SH','511260.SH'},
 'producer_pair_reversion': {'515210.SH','515220.SH'},
 'style_volatility_regime': {'159915.SZ','510880.SH'},
 'turnover_capitulation': {'159919.SZ','510880.SH'},
}
def pct(x):""")
source = source.replace('["full_cohort"]["asset_pnl_cny"]', '["new_rule"]["asset_pnl_cny"]')
source = source.replace(" return \"、\".join(f\"{k} {v:+.2f}元\" for k,v in sorted(x.items(),key=lambda z:-abs(z[1]))[:6])",
                        " x={k:v for k,v in x.items() if k in CODES[d['kind']]}\n return \"、\".join(f\"{k} {v:+.2f}元\" for k,v in sorted(x.items(),key=lambda z:-abs(z[1]))[:6])")
source = source.replace("vals={k:a.get(k,0)-b.get(k,0) for k in set(a)|set(b)}",
                        "vals={k:a.get(k,0)-b.get(k,0) for k in CODES[d['kind']]}")
source = source.replace("全期候选原生载体净贡献：", "新规则段实际策略载体原生净贡献：")
source = source.replace("对控制原生载体贡献差：", "对控制新规则段策略载体净贡献差：")
destination.write_text(source, encoding="utf-8", newline="\n")
print(destination)
