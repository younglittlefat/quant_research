# Quant Research

独立的量化研究框架：以较少的公共概念，把研究假设转成可复现、可比较、可追溯的证据。

版本 0.1.0。自适应 ETF iter196、FIRE40、趋势42、中大盘 EMN53 各完成 15 个子项，共 60 项；6 项仅保留观察，0 项满足完整晋级要求。四条研究流程已在独立工程运行。旧系统数据采集桥接位于 tools，安装包及冻结快照回放不依赖旧工程。

- [开发计划与进展](docs/development-plan.md)
- [架构与设计决策](docs/architecture.md)
- [迁移、研究与验收合同](docs/migration-contract.md)
- [研究结论与实操改进](reports/initial-v1/README.md)
- [五项架构验收](docs/architecture-acceptance.md)
- [其他 agent 速查与接手](docs/agent-handoff.md) / [深度复盘现状与计划](docs/deep-review-plan.md)
- [数据准入](docs/data-access.md) / [归档与复现](docs/reproducibility.md)

## 开始使用

在工程根目录使用 Python 3.10。以下为 PowerShell：

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-replay.txt
./.venv/Scripts/python.exe -m pip install -e '.[test]'
./.venv/Scripts/python.exe examples/first_research.py
```

示例是合成分红核算，不需要外部数据。真实回放需要先按归档说明恢复快照：

```powershell
./.venv/Scripts/quant-research.exe run --lane all --snapshots artifacts/snapshots-v2 --out artifacts/runs/initial-v2
```

已有结果会校验哈希并读回；如需全部重新计算，将 --out 指向新的空目录。来源或代码改变而仍使用旧目录，冻结检查会拒绝。--lane 也可选 adaptive_etf_rotation、bank_fire_cashflow、trend_following、equity_market_neutral；--limit 1 可检查首项，不能将部分执行计为整轮完成。

全新研究前先查旧结论，例如：

```powershell
./.venv/Scripts/python.exe tools/check_research_memory.py --formula 'equity_market_neutral:research_productivity:native-v1'
```

该已关闭/观察定义在无新证据时返回退出码 2。精确 key 见 decision_index.json；新 key 仍需语义检索。当前检查是独立工具，尚未强制接入运行器。

快速查看四 lane 或单个子项，可用只读工具 `python tools/research_status.py` 或 `python tools/research_status.py --item F40-04`。它直接读已提交的汇总与决策，明确区分标准化诊断和尚未完成的完整深度复盘。

## 实现与边界

core 管实验身份、比较及独立审计；markets 管原生现金/ETF 核算；lanes 管公式、目标与约束；adapters 管快照和持久化；CLI/runner 顺序执行。未复制旧 harness、平台发布和调度依赖。

已验证 396 份账户的 3,312 张表，11 项测试、6 个原生 Base 对账和 5 个独立安装包重放均通过。财务首发版本、FIRE 整数手配置、晚间形成合同表达及负结果自动准入等限制见报告。本轮未替换生产信号。

部分原生市场代码继承 AGPL-3.0-or-later 许可，见 LICENSE.md 与 docs/migration-source-manifest.json。
