from pathlib import Path
import json
root = Path.cwd().resolve()
run = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
code = root / 'tools/research' / run
p = code / 'bootstrap.py'
s = p.read_text(encoding='utf-8-sig')
anchor = "    'AER228-04': 'research-d0cdf2d5405b44b0bc19731a2ddba6c7',"
assert anchor in s
s = s.replace(anchor, anchor + "\n    'AER218-03': 'research-29693e0b47e345f1996b9d23d489f48f',\n    'AER233-05': 'research-159ec417706143a3af219664fa9a9c41',\n    'AER234-03': 'research-83106ab18190477b91e5c172c35b33a3',")
s = s.replace("searches = []", """# A distinct lane's gap-risk result is a methodological near neighbor, not a commensurate AER account.
trend_path = ROOT / 'reports/research-c18881ebb6604d86b3753ae5305f2f46/candidates/gap_risk/review.md'
trend_digest = file_hash(trend_path)
trend_dest = OUT / 'TREND61-gap_risk' / 'review.md'
trend_dest.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(STORE.resolve(trend_digest), trend_dest)
assert file_hash(trend_dest) == trend_digest
rows.append({'item': 'TREND61-gap_risk', 'name': 'review.md', 'sha256': trend_digest,
             'git_ref': session.reference(trend_path), 'restored_path': str(trend_dest)})
searches = []""")
p.write_text(s, encoding='utf-8', newline='\n')
p = code / 'design-definitions.json'
d = json.loads(p.read_text(encoding='utf-8-sig'))
d[2]['history_items'] = ['AER243-03', 'AER218-03', 'AER233-05', 'AER234-03', 'TREND61-gap_risk']
d[2]['history'] = ('AER218-03把63日隔夜减日内水平用于跨资产载体排序，原文承认更早D12隔夜风险与I105-A01..A05跳空节流；'
    'AER233-05用单日高开回落减半沪深300并三情景胜其单日上涨控制但未胜Base；AER234-03用同指数ETF相对弱势减半权益而三情景输必要控制。'
    '跨lane TREND61 gap_risk用63日隔夜平方占比低值做截面选资产，三情景输去选择/反向，窗口资金与账户合同不同不能直接比较。'
    '本项共享隔夜风险家族，故历史分类variant；独立经济问题仅是把同一宽基的下行跳空相对日内风险用于事前低权益/十年债预算，'
    '不是载体收益排序、单日高开回落或跨ETF截面选择，固定5/95去信号控制与真实Base分别比较。旧证据已削弱无条件隔夜安全假说，不能据此声称新颖。')
d[2]['classification'] = 'variant'
d[3]['history_items'] = ['AER242-02', 'AER243-01', 'AER233-05', 'AER234-03']
d[3]['history'] += (' AER233-05按单日高开回落减仓、AER234-03按同指数载体相对弱势减仓；本项取宽中盘两指数日收益差绝对值的20日相对43日扩张，'
    '问风格分歧是否预示整个权益袖的共同风险而非基金相对弱势或单日价格拒绝，仍不能称全球首创。')
d[3]['classification'] = 'new'
for j in (0,1,4):
    d[j]['classification'] = 'variant'
p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
# Preserve distinct independent-economic-question allocation while using honest historical classification.
p = code / 'freeze.py'
s = p.read_text(encoding='utf-8')
s = s.replace("'classification': 'variant' if d['allocation'] in ('historical_improvement', 'flexible_variant') else 'new'", "'classification': d['classification']")
p.write_text(s, encoding='utf-8', newline='\n')
for filename in ('runner.py', 'review.py'):
    p = code / filename
    s = p.read_text(encoding='utf-8')
    s = s.replace("('variant' if d['allocation'] in ('historical_improvement','flexible_variant') else 'new')", "d['classification']")
    p.write_text(s, encoding='utf-8', newline='\n')
print('history and classification amended before freeze')
