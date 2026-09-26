# 2026-09-26 五条研究 lane 临时产物保全说明

清理根：`D:/quant-research-cleanup/20260926/all-lane-research/`。本轮清理采取搬移保留，未直接删除研究产物。五条 lane 的有效代码、报告、更正与失败证据均已合入 `D:/git/quant-research` 的 main；正式账户及内容哈希原件在 NAS，可异目录取回。父最终归档和收口状态见同级 `completion.json`。

| 清理根内目录 | 来源和内容 | 核验依据 |
|---|---|---|
| sep26-aer224 | 本轮 AER 224 完整退役 worktree | receipts/adaptive_etf_rotation-retirement.json |
| sep26-fire48 | 本轮 FIRE 48 完整退役 worktree | receipts/bank_fire_cashflow-retirement.json |
| sep26-trend61 | 本轮趋势 61 完整退役 worktree | receipts/trend_following-retirement.json |
| sep26-equity56 | 本轮股票 56 完整退役 worktree | receipts/equity_market_neutral-retirement.json |
| sep26-fsta9 | 本轮 FSTA 9 完整退役 worktree | receipts/financial_sector_tactical_allocation-retirement.json |
| equity56-external-readback | 原 D:/bt_shared_data/quant_research/emn56-readback，717 个临时回读文件 | receipts/equity56-external-readback-preservation.json |
| fsta9-external-readback | 原 D:/quant-research-readback/20260926/fsta9，467 个 campaign/source/support 回读文件 | receipts/fsta9-external-readback-preservation.json |
| implementation-calendar-readback | 日期校验兼容检查的 15 比较、258 角色证据回读副本，无经济账户重算 | receipts/implementation-calendar-compatibility.json |
| parent-temporaries | 第一阶段父测试 fixture、编译缓存和日志，共 1680 文件 | receipts/parent-temporary-preservation.json |
| fsta-fix-temporaries | 月末修复 fixture、编译缓存和日志，共 1670 文件 | receipts/fsta-fix-temporary-preservation.json |
| main-pytest-cache | 主仓库本轮更新的 pytest 缓存，连同旧缓存条目保全，5 文件 | receipts/main-pytest-cache-preservation.json |
| fsta9-pytest-17 | 最后 6 项 FSTA 测试的两个实际空目录和搬移时产生的空占位目录，0 数据文件 | receipts/fsta9-pytest-17-preservation.json |
| parent-payload、parent-readback | 父最终报告/入口/公共修复及回执的归档副本、NAS 异目录回读和最终时钟 | completion.json 中 bundle/readback/final_clock_ref |

五个 worktree 均在中央 completed、无 lease/pending、归档可取回并经父验收后搬移；搬移前后再次核 SHA 与 NAS。已撤销对应 Git worktree 注册，当前仅 main 与 R3 历史依赖工作区。清理根内这些副本可由用户自行删除；不要将其旧 `.git` 指针当成仍有效工作区。

保全过程有两项真实问题。月末修复首次保全脚本假定失败复现生成了 basetemp，但该组用例未申请 tmp fixture，目录实际未创建；脚本在任何搬移前停止，v2 仅允许这一已确认不存在路径，其余文件逐 SHA 搬移。原脚本、失败及修正版均保留。

另一次 PowerShell 跨 C/D 盘搬移 pytest-17 时，在移动空目标目录后遇到指向原 C 盘路径的符号链接而中止。两个实际测试目录已在 D 盘，确认没有数据文件；`C:/Users/zijunliu/AppData/Local/Temp/pytest-of-zijunliu/pytest-17` 中仍留两个符号链接及其容器，外层 `pytest-current` 也保持。没有跟随链接删除目标，也没有自行删除链接；此处不是“所有系统临时目录均清空”的声明。无法准确归属本轮的 pytest-15/16 原位保留，不按日期批量清理。

不得删除主仓库、NAS/MySQL正式原件、`D:/git/quant-research/artifacts/research-inputs/round5/fsta` 等长期来源、共享数据根，或 `D:/git/quant-research-r3-acceptance`。主仓库本轮父 artifacts 仅保留最终 timing.jsonl，中央 session 投影和历史依赖缓存继续保留。生产调度配置由最终 SHA 验证保持。
