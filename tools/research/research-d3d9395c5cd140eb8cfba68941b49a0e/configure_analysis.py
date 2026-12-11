from pathlib import Path
p = Path.cwd() / 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e/analyze.py'
s = p.read_text(encoding='utf-8-sig')
s = s.replace('one frozen AER242', 'one frozen AER243')
a = s.index('kind_detail = {')
b = s.index('}[d[\'kind\']]', a) + len('}[d[\'kind\']]')
replacement = '''kind_detail = {
    'style_with_bond_core': '直接父AER242-02 information为五次确认后把全部Base总目标投向一只落后风格，本项保留当日真实十年债核，仅让剩余预算执行相同已确认风格；比较不同现金与风格机会成本，不能把债核收益说成逆向预测力。',
    'financial_unpriced_attention': '直接父AER242-03 information仅按券商相对银行ETF成交额加速度偏配；本项还要求券商近期价格落后。ETF成交额与价格并非券商收入或真实资金净流入；三情景相对精确父检验价量错位是否真有增量。',
    'equity_session_repricing': '本项从两宽基过去20日的日间减隔夜价格变化选承接较强者；A198曾检验不同的跨资产双时段共振，未获开发资格。固定159919为去时段信息控制，原始报价分量不是可单独交易的日内收益。',
    'equity_shock_duration': '本项用内地权益近期受损状态改变五年/十年债久期权重，固定两债各半是同资产去状态控制；AER236-05 matched固定十年债另为已曝光机会成本强参照，不能与本项matched混同。',
    'sector_downside_budget': '本项按消费与医疗各自负收益半方差倒数平方根分配，固定两行业各半去掉风险估计；它不同于AER242-05的收盘位置追逐，也不能用AER241-01六行业失利否定本双行业实现。',
}[d['kind']]'''
s = s[:a] + replacement + s[b:]
s = s.replace("strong_text = ''", """strong_text = ''
if d['item_id'] in ('AER243-01', 'AER243-04'):
    sr = read_json(REPORT / 'receipts/strong-reference-summary.json')
    matched_old = next(x for x in sr['rows'] if x['candidate'] == d['item_id'])
    old_returns = matched_old['annual_return_by_scenario']
    strong_text = (f\"旧强参照{matched_old['historical_item']} {matched_old['historical_role']}角色\"
                   f\"（bundle {matched_old['bundle_sha256']}）普通/成本/T+2年化\"
                   f\"{pct(old_returns['normal'])}/{pct(old_returns['cost'])}/{pct(old_returns['delay'])}；\"
                   '这只读旧原账，不计新候选或机制事件。')""")
s = s.replace("if both:\n", "if both:\n")
p.write_text(s, encoding='utf-8', newline='\n')
print('analysis map and strong-role references updated')
