# 自适应 ETF 新十轮研究：2026-10-01

用户要求继续再来十轮自适应ETF研究，沿用上批每轮全新 gpt-6-sol / xhigh 子代理、独立worktree、严格串行与父核验后逐轮合main的安排。每轮至少5个不同候选完整同cohort比较，全部已回测候选逐项复盘；真实Base、本金50000及原科学门以中央合同为准。

中央接手显示上批AER234已completed，下一新轮从235领取，无lease或pending。上一run为research-83106ab18190477b91e5c172c35b33a3。本批已完成并验收合入第3/10轮，后续按串行顺序继续；进展以每轮中央回执为准。

临时worktree和父产物在NAS归档、异目录回读及后续引用核验后保全到D:/quant-research-cleanup/20261001/aer-ten-rounds，供用户自行删除。主仓库、长期来源及Round3历史依赖保留。

环境沿用已验证量化解释器，由mxd_yolo3 conda环境启动，显式绑定当前worktree/src。上批环境排查原文见[环境说明](../aer-ten-rounds-20260930/environment-note.md)。本批基线及父设置回执保存在receipts。

## 本批进展

### 第1/10轮 AER235：五机制完整交付，无合格替代

[研究与逐项复盘](../research-1583e8987c014d4fa4baabee11314095/README.md)。中央task已completed，N/M/R=5/5/5、ready=true；独立代理oct01_aer_round01，前驱AER234。普通情景五候选年化分别为−2.983%、+1.778%、−3.663%、+2.156%、−3.358%，真实Base为+0.624%；全部未通过原科学资格门。久期费用门槛胜频繁切换父，但低于同口径历史固定十年债；相关性选择的增量在20bps反转；低开收复虽胜弱价格控制，仍输固定红利。

正式trial 7、已登记且有账户的比较6（5完整、1部分）、零账户失败1，合计49条角色路径及34个不同账户身份。参与声明原始四账户失败、R1目录失败、R2修复和首次closeout缺blocked交付拒绝均保留，不增加候选数；买入/总成交笔数勘误与收益前费用校准亦保留。父核验全部比较的v2双期账户摘要、原生表、必要复盘及NAS；[验收](receipts/round-01/current-check.json)、[QA证据](receipts/round-01/qa-evidence.json)。子定向测试46 passed，42文件扫描/编译/JSON检查通过，后续补登脚本另扫描编译；父基线11 passed、1 skipped，跳过项不计通过。

子提交28816b37c1c7f19851c5693eae00b9d608ad0099已合main，工作区经原件归档与回读核验后整体保全至D:/quant-research-cleanup/20261001/aer-ten-rounds/quant-research-aer-ten-20261001-01。搬移后SHA、NAS与preflight通过，无lease/pending；见[合并](receipts/round-01/merge.json)、[保全](receipts/round-01/retirement.json)。没有正式替代、新认证Base或生产变更。

### 第2/10轮 AER236：五项正式比较及两个固定参照完成

[研究与逐项复盘](../research-f639779ade4b4ff2b87f42f33ff0b9b3/README.md)，另读[结案后措辞勘误](../research-f639779ade4b4ff2b87f42f33ff0b9b3/README-addendum.md)。中央completed、N/M/R=5/5/5、ready=true；全新代理oct01_aer_round02，前驱AER235。五项普通/20bps/T+2年化依次为：01共振期五年债1.646/−2.874/0.194%；02冲击日半仓黄金−2.396/−5.552/−3.938%；03行业离散配置−2.279/−5.118/−3.812%；04下行风险配权−0.759/−3.166/−2.620%；05债券相对趋势0.286/−6.253/0.895%。五项均未过原资格门。

01较精确红利父降低风险但三情景净收益均差，且输追加固定五年债；02虽胜半仓红利父，仍输固定黄金；03胜行业篮子，但输同口径历史固定宽基，普通/T+2输Base，高成本仅比Base高约0.037个百分点且仍为负；04三情景输固定各半；05真实发生58次债券主导切换，却明显落后固定十年债。固定五年债年化1.735/1.151/2.614%，固定黄金0.168/−2.037/1.067%；均是原结果后的描述性参照，不改原资格。

