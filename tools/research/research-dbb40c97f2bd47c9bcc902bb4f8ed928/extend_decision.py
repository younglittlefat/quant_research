from pathlib import Path
root=Path.cwd().resolve();p=root/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928/analyze.py'
s=p.read_text(encoding='utf-8')
anchor="assert len(analysis) == 6 and all(isinstance(value, str) and value.strip() for value in analysis.values())"
assert anchor in s
insert='''# Translate the old exact judgment into a concrete new decision without reclassifying old accounts.
if d['kind'] == 'financial_attention_bond_core':
    analysis['decision'] += (
        f" 相对旧AER243-02精确父的组合结果在普通/成本/T+2为{control_text}，但成本增量仅"
        f"{pp(control_gaps[1])}且T+2仍相对Base{pp(base_gaps[2])}。"
        f"新规则段现金从{pct(new_m['mean_cash_weight'])}降到{pct(new_i['mean_cash_weight'])}；"
        f"净贡献差十年债{delta.get('511260.SH', 0.0):+.2f}元，银行与券商合计"
        f"{delta.get('512800.SH', 0.0)+delta.get('512880.SH', 0.0):+.2f}元。"
        "这增强保留真实债核的组合价值线索，仍不能确认金融价量信号独立预测；"
        "最小重开需独立首发金融成交额与价格、同融资袖目标与原生开盘成交，"
        "再以原三情景及事件功效门核债券与金融分腿贡献。")
elif d['kind'] == 'sector_market_tail_budget':
    analysis['decision'] += (
        f" 相对AER243-05全日半方差精确父三情景{control_text}，相对真实Base{base_text}；"
        "旧父微胜各半而输Base的判断只由本次同源账户增量调整。"
        "市场下跌子样本和两行业实际买持不代表独立市场事件；最小重开是首发同日收益、"
        "独立预注册共跌样本及同原门下控制现金和行业贡献。")
elif d['kind'] == 'overnight_gap_equity_budget':
    analysis['decision'] += (
        f" 相对固定5/95控制三情景{control_text}，相对Base{base_text}；"
        "这一结果只检验隔夜下行风险驱动的股债预算，不推翻I105新增仓节流、D12诊断或"
        "TREND61跨lane截面选择的原结论。最小重开需独立可核的复权/首发开收盘口径、"
        "权益重新买入及T+1/T+2开盘容量，再看坏期保护和原功效门。")
elif d['kind'] == 'style_dispersion_equity_budget':
    analysis['decision'] += (
        f" 相对固定5/95控制三情景{control_text}，相对Base{base_text}；"
        "本项只检验宽中盘日收益分歧对整个权益预算的增量，不将它等同于旧逆向风格、"
        "单日高开回落或同指数ETF弱势。最小重开需独立首发双指数收益、"
        "真实减仓后再买入及固定预算对照在原三情景/事件功效门下的复验。")
elif d['kind'] == 'equity_tail_bond_hedge':
    analysis['decision'] += (
        f" 相对AER243-07普通协方差期限选择父三情景{control_text}，相对Base{base_text}；"
        "旧父对固定五年债成本情景反转及有效成交不足仍是原事实，本项不能重写旧判断。"
        "最小重开需独立权益尾日与两债首发收益、真实期限切换/开盘整手，"
        "在固定10/90及同固定五年债机会成本下复验原三情景/功效门。")
'''
s=s.replace(anchor,insert+anchor)
p.write_text(s,encoding='utf-8',newline='\n')
print('decision extensions configured')
