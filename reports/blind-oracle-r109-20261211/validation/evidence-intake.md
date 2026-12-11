# R109 O1 证据接收与验收

状态：准备就绪，等待 Root 放行首条冻结路线。本记录不代表已有 R109 计划、账户或结果；只在独立工作树修改本文件。历史账户的可用性须对实际交接身份逐格核验。

## 继承身份与原件

| 对照 | 原身份与可读证据 |
| --- | --- |
| B09 | R108 B 的 V1 trial `44512f818d1640fc8b04cf82167bd1d4`，中央定义 `681ff9c27bdfa8988ebaa355cf70ab74df291f8b7a101a4e2c17381a0b692c14`，run `3c7a619fc09a48d096ea22073e68aa4a`，artifact `9a32dd079995b461261f3849bd5d715a37e459cfe86cced6be2cc7a5a23a4160`。提案者本地摘要 `52e35608343dfd2ef7555e12cd2aa2dea558506cefb767d2069a0debddd5f892` 与中央规范化摘要不同，锁定和排序以中央原件为准。[原账复核](../../blind-oracle-r108-20261211/validation/account-economic-review.md) · [排序偏差](../../blind-oracle-r108-20261211/validation/root-closeout.md) |
| D3 | trial `9cf580fa77a14bf7aec5184e74219246`，定义 `d1bdfe2c7c09fe0e50ec3c049804749b699cf0226a81d9ca5a378c44ab2e3a47`，V1 run `f88e279efb1d4eeeba81c2ebcbd1ff68`，artifact `e02d6a9156dc0b35291c84a77bd62a079b5db2c273fdd1ff7c90bc2ec8fb43a3`。 |
| E4 | trial `fa94abe89c6f43afb478b6fd603bc2e3`，定义 `83f48f5918f6160a45525c90cb3944b7d7a829c851fa6b300a633f1da96671ba`，V1 run `c43e2f6324dc4c0c8d225b5d4feaf069`，artifact `a50eb18aa232991da744e91a0ea6c5407f842cbbe334d298f7b41d3fcadac4d4`。[D 锁定原件](../../blind-oracle-r108-20261211/r108d-root-acceptance.json) |
| C03 | 组合定义 `86088055359f3c18f276cdc26207ad7f77e53d72ca8625f07ba58c1488325c42`，V1 服务计划定义 `cb33d4792335b5a91aac2b864955ebd269fd5abc25ea44688dd97beeab005d27`，trial `r108-c-v1-c03-86088055359f`，run `1ec0e53991814afc873023fe203b028b`。两个 SHA 分属组合定义和服务计划，不可互换。[冻结](../../blind-oracle-r108-20261211/combination/freeze.json) · [计划](../../blind-oracle-r108-20261211/combination/v1-admission-ref.json) · [交接及逐格索引](../../blind-oracle-r108-20261211/combination/v1-handoff.md) |
| 真实研究 Base | `broad_liquid_20` 是独立角色和目标流，不是父策略或市场指数。C V1 三情景的原 Base 角色在 run `9d478555ca9a42eabc22edaacb4fa0d1`；逐情景和完整计算身份取 C 的归档账户索引，不按角色名推定适用于其他路线。[C V1 交接](../../blind-oracle-r108-20261211/combination/v1-handoff.md) |

R108 C03 的对照还包括 P00、N16、P00×D_low；E4/D3 的原匹配父控制为定义 `06ad059de4274958703975a62232d47ddddf9cc4337db414d99183ca3429eb55`，不是 volatility_target=0.5 的旧祖先。[父策略冻结](../../blind-oracle-r108-20261211/freeze/parents.json) · [C 锁定](../../blind-oracle-r108-20261211/combination/v1-lock-ref.json)

R108 已核 V1、锁定项 Early/Recent 与独立 2020 连续账户；C 的五候选 V1 和锁定三项的五角色后续账户有原复盘。V2 不一定有独立 Base；V3 可用情景按原回执逐项认定，不能把缺失压力格写成已核。不同窗口不拼接冒充连续户。完整角色、computation ID、逐表 SHA 和缺失字段以 [O1 可恢复包](../../blind-oracle-r108-20261211/validation/portable-readback-ref.json)及 [Root 最终验收包](../../blind-oracle-r108-20261211/validation/root-acceptance-ref.json)为准。

## 复用和接收条件

