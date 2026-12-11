"""Preserve original review and append specific economic interpretation."""
from pathlib import Path
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
REPORT=ROOT/'reports'/RUN/'candidates/AER235-01'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
review=read_json(ROOT/'artifacts/research-sessions'/RUN/'candidates/AER235-01/evaluation/development-review.json')
roles=review['roles'];summary=review['account_summary']['roles']
p=summary['information:normal']['periods']['new_rule'];c=summary['matched:normal']['periods']['new_rule']
assert round(100*p['mean_cash_weight'],3)==67.538 and round(100*c['mean_cash_weight'],3)==68.012
assert round(100*p['mean_asset_weights']['510880.SH'],3)==1.059
assert round(p['asset_pnl_cny']['510880.SH'],2)==-1140.61
assert roles['information:normal']['filled_orders']==156 and roles['matched:normal']['filled_orders']==75
assert round(roles['information:normal']['fees_cny'],2)==1589.83 and round(roles['matched:normal']['fees_cny'],2)==1066.32
text='''# AER235-01 经济决策补充：闲置现金假设

原经济复盘与中央review已登记，以下只追加判断，不改冻结方案、九账户或原文。AER234-04留下“冲击时半仓现金机会成本”的问题，原判断是红利承接可能改善现金利用。

原生普通账户的新规则段545日里，现金均重仅从现金父68.012%降到候选67.538%，下降0.474个百分点；候选红利均重仅1.059%。虽然红利在36个目标冲击日有参与、28次新信号买入，但完整路径没有得到显著额外投入。候选总成交75→156笔、费用1066.32→1589.83元；新规则段红利资产净贡献为−1140.61元。普通/20bps/T+2对现金父净年化分别−0.934/−1.533/−0.501个百分点，普通最大回撤更深。于是本实现未解决大额闲置现金，且增加交易摩擦与不利红利持有；原“替代现金可改善组合”的判断在5万元、整手和风险上限口径下转为不支持。

这些账不能单独证明现金比红利本质上更优：当日权益共跌、风险下封顶、整手买卖与样本特定时段都会改变净结果，红利−1140.61元也不是独立信号alpha估计。最小重开检查应在独立预注册窗口维持相同振幅公式和5万元/整手/费用模型，先核红利真实新买、现金下降是否足以形成经济暴露，再同账户比较现金父、固定红利强参照与真实Base的净收益/风险及20bps、T+2；原12事件、42活动日、1pp/80%功效、首发PIT、开盘容量与未来确认门不放宽。当前不升级研究Base或生产。

旧父代码在当前保留源重放609×44目标格与本轮matched完全一致，见 parent-target-replay-audit.json；原历史目标artifact字节未直接比对。
'''
(REPORT/'decision-addendum.md').write_text(text,encoding='utf-8',newline='\n')
write_json(REPORT/'decision-addendum.json',{'item_id':'AER235-01','cash_new_rule_candidate':p['mean_cash_weight'],
 'cash_new_rule_parent':c['mean_cash_weight'],'dividend_mean_weight_new_rule':p['mean_asset_weights']['510880.SH'],
 'dividend_asset_pnl_new_rule_cny':p['asset_pnl_cny']['510880.SH'],
 'candidate_normal_fees_cny':roles['information:normal']['fees_cny'],
 'parent_normal_fees_cny':roles['matched:normal']['fees_cny'],
 'candidate_filled_orders':roles['information:normal']['filled_orders'],
 'parent_filled_orders':roles['matched:normal']['filled_orders'],
 'report_ref':session.reference(REPORT/'decision-addendum.md')})
print('AER235-01 decision addendum written')
