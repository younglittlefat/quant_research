"""Create this round's book-review helper from the existing generic native reader."""
from pathlib import Path
import ast
RUN='research-6a8af21c271b45098b41b302273f4b2f'
OLD='research-c5ede6d6e26342ce89d883fe4368189f'
ROOT=Path(__file__).resolve().parents[3]
p=ROOT/'tools/research'/OLD/'review.py'
s=p.read_text(encoding='utf-8').replace(OLD,RUN).replace('FIRE68','FIRE69').replace('plan-v4.md','plan-v2.md').replace('source-audit-draft-v5.json','policy-source-check-v2.json')
roles={
 'filing_refresh':'FIRE68-04原每期完整重排的同池弱年FCF残差直接父；control为仅合法失效时补缺的续持，extra为原弱FCF原值重排',
 'capital_cash_sleeves':'FIRE68-04原宽池弱年FCF残差直接父（明确不同池）；control共同小整手池纯FCF，extra共同池纯90自然日付款现金',
 'negative_amount_impact':'同负收益有效日的负平均绝对log-return，去金额分母；control全有效日同损失/金额公式，extra同有效日实际金额均值',
 'signed_amount':'同有效日实际成交金额均值，去方向权重；control有效日log-return累加，extra无金额权重的上涨/下跌日计数差',
 'payroll_increment':'负职工现金付款增量/前资产分量控制；control实收增量/前资产，extra CFO增量/前资产',
}
lead={
 'filing_refresh':'候选保留经济财报元组未变的合法名单；财报财政期/数值变化或失效才释放席位并按当前残差补缺。control仅合法失效补缺，parent每期重排、extra原值重排；每期仍等权再平衡。source_visible变化本身不触发。',
 'capital_cash_sleeves':'候选两个25%股票袖各10名、每行业2名，弱FCF与原历史同未来90自然日正付款现金独立选股；同名合并最大5%、行业最大10%。control/extra为共同池两纯成分，parent为不同宽池直接父。',
 'negative_amount_impact':'候选按负收益日逐日绝对log-return/实际CNY成交金额的负均值残差排序；control全有效日同公式、parent同负日纯幅度、extra纯金额。前两形成包括reverse统一已付现金率暖机；2022-07-06起新机制。',
 'signed_amount':'候选按涨跌符号加权实际成交金额占有效金额残差排序，零收益日金额仍入分母；control纯有效日累计log-return（非完整持有总收益）、parent纯金额、extra无金额方向日数差。前两形成统一暖机，2022-07-06起新机制。',
 'payroll_increment':'候选按实收跨年增量扣职工现金付款增量占前资产残差排序；control、parent分别去一分量，extra CFO变化，同池同残差。增量可以负，不称所有公司都扩张，不是可分配现金。',
}
start=s.index('PARENT_ROLES={');end=s.index('\ndef result_path',start)
s=s[:start]+'PARENT_ROLES='+repr(roles)+'\nROLE_LEAD='+repr(lead)+'\n'+s[end:]
s=s.replace("if (detail/'active-window.json').exists(): evidence.append(reference(detail/'active-window.json'))","if (detail/'active-window.json').exists(): evidence.append(reference(detail/'active-window.json'))\n    evidence.append(reference(detail/'participation-audit.json'))")
ast.parse(s)
out=ROOT/'tools/research'/RUN/'review.py';assert not out.exists();out.write_text(s,encoding='utf-8')
print(out)
