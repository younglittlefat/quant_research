# 趋势研究主干整合与worktree撤销

用户授权：“好，按你的来做，合并没问题后再删掉这个worktree”。本次对象是D:/git/quant-research-worktrees/trend-continuous，其他worktree不删除。

趋势分支eb79fc3的完整代码、测试、报告和历史已通过合并提交1eb4a12进入D:/git/quant-research/main。唯一文本冲突位于continuous-research-usage.md，已同时保留历史验证规则与资源不设限语义。旧backtesting仓库的3个10万元配置／文档提交已快进到其main（d41cdb969），当前脚本不再从trend-capital-100k读取配置或加载包。

原worktree的10个artifacts子目录原样迁到主干artifacts；逐目录确认迁移前后卷号与文件ID一致，未重写冻结文件。包括旧研究、失败、恢复副本及此前被审批拒绝删除的测试目录，全部保留。原始NAS对象和Git提交历史保持不变。

141个当前原生运行依赖文件按原哈希核对通过；原runtime保留，另生成仅修改12处路径的runtime-mainline.json。中心mandate的mainline_runtime_ref指向该运行投影，mainline_migration_ref指向本次说明。新研究可使用此主干路径投影，但仍须独立注册执行合同；它不产生新的经济证据。旧版本复现继续使用原冻结代码、合同与NAS哈希，不能直接改写旧runtime。

删除后的独立检查发现旧准入以完整引用（包括路径）比较account_code_ref。该字段恢复为原准入中的冻结引用，由NAS按哈希解析；其他76个有效引用位置已迁移。原准入未修改、未放宽为新的比较规则。首次路径迁移版本及这次修正都保留在中心历史。

## 验证

- 量化环境192测试通过、8项按原条件跳过；原生环境另17测试通过及8个subtest通过。最初整套测试在量化环境缺backtesting／bokeh，后按实际运行边界分别执行，未增加内核依赖。合计209测试通过。
- 主干独立回读并审计普通、双倍滑点、T+2三条1473日原真实Base账户；本金100000元，全部通过，未重算账户。
- 主干可加载冻结run_daily_signal函数、28249条Base行情、8条事件及原信号缓存；未执行信号或交易。
- 中心历史试验、used、样本暴露、统计确认和原判断保留；trend_following保持暂停。AER中心账本不修改。

## 接手

工作目录为D:/git/quant-research。读取中心research handoff --lane trend_following --compact以及[最新趋势结果](../trend-risk-recent-v1/README.md)，之后按用户指令开展研究。

量化测试使用D:/git/quant-research/.venv/Scripts/python.exe；早期账户／组合及打包测试使用已有D:/miniconda3/envs/backtesting/python.exe，并将D:/git/backtesting加入PYTHONPATH。原生生产函数由原NAS冻结引擎和支持代码加载，不从临时worktree取代码。

最终主干状态、中心版本、NAS归档及worktree是否已删除，以本目录receipt.json为准。本次没有启动goal、候选研究或实盘操作。