- Root 每路线交接事前冻结字节/SHA、可见历史与 A7、实际形成源码与行情证据、中央锁定/排序、释放权限、全部已回测定义及失败/重复、窗口与角色情景清单，以及 run、trial、计划定义、revision、artifact、computation、形成和逐表引用。记录申请、释放与收到时间；无时点记未知。
- 用原服务 `status` 和 `verify --tables` 读取成功运行及实际计划，核 `engineering`、形成认证、全部账户及账表 SHA/bytes。实际目标权重、显式形成日及空目标、证券顺序、信号锚点、行情/交易资格/公司行动、交易日历、执行时钟/延迟、整手及费用、初始现金和独立起账必须与对应冻结格一致。复用时比较完整形成和执行身份及实际消费字节，不能仅凭定义 SHA、目标稠密矩阵或类似名称。跨窗口真实形成/行情或现金条件不同就不能复用旧账户；继承回执仍保留所有原 run 映射。
- 同一目标和同一完整执行/形成身份仅复核一次，保留不同定义、角色与引用映射；不同定义不自动算不同经济行为，控制、重试、场景及重复不计新候选。账户机器执行、队列、形成、首次交接和人工审阅分别记墙钟，不把等待或重复引用当机器耗时。
- 每个已回测候选及时核订单、持仓、现金、应收与 NAV 勾稽，报告累计净收益、完整 V1 普通净 CAGR（严格 `>25%`）、最大回撤、Sharpe、实仓/现金、换手及原生费用；普通、2×成本、+1 交易日分别对同情景匹配控制及真实 Base。列未成交、失败、不可比和解释边界。仅 Root 锁定前三按授权展开 Early、Recent 与 2020 独立连续账户；所有历史窗口标记 `contaminated_retest`。
- 连续户报告 C1–C10、市场 ETF 及有证据的现役同日历对照。实盘点名另核全段净收益严格高于现役且超过 C3、回撤不更深、两项压力不倒挂；缺项为未知，不用 Base 代替现役。形成证据、历史搜索下界及前瞻资格分列。

## 可比较基准和网站交接

[实盘基准清单](../../blind-oracle-live-bases-20261210/README.md)及其 manifest 记录原账与逐日身份：AER255 自 2020 起至 2026-11-17；Top1、AER228、T43、FIRE I9A3 的连续账至 2026-09-30；银行等权自 2022 起并有独立近段账户。Early 无这些现役账户覆盖。比较须取精确共同交易日并复算，实际区间/交易日不符标不可比。AER255 全连续窗及现役匹配 2×成本、延迟与完整 C3 在 R108 未核；可比前缀不自动证明本轮全窗通过。市场 ETF 依实际证据覆盖，早期池等权因 `512010.SH` 缺报价及停牌证据标无同窗数据。

现有只读链为 [blind_nomination.py](../../../src/quant_research_observatory/blind_nomination.py) 从 CAS 按 SHA/bytes、schema、冻结顺序和定义校验投影，再由 [blind_research.py](../../../src/quant_research_observatory/blind_research.py) 装载窗口和账表；跨运行 Base/父账户需显式引用且日历一致。R108 最终网站投影 `901c94d1e72de0b16319966eafb5e5fffcb23613da828fd44d6321d01a335006` / 1,318,217 bytes，旧 O1 包内 `021e8a7bd84c1894eef8996649de1daa8f26648df55e189fd5ede642595e6af2` 为修正前版本。R108 Root 已补 V1/V2/V3、扁平指标与跨运行 Base/父曲线；实际角色缺失须显式显示不可用。

[前端](../../../src/quant_research_observatory/static/blind-research.js)按 `R数字-` 分轮，只有已解封批次显示路线比较；后端 `strategy_rows` 在 lane 内按定义聚合并保留 `other_appearances`，路线小结逐条显示各路线，不等于完整账户级去重。R109 投影需同时保留 A 路及所有已释放路线、候选原始身份和共享控制映射，避免因去重抹掉路线或把一笔账重复计数。Root 负责接入、发布及网站最终验收。

## 操作与交付

复核入口参考 [review_accounts.py](../../../tools/research/blind-oracle-r108-20261211/review_accounts.py) 的原计划、形成目标和表校验；其 schema、50000 现金和角色约束是 R108 专用，R109 需按实际冻结合同确认，不能直接伪造 R108 handoff。结合 [C V1 恢复命令](../../blind-oracle-r108-20261211/combination/v1-handoff.md)与 R108 复核/诊断脚本复用已有服务及 CAS API。正式账户引用保留 NAS；本轮小型中文证据放本目录，临时数据放 D 盘，按实际已交付内容归档并在仓外恢复验证每项 SHA/bytes。Root 集成与发布前可审阅原始回执；此准备阶段没有新账户审计或新增归档。
