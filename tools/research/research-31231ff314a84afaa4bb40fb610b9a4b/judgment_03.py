from common import *
from quant_research.adapters.storage import read_json,write_json
m=read_json(OUT/'analysis/FIRE76-03/metrics.json');assert all(z['annual_return_gap']<0 for c in ('control','parent','base:candidate')for z in m['comparisons'][c].values()) and all(z['annual_return_gap']>0 for z in m['comparisons']['extra'].values())
write_json(REPORT/'candidates/FIRE76-03/judgment.json',{
 'mechanism':'本次从同表间接CFO移去有符号的存货减少、经营性应收减少和经营性应付增加。W只是三个列示调节，英文decr_oper_payable不按字面当应付减少；间接CFO与直接CFO不恒等。候选选中的十家公司每形成4—8家W为负，移去负W反而提高分数，不能称消除了所有一次性现金释放。没有还原FIRE67库存/回收组合或FIRE75指定D&A桥，未宣称改善这些原实现。',
 'findings':'候选普通净利润仅1,361.87元：股票贡献−49,367.77元、两国债+50,729.64元，国债收益抵消了股票损失。相对未减W的间接CFO必要控制损益较弱；相对同源NP控制（年化−3.272%）普通及其他四情景都有正差，说明该部分桥比单看NP有局部价值，但仍未超过未减W的现金总量。来源正分数不能证明未来维持现金或可分配现金；负营运调节是融资/存货/应收投资作用与行业周期的竞争解释。',
 'risk':'普通净年化0.035%、波动11.722%、回撤26.634%；未减W间接CFO2.426%/10.474%/19.483%，Base16.643%/6.953%/4.632%，候选均未改善。−W控制年化0.816%虽波动13.392%更高，回撤25.445%仍稍小，风险取舍不能只看收益。2024候选对间接CFO年度差+3.068pp，但其他三年负差；对NP各年正差也不是独立年度cohort。',
 'controls':'全期普通/双费/T+2/提款/双费提款均不及未减W间接CFO、−W及真实Base，均高于NP；reverse普通0.882%亦高于候选。候选净实付提款覆盖31.683%低于间接CFO39.230%和Base71.264%，高于NP26.880%及−W19.176%，这是收入与财富的局部取舍。普通提款NAV809,326.87元、含已付财富974,191.19元，双费财富965,933.60元，当前账户不支持百万本金可持续支付。21非Base参与通过；全项正数量最大13槽（部分parent角色），candidate12，零估值正持股行0。普通/双费提款强卖candidate0/0、间接CFO control0/0、−W parent1/1、NP extra0/0、Base0/0；各角色原生flag和固定8万元不足均0，不等无强卖。',
 'decision':'关闭当前移去三个列示营运调节的精确升级路径。保留对NP的局部改善，不能当独立机制或Base认证；未减W强控制与实际提款财富没有支持替代。',
 'unresolved':'其他营运项目、非现金调整和直接/间接桥仍不完整；移去负W使现金投资企业得分提高，行业和周期未因果分离。来源修订版、原2019覆盖及Base配置差保持。',
 'minimum_evidence':'未来另获授权且有完整首发可见的直接/间接现金桥及资金占用说明，才可预注册一个完整桥与总量的必要对照；不在旧窗口再拼减某列或改窗口寻找正收益。'})
print('FIRE76-03 original-account judgment written',flush=True)
