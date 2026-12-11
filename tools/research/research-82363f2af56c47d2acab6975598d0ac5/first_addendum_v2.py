from pathlib import Path
from quant_research.adapters.storage import read_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
rv=read_json(A/'candidates/AER245-01/evaluation/development-review.json');i=rv['account_summary']['roles']['information:normal']['periods']['new_rule']['asset_pnl_cny']['518880.SH'];m=rv['account_summary']['roles']['matched:normal']['periods']['new_rule']['asset_pnl_cny']['518880.SH']
assert abs(i+691.07)<.01 and abs((i-m)+1200.68)<.01
native=read_json(P/'candidates/AER245-01/mechanism-audit.json');assert native['native_scenarios']['information:normal']['required']['518880.SH']['positive_holding_days']==139;assert native['native_scenarios']['matched:normal']['required']['518880.SH']['positive_holding_days']==50
p=P/'candidates/AER245-01/interpretive-addendum-v2.md';text=f'普通对精确父仅+0.007pp，不能证明持续黄金更优。黄金实持50→139日后，新规则段黄金自身净贡献{i:+.2f}元、对父黄金差{i-m:+.2f}元；组合微胜伴随其他原风险资产贡献及费用改变，不是黄金多赚。去择时三情景年化略胜只削弱“该条件择时提高本段净收益”的有限判断；成本/T+2回撤更深0.136/0.396pp，风险权衡不一致。旧父全输Base、候选普通/T+2输Base及原科学资格失败保持；没有晋级或部署批准。原review和前一追加说明都保持，本文为复盘后、第三项执行前的独立读摘要追加，不重算账。'
p.write_text(text+'\n',encoding='utf-8');l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);tid=read_json(A/'active-designs-v3.json')['definitions'][0]['trial_id'];old=l.status()['state']['trials'][tid]['reflection'];l.reflect({**old,'trial_id':tid,'explanation':text,'failure_boundary':text,'memory_application':old['memory_application']+' '+text,'learning_refs':old.get('learning_refs',[])+[session.reference(p)]});print(text)