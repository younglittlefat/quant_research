# 自适应 ETF 新十轮研究：2026-10-01

用户要求继续再来十轮自适应ETF研究，沿用上批每轮全新 gpt-6-sol / xhigh 子代理、独立worktree、严格串行与父核验后逐轮合main的安排。每轮至少5个不同候选完整同cohort比较，全部已回测候选逐项复盘；真实Base、本金50000及原科学门以中央合同为准。

中央接手显示上批AER234已completed，下一新轮从235领取，无lease或pending。上一run为research-83106ab18190477b91e5c172c35b33a3。本批已完成并验收合入第1/10轮，后续按串行顺序继续；进展以每轮中央回执为准。

临时worktree和父产物在NAS归档、异目录回读及后续引用核验后保全到D:/quant-research-cleanup/20261001/aer-ten-rounds，供用户自行删除。主仓库、长期来源及Round3历史依赖保留。

环境沿用已验证量化解释器，由mxd_yolo3 conda环境启动，显式绑定当前worktree/src。上批环境排查原文见[环境说明](../aer-ten-rounds-20260930/environment-note.md)。本批基线及父设置回执保存在receipts。

## 本批进展

### 第1/10轮 AER235：五机制完整交付，无合格替代

[研究与逐项复盘](../research-1583e8987c014d4fa4baabee11314095/README.md)。中央task已completed，N/M/R=5/5/5、ready=true；独立代理oct01_aer_round01，前驱AER234。普通情景五候选年化分别为−2.983%、+1.778%、−3.663%、+2.156%、−3.358%，真实Base为+0.624%；全部未通过原科学资格门。久期费用门槛胜频繁切换父，但低于同口径历史固定十年债；相关性选择的增量在20bps反转；低开收复虽胜弱价格控制，仍输固定红利。

正式trial 7、已登记且有账户的比较6（5完整、1部分）、零账户失败1，合计49条角色路径及34个不同账户身份。参与声明原始四账户失败、R1目录失败、R2修复和首次closeout缺blocked交付拒绝均保留，不增加候选数；买入/总成交笔数勘误与收益前费用校准亦保留。父核验全部比较的v2双期账户摘要、原生表、必要复盘及NAS；[验收](receipts/round-01/current-check.json)、[QA证据](receipts/round-01/qa-evidence.json)。子定向测试46 passed，42文件扫描/编译/JSON检查通过，后续补登脚本另扫描编译；父基线11 passed、1 skipped，跳过项不计通过。

子提交28816b37c1c7f19851c5693eae00b9d608ad0099已合main，工作区经原件归档与回读核验后整体保全至D:/quant-research-cleanup/20261001/aer-ten-rounds/quant-research-aer-ten-20261001-01。搬移后SHA、NAS与preflight通过，无lease/pending；见[合并](receipts/round-01/merge.json)、[保全](receipts/round-01/retirement.json)。没有正式替代、新认证Base或生产变更。
