"""Update future AER239 report wording after the first review correction."""
from pathlib import Path
ROOT = Path.cwd().resolve()
path = ROOT / 'tools/research/research-d7b0812e5f544f8b8b2f8082bfcf3264/analyze.py'
s = path.read_text(encoding='utf-8')
def replace(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)
replace("cash_i, cash_m = p1['mean_cash_weight'], p2['mean_cash_weight']",
        "cash_i, cash_m = p1['mean_cash_weight'], p2['mean_cash_weight']\n"
        "new_fees_i = p1['native_flow_totals']['commission_cny']\n"
        "new_fees_m = p2['native_flow_totals']['commission_cny']")
replace('f"普通候选{trades_i}笔/原生费用{fees_i:.2f}元，控制{trades_m}笔/"',
        'f"普通全期候选{trades_i}笔/原生费用{fees_i:.2f}元，控制全期{trades_m}笔/"')
replace('f"新规则段现金{pct(cash_i)}/{pct(cash_m)}、费用{fees_i:.2f}/{fees_m:.2f}元、"',
        'f"新规则段现金{pct(cash_i)}/{pct(cash_m)}、费用{new_fees_i:.2f}/{new_fees_m:.2f}元；"\n'
        '                 f"全期费用{fees_i:.2f}/{fees_m:.2f}元、"')
replace('相对成交扩张选510300共', '形成日目标按相对成交扩张选510300共')
replace('六行业成交额广泛收缩时持十年债', '形成日目标在六行业成交额广泛收缩时持十年债')
replace('股金63日样本协方差为负时持70/30共', '形成日目标在股金63日样本协方差为负时持70/30共')
replace('中盘正向领先时持510500共', '形成日目标在中盘正向领先时持510500共')
path.write_text(s, encoding='utf-8', newline='\n')
print('future analysis template updated; AER239-01 registered originals unchanged')