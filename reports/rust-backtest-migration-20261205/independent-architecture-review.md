# 四条研究线 Rust 回测迁移独立审查

2026-12-05。审查范围为趋势、FIRE、AER、红利的正常服务路径和既有签名账务。四条线各 10 个不同策略是抽样单位。完整角色、费用和延迟属于同一策略的核对维度。其他研究线暂列二期；这四条线内尚未移植的现役 runner 仍属于一期。

## 审查结论

| 优先级 | 发现、影响与处理 |
| --- | --- |
| P1，采用前 | 初审时资金回放直接在持发布私钥和队列写权的进程执行，审核子进程也使用相同 Windows 身份。后续代码已将回放移入固定子进程，审核重新读取登记计划并核对签名交接；目前仍共用 Windows 身份，正式密钥与写权隔离待部署。[执行与签发调用](../../rust/backtest-service/src/worker.rs) · [阶段子进程](../../rust/backtest-service/src/worker_audit.rs) |
| P1，覆盖范围 | 初审时正常 worker 只接入趋势历史适配器。后续 FIRE 特定历史合同、AER 无原账对照合同和红利 DCS 已接线；四条线各有一笔工程工单签发，DCS 首个工单的审核交付失败也予以保留。其余一期金融路径仍待移植，不能据此切换现役服务。[分派](../../rust/backtest-service/src/worker_runners.rs) · [最新证据](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展) |
| P1，本轮已修 | AER 审核曾将账表自报的应收款直接加入 NAV，只要求形成日在成交日前，并允许零成交行直接跳过费用核对。多个字段同时有误时，等式仍可能成立。现从登记日持仓、除息日和实际支付时钟推导开收盘资金，按实际形成事件及执行延迟核委托，核对冻结目标对应的应有数量和缺失委托。[订单](../../rust/backtest-service/src/aer_ledger_audit.rs#L143) · [来源事件](../../rust/backtest-service/src/aer_ledger_audit.rs#L193) · [逐日余额](../../rust/backtest-service/src/aer_ledger_audit.rs#L278) |
| P2，性能 | TREND62 既有完整工程签发作业的回放、审核和封存分别用时 4.63、7.05、58.87 秒。后续去除同一包的重复回读并按内容去重写入，保留每个逻辑源、签名前和成功事务前的核对；同一 DCS02 账表树的工程计时为 46.38 → 40.70 → 36.54 秒，账表和 bundle 一致，缓存未清空。该结果不代表全链路加速。[原运行与 A/B](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展) · [归档写读](../../rust/backtest-service/src/worker_archive.rs#L75) · [签发及成功事务前回读](../../rust/backtest-service/src/worker_signing.rs#L84) |

### 普通历史计划的接入

独立复核确认，现有 `admit.py history` 登记的是原历史合同，而趋势和 FIRE 的 Rust 适配器目前只接受迁移专用 schema，并要求已签发的旧服务回执。旧签可以作为历史账务对照来源，但不应成为新账户首算的前提。后续应直接识别原登记的 schema，按冻结的 provider、信号机制、账户条款及实际实现能力分派；先从新账和冻结来源独立审核、计算评价，再按原合同需要单独比较旧账。有旧账精确对照的历史回执与无旧账的首算回执须使用各自适用的审核版本。

已核实 TREND62 的 packet 可从原计划的 provider 引用取得，其行情和权益引用来自 packet；FIRE 样本的市场 manifest 可从原 provider 的快照路径取得，并以原 `source_identity` 核对。角色、真实 Base、资本、费用、时钟、来源摘要与金融审计仍须按原合同验证。当前趋势矩阵和 FIRE 物理账分组及两者的审核、评价和封装仍与旧签耦合；必须拆开这些依赖，不能仅删除验签检查或把未实现的机制指向近似实现。现有原 schema 的普通执行仍待接线。[原准入](../../ops/backtest_service/admit.py) · [趋势矩阵](../../rust/backtest-service/src/trend_base_matrix.rs) · [FIRE 市场与分组](../../rust/backtest-service/src/worker_fire.rs)

仅含 Rust 可执行文件的安装现在复用 `client_release` 指定的既有 Python 准入工具源码，计划仍登记在目标 Rust 安装并绑定其构建；旧 Python 安装继续使用原路径。新旧两种安装的本地准入定向测试均通过。这项兼容修复不增加任何 runner 能力。[源码选择](../../ops/backtest_service/admit.py) · [验证](../../tests/test_admit_native_variant.py)

## 独立审核与正常部署

现有 TREND62 核验先校验受信旧回执，再逐字段比较八类持久化账表，同时由另一条账务路径用冻结市场重建现金、持仓与权益。经济比较、成本和延迟指标、最差 20 日及按交易证券归因从新账重算，再和旧签评价核对。行业归因缺少冻结行业映射，执行注入未覆盖，独立策略信号和 PIT 首发亦未认证。这些限制应留在回执内。对应的正常工程运行是 `887df11972974336a0698e8e04e5e49a`，证据为 `c0e9ed61a575f1c56f56b6f91efe5373377a20e2311c2dfa2d3733a2b3c110bc`。[新旧账及冻结市场复核](../../rust/backtest-service/src/trend_base_verify.rs#L154) · [评价及压力](../../rust/backtest-service/src/trend_base_evaluation.rs#L224)

### 本机权限实查

在标准本机安装目录查得 Rust 工程安装 `rust-trend62-94f226bb6016`，实测可执行文件摘要与登记一致。安装登记了不同的审核公钥和签发公钥。安装目录、可执行文件、已登记计划、安装配置、审核私钥和签发私钥均由继承 ACL 向同一 `zijunliu` 账户授予完全控制。NAS 归档根及工作根的 ACL 只列出当前 SMB 身份的完全控制权限。46 个回测计划任务均由 `zijunliu` 以交互登录和有限运行级别配置，当前研究会话则实测具有本机管理员权限。本机未加入域，现有计划任务和 Windows 服务中均未发现受控的计算、审核或协调者身份。

从现有进程及用户环境均能取得同一套 `MYSQL_*` 配置。只读 `SHOW GRANTS` 显示该登录在所用数据库具有 `ALL PRIVILEGES` 和 `GRANT OPTION`。初审时资金回放直接在协调进程执行，审核也未独立绑定登记。后续源码已将回放拆为固定子进程，审核从受保护登记重新取计划，并验证协调者签名绑定的 run、计划、build、owner 及回放摘要；两项非资金测试通过，证据 `953e1d903b3bbce5fa6f999de5ae91d3d9c77b27dfe3c2ff963dfe5213d6eb35`。两个子进程目前仍使用同一 Windows 身份，清理环境变量并不建立正式权限隔离。本次权限实查只读取安装、任务、ACL 和数据库授权，未读取私钥内容或运行账户。[目录身份核对](../../rust/backtest-service/src/worker_isolation.rs) · [阶段调用](../../rust/backtest-service/src/worker_audit.rs) · [计划任务身份](../../tools/start_hidden_task.ps1#L40)

### 正式部署所需的最小改动

1. 运营方以独立的非管理员身份运行研究客户端，或将服务放在研究身份无法管理的主机或虚拟机上。由运营方登记协调者、计算和审核三种服务身份及其启动权限，保护程序、配置和计划登记目录。分别配置 NTFS、SMB 和 MySQL 权限。新协调者使用只覆盖适用队列和 CAS 表的服务登录，审核若直接查询运行与领取状态则使用单独的只读权限，计算身份无数据库凭据，研究身份只持已有客户端权限。当前研究账户的管理员权限及共享数据库写凭据均须从正式边界移除。
2. 已有源码将资金回放移入固定子进程；部署时还须用独立受限身份与 ACL 保护进程通道和本次输入、输出。协调者控制每个 run 的上级目录。计算仅能读本计划冻结输入、写本次待核账表。审核从受控只读视图读取账表并写入自己的目录，审核身份独占其私钥。
3. 已有源码由审核按 `trial_id`、定义摘要和 principal 重新取登记计划，并验协调者签名交接的 `run_id`、plan 摘要、build 和 owner；协调者仍核审核签名、角色和 CAS，再按原协议签发。部署时需保障注册计划、交接通道及密钥仅能由对应服务身份修改。[登记查找](../../rust/backtest-service/src/plan.rs#L163) · [审核与签发](../../rust/backtest-service/src/worker_signing.rs) · [服务权限要求](../../docs/research-framework/independent-backtest-service-requirements.md#2-服务边界与权限)

部署验收用实际进程身份核对权限。计算须能读取本次冻结文件及写入 replay，同时验证其读取私钥、修改审核文件或接触队列写权限均被拒绝。审核须能重新绑定当前登记并写凭证，同时验证其修改 replay 或接触签发私钥被拒绝。最后核对旧客户端正常读取和验签。

## AER 只读账务复核

针对已存在的工程 Parquet 重审 10 个不同策略、21 本独立资金账。AER232 的四个角色各有三个情景，其余九个策略各取一份候选账户。覆盖 27,386 个账户日和 5,827 笔成交，完成 363,937 项账户和 9,808 项来源检查。所有核对在原容差内，来源检查最大绝对残差为零。最大账户检查绝对残差为 `1.1641532182693481e-10`，该汇总同时包含金额和无量纲项目。手工账本覆盖交易日收盘兑付及非交易日兑付后首个开盘可用，并验证改动登记日应得份额、应收余额、形成日、零成交费用及漏委托均被拒绝。[独立反例](../../rust/backtest-service/tests/aer_ledger_audit_check.rs#L20)

工程证据 `c231d4cfba8498f6df56937b024c949a13f4fa5c7df5190a9e67d65069ec0685` 已经独立工程 CAS 归档和回读。每格记录旧比较证明、本次读取的账户与计划摘要、审核结果、日志和源码身份。它只读取既有账户；委托优先级、现金竞争时分配、策略性延迟原因、独立信号和服务签发仍需各自的证据。三个从旧签形成目标起步的历史样本只支持目标之后的账户复核。

后续改动取消了 AER 两个工程适配器按具体策略编号分派的逻辑。五种 AER255 机制从受信合同的机制名称、代码版本、参数、时钟、窗口及证券顺序生成目标。历史账务适配器按声明的来源合同及账户引擎取市场，核对候选账户角色、cohort、签名成员路径、目标文件摘要及 manifest 中的对应表。调用方仍须通过原签名验出账户。两者均未接入正常 worker。[原生机制](../../rust/backtest-service/src/aer_core_market.rs#L88) · [签名形成目标](../../rust/backtest-service/src/aer_historical_witness.rs#L59)

改动后重新核对受影响的八个既有账户。五项原生形成的目标共 114,532 个权重值，与此前完成旧签对照的持久化数据逐位一致。三项历史见证的 154,660 个权重值在读取及市场投影后逐位相符，错 cohort 和错目标摘要均被拒绝。八本账全部通过增强审核。此轮证据 `01177b9da81359b2973524877ec3d00586394ca62e6031ca47938f616839d92b` 已归档及回读，并关联前述 21 本账的证明。首次编译遇到并行改动中的 `worker_archive.rs:86` 类型错误。此次验收只编译两个 AER 测试目标，使用原锁文件及 release 配置。完整服务构建及部署应以集成方验收为准。

初审未将新建的通用 `metrics::stress_concentration` 计入已认证签发路径。后续该组件对 11 个旧签角色的 385 个年度字段完成只读逐位对照，证据 `5e5055a545b1be02b839a1effd31751dce906bf281cd9378d68c81f6784f0af6`；AER 新签工单的压力评价又与旧 Python 只读复算一致。TREND62 的单证券归因仍使用自身实现。[通用模块入口](../../rust/backtest-service/src/metrics.rs#L6) · [趋势专用归因](../../rust/backtest-service/src/trend_base_evaluation.rs#L100)
