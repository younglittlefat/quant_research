"""Create an additive sixth provider and prespecified economic definition."""
from pathlib import Path
import json

from quant_research.adapters.storage import write_json

root = Path.cwd().resolve()
code = root / "tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e"
source = (code / "provider.py").read_text(encoding="utf-8")
target = code / "provider_06.py"
assert not target.exists()
changes = [
    (
        '"""AER243 frozen formation-close targets for five prespecified mechanisms."""',
        '"""AER243 additional frozen equity-bond hedge-tenor quality mechanism."""',
    ),
    (
        "    'sector_downside_budget': (CONSUMER, HEALTH),\n}",
        "    'sector_downside_budget': (CONSUMER, HEALTH),\n"
        "    'equity_bond_hedge_tenor': (CN, FIVE, TEN),\n}",
    ),
    (
        "    'sector_downside_budget': {\n"
        "        'information': {CONSUMER: 'new_trade', HEALTH: 'new_trade'},\n"
        "        'matched': {CONSUMER: 'new_trade', HEALTH: 'new_trade'}},\n}",
        "    'sector_downside_budget': {\n"
        "        'information': {CONSUMER: 'new_trade', HEALTH: 'new_trade'},\n"
        "        'matched': {CONSUMER: 'new_trade', HEALTH: 'new_trade'}},\n"
        "    'equity_bond_hedge_tenor': {\n"
        "        'information': {CN: 'holding', FIVE: 'new_trade', TEN: 'new_trade'},\n"
        "        'matched': {CN: 'holding', FIVE: 'holding'}},\n}",
    ),
]
for before, after in changes:
    assert source.count(before) == 1, before
    source = source.replace(before, after)
anchor = "        elif kind == 'sector_downside_budget':"
assert source.count(anchor) == 1
branch = (
    "        elif kind == 'equity_bond_hedge_tenor':\n"
    "            cov_five = float(risk[[CN, FIVE]].cov().loc[CN, FIVE])\n"
    "            cov_ten = float(risk[[CN, TEN]].cov().loc[CN, TEN])\n"
    "            require(np.isfinite([cov_five, cov_ten]).all(), 'hedge covariance unavailable')\n"
    "            chosen = (TEN if cov_ten < cov_five else FIVE) if role == 'information' else FIVE\n"
    "            raw[:] = 0.0\n"
    "            raw[columns.index(CN)] = float(b.sum()) * 0.5\n"
    "            raw[columns.index(chosen)] = float(b.sum()) * 0.5\n"
    "            row.update(cn_five_cov=cov_five, cn_ten_cov=cov_ten, selected=chosen)\n"
)
source = source.replace(anchor, branch + anchor)
target.write_text(source, encoding="utf-8")
definition = {
    "item_id": "AER243-06",
    "kind": "equity_bond_hedge_tenor",
    "allocation": "independent_exploration",
    "name": "固定权益袖的国债期限对冲质量",
    "hypothesis": (
        "已持沪深300风险袖时，五年和十年国债对该权益收益的历史协动可能不同；"
        "用协方差较低的一只债券承担固定债袖，可能在股市坏期改善实际保护，"
        "也可能只是追逐利率行情、增加换仓和最低费。"
    ),
    "formula": (
        "形成日T收盘对159919沪深300、511010五年债、511260十年债取最近63个同日小数总收益；"
        "分别算沪深300与五年、十年的样本协方差，候选选协方差较低的债券，平手选五年。"
        "候选始终将真实Base当日总目标原始50%给159919、50%给所选债；"
        "matched始终原始50%给159919、50%给五年债，去掉期限对冲质量排名。"
        "两角色都用完整44列63日协方差按真实Base原预测风险只向下封顶；"
        "T+1/T+2才原始开盘执行，不用未来股债相关性、收益或账户结果。"
    ),
    "history": (
        "AER223-03/07以近20日股债相关符号增减股票参与或全股/全债切换；"
        "AER228-05以金债协方差符号增减黄金；AER239-04及AER240-01门控股金保护，"
        "AER228-04和本轮04以权益20日亏损状态改变纯债期限。"
        "本项不决定是否参加股票、不门控黄金、也不以股市涨跌选债；"
        "固定股票原始份额后比较两债与已持股票的相对协方差，直接控制为同份额固定五年债。"
        "两债自身久期、收益和费用可同时变化，若改良来自长债单边收益而非坏期保护须如实归因。"
        "历史检索有界且外部旧文档覆盖不全，不称学术首创。"
    ),
    "falsifier": (
        "若两债目标无真实差异/整手成交，或候选相对固定股+五债及真实Base三情景净收益、"
        "波动、回撤与坏期保护未改善，或仅是长期债券机会成本/费差，"
        "则这一定义的期限对冲质量规则不支持晋级。"
    ),
    "history_items": ["AER223-03", "AER223-07", "AER228-05", "AER239-04", "AER240-01", "AER228-04"],
    "search_query": "股债相关",
}
write_json(code / "design-06.json", definition)
print(json.dumps({"provider": str(target), "kind": definition["kind"], "historical_items": len(definition["history_items"])}, ensure_ascii=False))