5套正式比较45条角色路径、33个唯一账户身份；2个附录另新算6个固定参考账户，并读取12条原候选/Base角色引用，共39个唯一账户身份。被拒关联计划在登记前退出，0新trial/账户；之后1个零账户工程恢复诊断将残留方向收束，中央回到broad_search。补验6个新参考账及12条原账读取未包入官方阶段时钟，消费单列、计时缺口保持未知。02阈值日与主导排名、03冷却期28日未持仓等口径补充均保留原件；原README第03概括已另文勘误，未改其冻结SHA。

父[正式原账验收](receipts/round-02/current-check.json)通过；[补充原账核验](receipts/round-02/supplement-native-check.json)从NAS异目录恢复六新账，核18条角色引用的manifest、身份、三情景指标、双期摘要及实际参与，未重算交易。子定向pytest 30 passed、7 skipped，76文本扫描与31脚本编译通过；父补充验收定向pytest 1 passed，见[QA证据](receipts/round-02/qa-evidence.json)。

子提交f9f4a2212ef588b8df019aa68ca747b4f47782e2已合main，原工作区已整体保全至D:/quant-research-cleanup/20261001/aer-ten-rounds/quant-research-aer-ten-20261001-02，搬移后SHA、NAS及preflight通过。见[合并](receipts/round-02/merge.json)、[保全](receipts/round-02/retirement.json)。原候选/对照报告与失败证据保留，无正式替代、新认证Base或生产变更。


### 第3/10轮 AER237：五项正式比较完成，改善连续父仍未胜简单配置

[研究与逐项复盘](../research-dc6221b552e145bcb3b42565746fb284/README.md)，另读[行业组与历史强参照追加说明](../research-dc6221b552e145bcb3b42565746fb284/candidates/AER237-01/addendum.md)。中央completed、N/M/R=5/5/5、ready=true；全新代理oct01_aer_round03，前驱AER236。五项普通/20bps/T+2年化依次为：01行业领先两只−3.560/−6.829/−3.874%；02离散下行保护−0.560/−2.688/−2.415%；03相对价格回归−2.770/−6.009/−4.854%；04波动加速退出−0.013/−3.604/+0.138%；05长债双负缩久期+2.347/+0.181/+2.539%。全部未获原资格。

01三情景均输精确行业分化父，普通风险及费用上升；六行业在三情景均有真实新买/持有，原始通用复盘保留，追加解释与中央反思明确削弱集中赢家命题。02比连续父三情景分别改善0.199/0.478/0.204个百分点，但普通费用略高，未持续胜旧固定各半，对Base只有高成本情景占优。03真实风格切换后仍三情景输固定红利；04股债切换33次，却收益、风险和费用均输固定十年债。05双负仅39日、两债各8次新买，仍三情景输固定十年债；普通设计功效94.056%不能替代只有5个目标/有效事件的缺口，成本功效12.627%，原12事件门保持。

正式比较5次、45条原生角色路径，逐结果核实45次新计算/0计算复用；33个唯一账户ID只体现跨项Base身份重复，代表账户另新算1次。两直接父由旧冻结公式在同来源重放各26,796格，最大差0；原空检查数组保留并以独立回执补证，不宣称旧目标文件字节相同。复用复盘脚本的旧kind/资产映射在首项报告执行前校准；README对Base逐情景措辞与new/reused口径在封存前校准。没有新增修复候选或账户重算。

父[验收](receipts/round-03/current-check.json)通过全部五比较的原账、v2全期/新规则双期摘要、复盘与NAS引用；另审阅三情景行业组原账审计及精确父重放。末次74文本扫描、33脚本编译通过，定向pytest 30 passed、7 skipped；重复跑相同用例不累加独立测试数，见[QA证据](receipts/round-03/qa-evidence.json)。支持包1544文件和五账户bundle均完成异目录回读。任务3478.578秒（57.976分钟），阶段覆盖64.239%，未覆盖1243.963秒继续保持未知；官方时钟46新算/0复用包含代表账户。

子提交9fe997bf0325d76c745c8c0d01f9d5437a559626已合main。原工作区连同9份未提交临时编辑脚本整体保全至D:/quant-research-cleanup/20261001/aer-ten-rounds/quant-research-aer-ten-20261001-03；搬移后SHA、NAS及preflight通过，无lease/pending，见[合并](receipts/round-03/merge.json)、[保全](receipts/round-03/retirement.json)。没有正式替代、新认证Base或生产变更。
