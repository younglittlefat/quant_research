# 每日交易与数据调度

Windows 任务计划程序以 `QuantResearch-Daily-` 为前缀管理七项工作。时区为上海，触发日为周一至周五。策略和执行器继续从现有工作区读取交易日历、持仓、当日委托、数据就绪标记和策略配置。研究候选的影子观察有独立任务。

| 名称后缀 | 北京时间 | 作用 |
| --- | --- | --- |
| pcf | 08:35 | 调用 Ubuntu 数据程序，采集当期上交所 ETF 申购赎回清单 |
| backend | 08:50、22:20 | 启动或重启已有 API 和前端，并核验服务健康 |
| wake | 08:55、22:25 | 沿用原机身唤醒和 90 分钟等待窗口 |
| signals | 09:00 | 通知后端按原交易日、数据就绪、去重和通知规则生成信号 |
| trade | 09:35、09:50、10:10、13:05 | 通过同花顺执行。13:05 只核对并续跑当日未完成的交易 |
| refresh | 22:30 | 刷新 Tushare、策略依赖及就绪标记，核对批次后运行非阻塞更新 |
| after-close | 22:30 | 在同一后端进程中完成成交记录和持仓对账 |

[schedule.json](schedule.json) 定义时间、任务时限、解释器和工作区。[run.py](run.py) 是共同入口。[refresh.sh](refresh.sh) 和 [pcf.sh](pcf.sh) 管理数据步骤，Windows 按需启动 WSL。Ubuntu 用户的 crontab 不再承担这两项工作。保留原 Linux 工作区路径，以便历史数据就绪文件和日志引用可以继续解析。

信号和收盘同步仍在 API 进程里使用原锁和任务状态。Windows 登录会话的具名事件唤起相应工作，后端只在原来的 3 分钟或 10 分钟窗口内按原间隔重查。调度返回码记录窗口运行情况，各策略结果和成交状态查原业务报告。单独的持仓和成交历史定时器在本机原配置中均关闭。若改动信号或对账时刻，同时对齐运行配置的业务窗口和 Windows 触发器。

## 部署与检查

运行账户需已登录 Windows，可访问原券商桌面、Windows 和 WSL 的 backtesting 环境、行情服务及数据库。WSL 使用指定的发行版和用户。Windows 将已有 MySQL 环境变量按名传给数据进程。Tushare 使用数据程序原有的凭据来源。凭据值不写入调度配置、任务参数或回读记录。

1. 本机 Windows 后端兼容入口在 backtesting 主干提交 `6096a2bd7`。首次切换选在交易窗口外，先导出原三项 Windows 任务 XML，确认相关任务空闲。用管理员权限运行 `install.ps1 -Stage` 登记禁用的正式任务，`install.ps1 -Probe` 登记仅手工启动的检查任务。切换完成后的例行重新部署使用 `install.ps1`。
2. 用清单指定的 Windows Python 执行 `backend_owner.py windows`。它仅在原本地配置中加上 `windows_tasks: true` 并接入本目录模块。重启原 API 使配置生效，确认后端健康并通过 signals 和 after-close 两个事件探测。原策略启用状态、时间窗口及券商配置由 backtesting 持有。
3. 运行各 `-Probe` 任务。核对任务的实际启动时间及返回码。trade 探测真实策略范围和券商配置，避免普通业务 dry run 覆盖当日状态。成交去重、交易时段保护和业务 dry run 另用引擎的隔离测试。pcf 只读抽取一只 ETF，refresh 校验凭据来源、数据库连接并展开已启用策略的数据计划。
4. 禁用原 Windows 任务，用 `migrate_cron.py retire <备份文件>` 精确移除两条旧 cron。启用七个正式任务，逐个回读操作、工作目录、周几、时刻、登录身份、重入策略和下次运行。核对后注销原三项和临时 Probe 任务。在交易窗口外完成该步骤，避免手动触发正式交易任务。

查看任务可在 PowerShell 使用

```powershell
Get-ScheduledTask -TaskPath '\' -TaskName 'QuantResearch-Daily-*' |
    Get-ScheduledTaskInfo | Select-Object TaskName,LastRunTime,LastTaskResult,NextRunTime
```

入口日志在 `artifacts/daily-ops/logs`。每个数据更新步骤仍写原工作区的业务日志。任务退出码、策略就绪状态和券商成交回报分别检查。

交易恢复版本需要同时部署 backtesting 执行器和本目录脚本，再重新登记任务并重启后端，使计划任务与后端使用同一个 Windows 同花顺互斥锁。先核对现有执行进程和券商当日委托、成交，保留旧故障回执。计划任务给交易子进程 12 分钟，超时前的 Python 调用栈写入本次 stderr。无窗口启动器管理这次执行的进程树。

交易启动日志按北京时间归档到引擎的 `results/evidence/ths_trader/auto_trade_workers/launcher`，同目录的每次执行子目录有独立 stdout 和 stderr。业务回执、逐阶段事件和截图在 `results/evidence/ths_trader/auto_trade`。交易证据保留当天及此前 14 个自然日，截图为质量 95 的 JPEG。旧版累计启动日志仍在原路径，生产迁移时单独核对其近 15 天内容。

## 回退

在空闲窗口禁用七个正式任务。用部署时的同一解释器运行 `backend_owner.py backend`，恢复原 API 定时器配置。用 `migrate_cron.py restore <备份文件>` 恢复 cron，若发现后来又改过 crontab，按备份逐条合并。用原始 XML 重新注册三项 Windows 任务，重启后端、检查健康状态和下一触发时间后，移除已禁用的新任务。两套交易任务同时启用会产生重复调度。

## 2026-11-21 本机验收

七个检查任务均由实际 Windows 计划任务身份运行并返回 0。数据探测读到 510300 的 300 条成分记录，交易探测解析出趋势、银行等权、FIRE、AER 四项可执行策略。已通过实际后端重启、两个会话事件访问和独立事件成功／失败回传测试。Windows 迁移边界测试 4 项、Linux 数据编排测试 3 项、原引擎隔离回归 77 项通过。Linux 测试覆盖依赖失败时停止发布就绪标记。当天为周六；首个自然运行日为 11 月 23 日。原任务 XML、cron 和探测结果保存在 `artifacts/daily-ops/cutover-20261121`。
