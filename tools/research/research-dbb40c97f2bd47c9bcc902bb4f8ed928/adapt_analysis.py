from pathlib import Path
root=Path.cwd().resolve();code=root/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928'
p=code/'mechanism_audit.py';s=p.read_text(encoding='utf-8')
s=s.replace('AER243','AER244')
a=s.index("for column in (");b=s.index('):\n    if column',a)
s=s[:a]+"for column in ('bond_core', 'attention_acceleration', 'bank20', 'broker20', 'broker_share',\n               'consumer_downside', 'health_downside', 'consumer_share', 'market_down_observations',\n               'overnight_downside', 'intraday_downside', 'recent_style_dispersion', 'prior_style_dispersion',\n               'equity_share', 'equity_tail_cutoff', 'tail_days', 'five_tail_mean', 'ten_tail_mean',\n               'five_cov', 'ten_cov', 'risk_scale', 'target_gross'"+s[b:]
p.write_text(s,encoding='utf-8',newline='\n')
p=code/'analyze.py';s=p.read_text(encoding='utf-8')
s=s.replace('AER243','AER244')
a=s.index('kind_detail = {');b=s.index("}[d['kind']]",a)+len("}[d['kind']]")
s=s[:a]+'''kind_detail = {
    'financial_attention_bond_core': '旧AER243-02 information价量金融分配在三情景胜其直接父，但对Base普通/T+2负；本项保持该信号只改变融资袖，将真实Base十年债核留下。债券行情、现金、风险封顶和金融双腿净贡献须分开判断。',
    'sector_market_tail_budget': '旧AER243-05 information全63日两行业半方差三情景小幅胜固定各半，却未持续胜Base；本项改成仅在宽基下跌日测两行业尾损，明确比较同源精确父而非旧固定各半。',
    'overnight_gap_equity_budget': 'I105-A01..A05/D12及AER218-03、AER233-05已有隔夜/日内家族，本项是已知家族variant，问题限定为相对日内负风险驱动的固定低权益/长债预算。TREND61低隔夜平方占比跨lane截面选资产失败不与本账户直接可比。',
    'style_dispersion_equity_budget': 'AER242-02按宽中盘累计相对收益逆向选赢家，AER233-05/234-03按单日形态或同指数相对弱势减仓；本项把两指数日收益差绝对值扩张看成整体权益脆弱性，而非选风格载体。',
    'equity_tail_bond_hedge': '旧AER243-07 information以普通股债协方差选择期限，主要十年债且成本情景对固定五年债反转；本项固定同10/90原始份额，仅改用最坏四分位权益日的债券实际保护，matched精确重放旧公式。',
}[d['kind']]''' + s[b:]
a=s.index("if d['item_id'] in ('AER244-01', 'AER244-04'):")
b=s.index("bad = review['bad_windows']",a)
s=s[:a]+'''if d['item_id'] in ('AER244-01', 'AER244-02', 'AER244-05'):
    sr = read_json(REPORT / 'receipts/strong-reference-summary.json')
    matched_old = next(x for x in sr['rows'] if x['candidate'] == d['item_id'])
    old_returns = matched_old['annual_return_by_scenario']
    normal_account = matched_old['native_accounts']['normal']
    strong_text = (f"旧强参照{matched_old['historical_item']} {matched_old['historical_role']}角色"
                   f"（原bundle SHA {matched_old['bundle_sha256']}；普通原账户"
                   f"{normal_account['account_id']} manifest SHA {normal_account['manifest_sha256']}）"
                   f"普通/成本/T+2年化{pct(old_returns['normal'])}/{pct(old_returns['cost'])}/{pct(old_returns['delay'])}；"
                   '原账按NAS SHA恢复，只用于历史身份与旧判断；本次matched按旧冻结公式在同保留来源重放，非旧目标文件字节同一。')
''' + s[b:]
p.write_text(s,encoding='utf-8',newline='\n')
p=code/'review.py';s=p.read_text(encoding='utf-8').replace('AER243','AER244')
s=s.replace("if (REPORT/'receipts/strong-reference-summary.json').exists() and d['item_id'] in ('AER244-01','AER244-04'):","if (REPORT/'receipts/strong-reference-summary.json').exists() and d['item_id'] in ('AER244-01','AER244-02','AER244-05'):")
p.write_text(s,encoding='utf-8',newline='\n')
p=code/'runner.py';s=p.read_text(encoding='utf-8').replace('AER242 descriptive','AER244 descriptive');p.write_text(s,encoding='utf-8',newline='\n')
print('account audit and analysis adapted before first account')
