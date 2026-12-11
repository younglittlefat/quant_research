# R109 C2：五项V1完成，前三已锁定

当前有效候选 **R01、R02、R04、R05、R06** 已完成V1普通/双倍成本/延迟一日及全部经济复盘。最高R06普通净年化22.084%，未过25%；按冻结顺序锁定 **R06、R02、R04** 交O1。R03与D3完全相同，保留原定义和失败预筛，不能计新候选、不重复跑账户。

[经济结论及失败记录](economic-review.md) · [全部账户/计时/事件原件](bt-archive://quant_research/sha256/c3/5a/c35ac09a6aede00e68ba5ffa9c16bfe1dc79eafe510830e780879e9dfaf04ced) · [锁定前三及O1账户交接](bt-archive://quant_research/sha256/d1/9f/d19fcbd2d65cf374ef094733406ac929ed4159282154defa1364928a85dadbde)。[R01复盘](candidates/R01/review.md)、[R02复盘](candidates/R02/review.md)、[R04复盘](candidates/R04/review.md)、[R05复盘](candidates/R05/review.md)、[R06复盘](candidates/R06/review.md)。下文保留收益前验收发生时的证据与限制，经济阶段已经Root放行并执行。

[认证服务计时](timing.md)补齐状态投影不包含的机器事件；[退出前实际持仓核验](bt-archive://quant_research/sha256/71/40/71401542c91c2509f14f15fbf91c9b4b32f564fa4b7322faa5e55acf72d2da8d)的11次身份全部匹配。各候选 `episodes.md` 列逐次买回与机会成本。恢复入口已验证直接读取最终矩阵、零新增登记；见[恢复保护补充](bt-archive://quant_research/sha256/bb/c8/bbc867cf2b2813d4701776059bf4e313a63d6d6291ef4c38d465acb826924885)。

Root追加授权的[三窗收盘目标交接](followup-handoff.md)已完成并交O1：Early/Recent/2020连续目标、轨迹、起点状态、静态行情输入均归档读回；后续账户0、后续收益读取0。2020连续从2018信号状态截取，账户独立空仓且首形成日为2020-01-21。

[原设计](design.md) · [Root 批准的 R06 补充](r06-amendment.md) · [原冻结](bt-archive://quant_research/sha256/3c/9f/3c9f59df53211d37c93999b1c9bcea8504c30fe10280dd22cdf03cba7aaa3b06) · [首轮目标验收](bt-archive://quant_research/sha256/e8/c7/e8c78d733d581d00ec5a74c2a576ea91caa572eaf5e99d5093d95a8c3f1882c0) · [R06冻结](bt-archive://quant_research/sha256/90/08/90085fb8199e09795f7eeaa9a4adc231fed80a476903a657553c920d26f9f995) · [有效五项验收](bt-archive://quant_research/sha256/9e/1e/9e1eb96c08bac98561cf08d9e28067b9ef253adad6f7e50bd6bed7c9ba97f540)

## 实际来源及目标证据

由中央 R108-D sealed audit `e5c5453788e379ed006b285391c5555a8c3d1e4a510424a2356a3ee914cf7bd1` 读取实际 P/D3/E4 spec，验证三者定义 identity。原 D3/E4 摘要与派工一致；经默认 Rust 服务 `verify` 读回原已完成运行的形成引用，重建三者 candidate/base/neighbor 共九套目标，逐日数值、真实形成日期及空事件全部 exact。同池 broad_liquid_20 三源一致；D3/E4 自身有120天目标不同。

| 原角色 | 原运行 | 原形成摘要 |
|---|---|---|
| D3 | f88e279efb1d4eeeba81c2ebcbd1ff68 | 4353524bc0120dd0c87c19ba0979dcfea9f8ec98cfb6d6eea4e9d38a0cf95884 |
| E4 | c43e2f6324dc4c0c8d225b5d4feaf069 | a5ca5dc42f128c6178e5b6a032c38810de65d6f6c57e1c2c3f79e13dd0568c05 |
| P（只供原始q） | 13d051a433e34893b2f1a8c063978a5a | 01b57a24381b14fe4cfe2c910212038e518040778cd516c305098b7f645728e6 |

冻结行情引用 `eab07392d0ccba103446d4d03965eab0b3cf0487e4a3da2b05fc6ded1aedb1f8` /23,606 bytes。实际 lane 为 adaptive_etf_rotation：17只ETF、50,000元独立空仓、V1 2018-01-02—2024-12-31、1699交易日、85个20日形成事件。固定池的全市场PIT覆盖仍未知；已曝光历史仍为 contaminated_retest。

D3 有14个真实空事件、11次非空→空退出；首次恢复为同领涨者1次、接棒10次。以下“恢复准入”是收盘目标事件，尚不是成交数、实际持仓、活动收益日或功效。

| 候选 | 相对D3改变形成事件 | 改变交易日 | 空形成事件 | 同领涨恢复准入 | 接棒恢复准入 |
|---|---:|---:|---:|---:|---:|
| R01 同领涨-only | 28 | 560 | 42 | 4 | 0 |
| R02 接棒-only | 1 | 20 | 15 | 0 | 11 |
| R04 接棒持续确认 | 24 | 480 | 38 | 3 | 2 |
| R05 分支确认组合 | 31 | 620 | 45 | 2 | 2 |
| R06 旧领涨失去正分资格后接棒 | 4 | 80 | 18 | 1 | 8 |
| R03 无效定义（等同D3） | 0 | 0 | 14 | 1 | 10 |

有效五项两两差异最少80天；R06与R01/R02/R04/R05分别差480/100/440/580天。R02只有1个实际干预，分辨力有限。等待中的后续恢复身份与首次恢复身份不是同一计数，故准入分类总数不必等于首次恢复分类。

## 因果和工程验收

10项 focused counterexamples 通过：无退出、真实空事件、D3身份独立于候选、五种原语义与R06、缺失值、并列导致空事件、前缀、代码改名和日历平移、next-open与+1日映射、R06等待/零边界/持续空仓/准入锁定/再次退出。R06对全部85个实际事件前缀重算 exact；实际代码改名、日历同步平移 exact。既有四项在扩展代码下输出与原冻结仍一致。目标层检查不冒称已验实际成交。

数据只传原 D3 形成目标和形成日 q 给状态机。每个原 D3 空事件保留；通过条件的非空权重原样复制，无新增退出，无改排名或风险权重。R06补充过程复用首轮冻结的q及目标，不再读价格面板。

首轮目标准备内部实测3.497129秒，其中特征形成1.050074秒；R06增量0.763700秒。原冻结准备13.101377秒。首轮只形成一次特征、读回三个旧回执，新账户计算为0；NAS/操作系统底层缓存状态未知。端到端人工阅读、历史检索等未完整计时，不能把机器秒数写成总墙钟。

保留的初始错误：首次合成测试对R01第二次同领涨恢复漏写期望值，修正测试预期后通过；首次冻结被C盘联接逻辑路径与D盘真实路径差异拒绝，统一resolve后成功。二者均发生在新目标/新收益前，未修改金融规则。Root消息首次使用steer时对方已空闲而拒绝，改auto送达。R03失败预筛未被覆盖。

## NAS 引用和集成

| 证据 | SHA256 | bytes |
|---|---|---:|
| 初始冻结 | ca851a68cb9c4dfe37bb1402de7a368bb1ee53ebefae632f51c12efa6d164fb5 | 125441 |
| 初始目标及轨迹 | 710ade26cff1da2e54aca34befc84476d4dad661ce0b77fa3b9c39e9b3753463 | 491128 |
| R06补充冻结 | fe636b72bf25c1a228b132cb606a2a015b814ffa2af2aeef342262a83abf8e79 | 126137 |
| 有效五项目标 | f7701f1730663cc7f8938504bcf475a08dbfe979d330211afe3d00c54c3ad3e0 | 183101 |
| 中央历史检索原件 | eb76674f5ee561a31a4a7f240a1e3b328127568305153e4e3bab8e095fd72539 | 36775347 |

以上均归档后按SHA/bytes读回。旧代码按初始冻结code引用可恢复；当前代码含已批准R06，不能拿当前字节冒充原代码。运行时共享依赖在R06补充冻结前额外按摘要保存，记录明确注明其捕获晚于首次close-only。历史检索覆盖1,022个旧登记run，有界结果已截断；不证明新颖性。只读了本题旧来源，没有读取其他R109路径或其收益。

待Root集成文件仅为本目录和 `tools/research/blind-oracle-r109-20261211/reentry/`，无src/生产/每日/影子/8788改动、无commit。`prepare_targets.py` 为原冻结/重建入口；`replace_duplicate.py` 为保留重复定义、R06补充与有效目标合成入口；`reentry.py` 为本轮注入输入的纯状态函数；`test_reentry.py` 为反例；`archive_stage1.py` 为portable归档回读。

V1已沿现有 AER formed-research→Rust订单服务完成，未改引擎或共用源码。24逻辑匹配格含7个已验旧控制；新增成功6运行/18角色格中有1个原Base普通重复支持格，input/orders与五账表SHA exact。支持格两次结构失败及关联修订保留在最终矩阵，task_id始终为 `r109-c2-reentry-20261211`。R03零新增账户。后续Early/Recent/2020连续窗口交O1，本路不执行；实盘资格另判。
