# Agent 与研究存储迁移到 D 盘

用户于2026-12-11授权将Agent历史、worktree、临时文件和研究缓存迁出C盘，已关闭Codex桌面。本次为本机存储维护，不创建研究任务或重算账户。

## 已完成

- `C:/Users/zijunliu/AppData/Local/QuantResearch`完整迁至`D:/agent-data/QuantResearch`，原位置建立目录联接。109,874文件、44,641,017,276字节逐文件SHA-256及目录结构核对一致后才移除C盘副本；现役Rust工具链、安装版本、配置、缓存及账表引用均保留，不放cleanup。
- T3 worktree根指向`D:/agent-data/t3-worktrees`；OpenCode缓存与配置分别指向`D:/agent-data/opencode/cache`、`config`；pip默认缓存位置指向`D:/agent-data/package-cache/pip`。均由原路径写入探针确认实际在D盘可见。
- 用户级`TEMP/TMP/TMPDIR`指向`D:/agent-data/tmp`，`BLIND_ORACLE_CACHE_DIR`指向D盘原缓存，`NPM_CONFIG_CACHE/UV_CACHE_DIR/PIP_CACHE_DIR`指向D盘package-cache下对应目录。原值保存在外部操作记录，不改凭据。按新环境启动Python的`NamedTemporaryFile`实测为D盘路径。
- 移动研究服务前读中央队列：845成功、8 replay_failed、1 seal_failed、2 verification_failed，活动及排队作业0。暂时停两项Rust计划任务和8788，迁后按原配置启动。52525服务与worker均运行；默认客户端安装解析到D盘，原`81d4b2d2e84f47019740e652d5f2f0cd`八账户`verify --tables`通过。8788恢复13个批次及6个完成无入围状态。
- 迁移后C盘可用约70.46GiB（迁前28.63GiB，其他后台写入会造成波动）。没有改变NAS/MySQL、金融定义、冻结路径字符串或服务程序字节。

## 等待当前 T3 退出

Codex桌面关闭不代表当前T3使用的Codex app-server关闭。OpenCode数据、Claude目录以及npm缓存的原子目录切换实测被占用而拒绝；没有删除这些源目录。OpenCode与Claude的已复制临时副本移入`D:/cleanup/agent-migration-staging-20261211`，避免退出时数据库WAL变化导致旧副本混入新迁移。npm缓存因另一个项目的现有npm进程仍在使用，原C盘副本保留，后续进程通过用户级缓存变量使用D盘已复制缓存，不停止其他项目。

一次性计划任务`QuantResearch-AgentStorageMove-20261211`已通过仓库无窗口启动入口启动，等待T3、Codex、OpenCode、Claude及Antigravity退出，不杀这些进程。它随后迁移OpenCode数据、Claude、Gemini/Antigravity、共享skills、完整`.codex`、完整`.t3`、T3桌面数据、Playwright浏览器缓存及Codex桌面LocalCache。保留已有junction，不复制其目标；逐文件验证后切换并写探针。全部完成后载入D盘环境重新打开T3，并注销此一次性任务。当前报告只记录已准备并等待退出，不宣称余下目录已迁完。

操作脚本、源目标清单、旧环境、逐项摘要和状态保存在固定目录`D:/agent-data/migration-20261211`；`finish-status.json`以`completed`表示余项完成，`failed`保留具体故障。`completed.jsonl`保留每个已切换目录的源、目标、文件数、字节数及整体摘要。`service-readback.json`为迁后原服务账表读回。不要在此一次性任务完成前删除操作目录。

源码未修改。初次串行全量哈希主要耗于大量小文件，记录原中止后使用8线程核相同全部字节，未削减核验范围。最初服务查询把指针误当版本名、PowerShell5不支持`ConvertTo-Json -AsArray`和临时探针的命令行引号错误均已纠正；无金融运行被提交。现役8788首次启动未就绪时出现一次连接拒绝，随后确认监听和API读回成功。

## 首次退出后的失败及修正

09:06:23的退出后迁移未完成：PowerShell5拼接两个反序列化数组时保留了`value/Count`包装，最终清单并非平面的`source/target`对象数组。`GetFullPath`在第一项即报路径形式不合法，未触及剩余会话源目录。用户重新打开T3后Root核实`.codex`、`.t3`及OpenCode数据仍为C盘实体；此前41.575GiB研究目录及worktree联接保持有效，C盘可用约70.13GiB。首个错误状态和畸形清单保留在操作目录。

已用Python重新写入12项平面清单，去掉原计划中应保留的活动npm缓存及已迁pip项。在实际迁移入口增加整份清单字段检查和只读`-CheckOnly`，退出等待前即预检，不再到关闭应用后才发现格式问题。真实畸形清单确认在任何文件操作前被拒绝，修正清单12项全部通过。同一入口已实际完成38文件的Claude Node缓存复制、全字节核验、切换和探针，剩余11项待退出迁移。已重新启动一次性任务；成功和失败都重新打开T3，状态文件明确区分两者，不能以T3重开本身判断完成。
