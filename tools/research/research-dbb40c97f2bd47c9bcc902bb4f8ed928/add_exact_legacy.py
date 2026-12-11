from pathlib import Path
import json
root=Path.cwd().resolve();run='research-dbb40c97f2bd47c9bcc902bb4f8ed928';code=root/'tools/research'/run
p=code/'design-definitions.json';d=json.loads(p.read_text(encoding='utf-8-sig'))
d[2]['history']=('旧MySQL research_item_contracts.json 原文SHA c51ba5bd48e393fdedbbd9b4dc79fe6213892a668e84972a301c77e6c8998d55：I105-A01在高近期gap绝对值z>1时将新增risk-on入场成交减半，A02延迟高上跳入场，A03下跳吸收后才全额入场，A04防御ETF自身高开保留部分防御腿，A05大gap反转后两日半额入场。'
    '旧五轮 research_item_contracts.json SHA 8c5ea84095f0c2bfaeeffe8a27f3a4d6bef00330599cce4b065792fc7ecd2286：D12为-sqrt(mean(g²))的非日内跳变幅度诊断，不可直接宣称收益。'
    'AER218-03用63日隔夜减日内水平做载体排序；AER233-05单日高开回落减半沪深300三情景胜单日上涨控制但未胜Base；AER234-03同指数载体相对弱势减半权益三情景输控制。'
    '跨lane TREND61 gap_risk用63日隔夜平方占比低值选资产，三情景输去选择/反向，窗口/资金/账户合同不同不可直接比较。'
    '本项共享已知隔夜风险家族，历史分类variant；本轮独立经济问题是把同一宽基的负跳空相对日内下行风险用于固定低权益/十年债预算，而非载体排序或对已有入场限速。'
    '旧证据削弱无条件隔夜安全主张，不称全球新颖。')
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
p=code/'freeze.py';s=p.read_text(encoding='utf-8')
anchor="history_refs = [ref(ART / 'history-readback.json'), *search, *historical]"
assert anchor in s
s=s.replace(anchor, anchor+"\n            if d['kind'] == 'overnight_gap_equity_budget':\n                history_refs.extend([ref(ART / 'i105-document.json'), ref(ART / 'd12-document.json')])")
p.write_text(s,encoding='utf-8',newline='\n')
print('exact legacy neighbor documents referenced')
