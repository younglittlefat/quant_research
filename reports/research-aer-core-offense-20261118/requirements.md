# AER255 金融定义冻结：独立债金核心与进攻分工

2026-11-18，Root在生成本轮目标/收益前审核确认。历史、来源、资本边界及检索缺口见[prestudy](prestudy.md)。本文件取代prestudy草案中“37只排除集合”“角色加控制联合风险”两项提议；原草案保留来历。实现仅为新 `quant_research_signals/aer_core.py`、同模块纯prepare及合成测试，不修改部署模块/provider/账户引擎、不生成真实目标/账户、不中央写入。

## 输入与核心

纯函数接收真实Base、returns、observed、eligible，均来自收益前冻结的官方会话输入。采用NAS本轮 `sources/aer-execution-1117-v2` 与 `sources/aer-research-panels-1117-v2`，截止2026-11-17；来源投影不等于来源/执行/容量/账户准入。无2020前收益扩建，无Base预热，来源/风险不足时零目标现金。每年账户独立5万元空仓；2021以后可读起账前既有合法历史。原始缺口、留存版本及首发PIT/容量/未来确认限制保持。

TEN=511260.SH，GOLD=518880.SH，E=510300.SH；单位核心 `C=.9 TEN+.1 GOLD`。每个规则raw均为`(1-u)C+u*进攻资产`，无杠杆，u最高.2，未启用进攻份额回流核心。

MODEL只统计真实Base可能非零的17只权益：510050.SH、510180.SH、510300.SH、510500.SH、510880.SH、510900.SH、159915.SZ、159920.SZ、512000.SH、512010.SH、512100.SH、512880.SH、513100.SH、513500.SH、515000.SH、588000.SH、512690.SH。该集合逐字对应 `aer_deployed_components.UNIVERSE_CODES`，不统计其他Base资产。无新指令日注入的Base权重为0，不制造预测或目标。不得因此修改真实Base原载体。

## 五项政策

`M_n(i)=expm1(sum最近n个官方会话的log1p(r_i)))`；收益须有限且>-1、observed全真，当前source载体eligible为真。零边界严格按下表，不加容忍带或扫描窗口。

| 名称/具名入口 | source lookback | 每次采用的规则 |
| --- | --- | --- |
| MODEL / model_participation | 核心+E 63日 | `u=.2*I(Base_T[17权益].sum()>1e-12)`，进攻E |
| TREND / trend_participation | 核心+E 126日 | `u=.2*I(M126(E)>0)`，进攻E |
| LEADER / style_leadership | 核心+510300/510500/510880 126日 | 按M126降序、代码升序破同分选c，`u=.2*I(M126(c)>0)`，进攻c |
| RECOVERY / weak_market_recovery | 核心+E 126日 | `u=.2*I(M126(E)<0 and M20(E)>0)`，进攻E |
| RISKSHARE / core_relative_risk | 核心+E 63日 | 同窗`Σ=sample Cov63(ddof=1)`，`sC=sqrt(C'ΣC)`、`sE=sqrt(Σ_EE)`；二者均>1e-14时`u=min(.2,sC/(sC+sE))`，否则u=0，进攻E |

全部按variant分类，不将阈值/控制改称新机制。历史改进2/独立探索2/灵活1在收益前改为该主线五项不同配置政策，原因及证伪按prestudy，不声称五项独立新颖。

## 相位、风险与决策

每cohort、本候选以其必要lookback及当日raw/Base风险首个均ready的日为t0；每t0+20k会话重新采用raw。源或风险失格时立即零目标。中途重新ready时允许在首个重新就绪会话重算raw，这是额外更新；t0不移动，之后仍按原相位。t0以前现金，不借Base收益。2020自有63日窗口最早2020-04-09、126日最早2020-07-14；真实Base活跃腿缺窗可能更晚。

每日每角色只用其当日raw及真实Base实际非零载体的并集估计63日样本协方差。角色之外的控制不影响其ready。样本严格同63个官方会话、finite且>-1、observed全真、当前active载体eligible；未知即现金，不补0收益/协方差、不借未来。每角色独立`lambda=min(1,sBase/sRaw)`，sRaw<=1e-14时lambda=0，最终目标`lambda*raw`，Base零风险因此候选零目标。上限及gross<=1逐日检查。这是新独立cap，**不是**旧common-min，不沿旧成绩；报告raw及最终风险/现金分列。

完整targets保留每日会话；`decisions = raw真实采用/计划更新日 ∪ 最终目标因cap/失格发生真实变化日`。raw未变、cap未变且无计划再平衡的日不向账户发再平衡事件。风险变化不得为少交易隐藏。只有原始政策低频，实际换手/费用由账表核；不预先承诺实际低周转。

## 控制、参与与交付

所有角色同cohort、资金、时钟及普通/成本/延迟。真实Base始终比较。

- 主要去条件控制：恒定`.8C+.2E`，用本候选同source就绪门及20日相位；LEADER为`.8C+.2/3*(510300+510500+510880)`。它们独立risk-cap，不能取控制最小风险压低candidate。
- 独立C机会成本控制自身只需63日且自身t0，不偷偷等候选126日；与同步控制分列现金/起效差。
- 原fixed/TEN仅按原冻结函数、原44列风险和Base预热，在同新源上作为附加旧定义控制；不重命名作本轮候选。若原函数不能被新输入准确表达，则明确该控制缺口，由Root处理，不在新模块复制它。
- 核心TEN/GOLD均列为必要holding；单E进攻规则的E为必要new_trade，恒定E控制为holding。LEADER核心同样必须holding；三风格以原group_contract事前要求至少2只真实新买/持有及真实raw/主导持仓切换，不能事后选择赢家删掉关键腿。组检查由现评价入口完成，纯函数返回足够receipt。
- 首正目标资本、整手、最低佣金和实际必要参与检查全部保留。riskcap导致核心买不到/条件未触发/轮动未发生如实记录，不能因失败省掉must-hold或修改资本。实现、研究完整交付及正式资格分列。

冻结 `comparison_protocol=descriptive_comparison_v1` 只能提供完整描述性比较；原活动12、有效干预12、活动日42、80%功效/1pp MDE、收益/Sharpe/风险/压力及未来确认原门不放宽。每候选七独立年度+连续八周期，所有已回测账户全复盘；来源/账户前停止不计完整候选，Root继续寻找可完整比较项。

## 验证范围

仅synthetic单元验证五个手算公式、17权益集合、独立起账和历史不足现金、缺窗/重新ready固定相位、每日独立cap/零风险、无关列不改变ready、实际decisions与引擎事件一致、物理前缀和未来扰动。另由Root执行最终来源公开prepare、真实Base代表全表、最终源码提交冻结与正式串行batch。本文件及单元通过均不替代真实账户验收。
