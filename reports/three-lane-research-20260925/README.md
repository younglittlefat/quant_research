# 2026-09-25 三条研究线

用户授权新一轮自适应ETF、FIRE和趋势研究，各启动全新的gpt-6-sol / xhigh子代理，使用三个独立worktree；父核验后合入主仓库，临时工作区移到D盘由用户自行删除。沿公共skill严格串行AER→FIRE→趋势，每lane至少5个不同候选及全部经济复盘，研究完成、历史领先与正式替代分别判断。

当前状态：自适应ETF223已新建中央任务`research-1a74de7e680c4d6797bff8270c237f8c`，FIRE47和趋势60按顺序接续。实际状态以中央记录及最终完成回执为准。本页在全部完成后更新为真实结论，不提前宣称收益改善或替代。

- 主仓库起点：`7ce1fb45e604a203d00fda5b596c4bea9c45b749`。
- 工作区：`D:/git/quant-research-worktrees/sep25-aer223`、`sep25-fire47`、`sep25-trend60`。
- [开始前检查](receipts/setup.json)：五lane预检通过、无lease/pending；AER5万元、FIRE100万元、趋势10万元，真实Base和科学门沿当前合同。
- 基线：`test_research_evolution.py`及`test_aer_required_sleeve.py`共32通过。父保全/计时工具相关fixture为5通过、11跳过，NAS另以真实归档回读核验。四个一次性协调脚本控制字符与py_compile通过。
- 上轮待删除文件已集中于`D:/quant-research-cleanup/20260923/research-efficiency-round11/`；八份临时脚本于本轮开始再次核SHA及NAS回读，未删除。
- 本轮完成后临时工作区移至`D:/quant-research-cleanup/20260925/three-lane-research/`；主仓库和R3历史依赖不在删除范围。该目录内有用户删除说明。

本次是新研究轮，不另编号为工程Round12，不默认扩展公共内核/数据或缓存平台。使用本量化仓既有`.venv`，PYTHONPATH明确绑定实际worktree。父任务不与子代理并行回测，旧研究代理不复用。
