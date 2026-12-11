"""Personal book-based judgment and linked reserve explanation; no targets/accounts."""
from common import ROOT,REPORT,OUT,RUN
from quant_research.adapters.storage import read_json,write_json
from study import reference

review=ROOT/'tools/research'/RUN/'review.py'
text=review.read_text(encoding='utf-8')
old='储备仅按原生breach/forced-sale/日现金与8万元规则报告。'
new='原生reserve_breach的阈值为max(0,80000-monthly_due)-1e-6，提款日扣当日应付额，不能称每天固定8万元；固定8万元收盘现金观察另列reserve-semantics.json，不改变冻结原生资格指标。'
assert text.count(old)==1
review.write_text(text.replace(old,new),encoding='utf-8')

folder=REPORT/'candidates'/'FIRE71-02';j=read_json(folder/'judgment.json')
j['controls']=j['controls'].replace('22个储备不足日','22个原生储备告警日（固定8万元观察各23日）')
j['minimum_evidence']='最小检查已复用原账完成：同窄池/同预算父、成本毛加回和实际股票暴露均排除费用/闲置救回。储备关联补充：原生flag按max(0,80000-monthly_due)-1e-6，当月提款日扣3468元；候选普通/双费2024-07-02—07-31各22个原生告警日，现金范围分别77898.0086—78848.0086及77321.5701—78271.5701元，7月10日原有实付使现金升高，不是22日固定同一余额。固定8万元收盘现金观察各23日，另含7月1日提款后现金77898.0086/77321.5701，原生flag=false。纯实收及旧父两提款情景同为22个原生flag/23个固定观察，extra与Base均0/0。候选8月/10月各强卖一次，未欠付。保留原review/judgment原字节并登记此解释关联；不重跑账户或改变关闭/资格。重开需要新可追溯分类/现金证据及预冻结控制，不在旧窗改符号或门槛凑新候选。'
write_json(folder/'judgment-reserve-v2.json',j)
write_json(folder/'explanation-correction.json',{'kind':'linked explanation only','original_review_ref':reference(folder/'review.md'),'original_judgment_ref':reference(folder/'judgment.json'),'replacement_judgment_ref':reference(folder/'judgment-reserve-v2.json'),'original_book_diagnostic_ref':reference(OUT/'analysis/FIRE71-02/reserve-semantics.json'),'reason':'Parent original-book audit distinguished native withdrawal-adjusted flag from literal 80000 closing cash; daily cash changes during 22-day flag interval. Economic formulas/accounts/qualification/decision unchanged.','new_account_runs':0})

j03={
 'mechanism':'最新单季CFO同比改善减去年同季CFO，分母是所选年度t的上一年度t-1资产，按冻结共同池、残差和40%股票预算执行。170个选中形成记录分别留最新季度、去年同季、年度CFO current/prior_fin及资产可见日；均经各自形成前可用过滤，不以目标年度元数据冒充季度或所有控制的可得时点。首形成例如2021Q3两单季值除2019年资产，分母可能远早于最新季度；同季同比仅减轻常规季节性，非首发PIT或完全季节性控制。',
 'findings':'普通净盈利112761.00元由股票42764.42元和两国债69996.58元共同形成，不能都归因季度CFO。600126净正54236.76元、002603正33766.87元与603688负18803.61元并存；绝对股票贡献前五占19.39%。相对去年同季父净差-64886.47元，成本节省-690.89元，固定账簿毛加回差-64195.59元，新增成本仅解释小部分。候选/父平均股票38.993%/39.105%、现金3.686%/3.766%，不是大幅少投资造成落后。',
 'risk':'五情景均输当前季度水平、去年同季水平和年度CFO改善控制。普通波动9.612%低于三控，却回撤15.888%高于当前季度15.549%、去年同季14.074%和年度改善13.188%；风险没有全面改善。四年度都低于Base，2024差-24.577pp。普通真正新规则自2022-01-05为968会话，T+2自1月6日967会话，最初1/2日为空仓非经营暖机；无需扣除旧共同暖机才能救回结论。',
 'controls':'普通候选2.818%、当前季度4.501%、去年同季4.344%、年度改善5.859%，reverse2.213%，仅高于反向规则而三项直接强控全部失败。普通净实付覆盖22.355%高于当前季度20.236%、去年同季19.706%、年度改善20.170%，但普通提款财富1082246.22元低于其1133300.96/1121080.89/1195250.73，双费财富1067573.98元亦全低；这是一项局部现金线索。19个正支付月、股票实付占81.361%，不能由账面应收或卖本金冒充。候选普通/双费原生flag和固定8万元观察皆0日，最低现金82576.84/82415.42元；普通0次强卖，双费仍于2024-03-01强卖1次，0flag不代表不用卖资产。其余直接控普通/双费强卖分别1/2、1/2、1/0，Base0/0。',
 'decision':'关闭当前最新单季CFO同季同比改善/旧年度资产的精确实现，不晋级；净现金覆盖的局部高点不足以抵消财富、风险及直接控制失败。',
 'unresolved':'单季差分中的财报修订、一次性收支、并表和投资回收尚未区分，旧年度资产尺度可能影响排名；现有数据未证明首发可得，绝不将季度改善当未来现金可靠性。',
 'minimum_evidence':'冻结同池当前/过去季度及年度CFO控制、原账成本毛加回和实际股票暴露已是最小区分检查，全部没有支持此同比组合的优势；不能收益后改分母或混合旧公式凑新机制。重开须新增可追溯首发财报/一次性经营现金分类，收益前冻结直接控制，在真正未曝光样本和原功效门下验证。'
}
write_json(REPORT/'candidates/FIRE71-03/judgment.json',j03)
p=REPORT/'process-deviations.md'
with p.open('a',encoding='utf-8') as f:
 f.write('\n第三项只读book_checks曾在PowerShell误直接调用.py，命令无输出；随后查Win32_Process确认无对应Python worker，才经显式Python wrapper完成，实际核验回执为21通过。路径误读cash_account的kernel目录也保留工具原输出，实际代码在markets。未产生新账户、竞争恢复或计为额外候选。\n\n父原账审读指出第二项旧minimum_evidence将22日现金写成固定同一余额，且未区分原生提款日扣应付额阈值与固定8万元观察。原review/judgment不覆盖，reserve-v2以新身份关联；各22原生日对应23固定观察，现金随真实支付变化。只读复用原账户，关闭与原资格不变。第三项起生成器准确说明原生阈值，并列独立固定现金观察。\n')
 f.write('\nreview_inputs03初次错误从storage导入reference，ImportError使输入未生成；同一PowerShell顺序调用未检查前命令退出码，随后02更正/03登记各因缺judgment失败。三次stderr保留，未进入账户计算或生成中央复盘。改为study既有reference后逐步执行，每一步确认成功才继续。\n')
print('03 judgment and 02 linked reserve correction prepared; original bytes preserved',flush=True)
