# R108：四路探索与统一复核

状态：用户已授权启动；先提交本方向文档，再冻结中央批次并派发五个并发工作包。覆盖上一版六人建议的人员与方向配置，不启动独立集中度工作包。

研究目标仍为完整V1普通扣费净CAGR严格超过25%；不新增回撤上限。实盘点名与研究达标分列，现役每日交易及两个各10万元影子保持不动。所有既有历史窗口继续标记contaminated_retest，V2不冒称独立样本外。

| 工作包 | 提供方/模型/强度 | 方向与边界 |
|---|---|---|
| C1 / A | ChatGPT `gpt-6-astra` / xhigh | 持续选强与衰减，只改进攻评分，保持已冻结状态切换、仓位和调仓；单独盲批次。 |
| C2 / B | ChatGPT `gpt-6-astra` / xhigh | 量价突破与趋势启动，使用已准入成交额/波幅/突破信息，固定构建；单独盲批次。 |
| C3 / C | ChatGPT `gpt-6.2-astra` / xhigh | 已锁定R107选强×门控交互，白盒收益前固定5个组合及原策略/A单改/B单改控制；不读取本轮其他提案反馈后再组合。先交收益前设计与目标一致性证据。 |
| C4 / D | ChatGPT `gpt-6.2-astra` / xhigh | 全市场退出与恢复条件，只改一致门控，固定B路符号趋势排名、Top1及调仓；单独盲批次。 |
| O1 | OpenCode `kk-vibe/gpt-6.2-astra` / xhigh | 全候选原账经济复盘、锁定后后续窗和连续账户、C1–C10、网站投影与可恢复交付。只复核不调参，成功账户按原run_id复用。 |

这对应4名ChatGPT（2名6、2名6.2）和1名OpenCode。原OpenCode择时工作包由新增ChatGPT6.2接替；原ChatGPT组合工作包升级6.2；去掉独立集中度探索，保留统一复核。Root只负责方向、派活、验收、集成提交和清理。五Agent并发不等于五个金融worker同时计算，沿既有资源调度与4worker上限。

## 冻结与交付

- A/B/D各18次V1、6次不重复精确V2上限，包含父控制但控制不计新候选；至少5个不同候选完整比较。V1按超额CAGR分档下沿index0、超额Sharpe、定义摘要、trial ID冻结排序，最多3名入围。中央冻结是实际合同，不通过新名字重置旧历史。
- 同池真实Base固定为`broad_liquid_20`；直接父策略另作明确控制。AER17及原普通Rust执行口径、50000元独立空仓起账不变。原V1/V3账户与2020起连续账户不拼接，不缩放旧净值。
- 当前C5可核下界655，发车另读中央历史、形成A7曝光快照；三盲批次的实际查询在结案求和，白盒候选另计，不把最大局部计数当全轮累计。
- 组合路先核冻结A单独运行目标与原版本一致，门控关闭/开启的目标意义明确；看收益前固定五个候选和必要消融。Root验收后只沿已登记Rust计划执行，原lane无关活动任务不抢占。
- 统一复核初始brief即提供网站字段、实际路由、逐候选诊断、C5组成、源码/输入依赖和恢复命令。未观测当前实盘噪声/压力证据如实留缺口。Root授权锁定后才读后续窗口，不向提案者回灌解盲结果。
- 复用R107复核脚本及操作内读取；工程临时文件和worktree落D盘，正式证据归NAS。阶段起止、失败/返工、机器账户run_id留在原任务日志。性能修改使用固定输入ABBA及热点反例；不将局部机器提速冒称整轮十倍。
- 不再安排无新增证据的股息PIT审计、相关性上限网格或独立网站重构。完成全部已有账户经济复盘、网站与Base对照、真实验收、Git门禁和工作树清理后结案。

批次冻结、Agent请求/线程和后续里程碑将在本目录持续补充。当前没有预称任何候选收益达标。

## 发车记录

- 方向文档先行提交：`b6f1367c5`。中央已建立 A/B/D 三个独立批次，均为 V1=18、V2=6；各自 MCP 入口预检通过，24 个公开特征可读，尚未消费试验预算。
- [冻结清单](freeze/manifest.json)记录中央历史检索、322 条已安装发布的曝光快照引用及 C5 下界655；历史证据90791字节已归档NAS并逐字回读。
- [父策略冻结](freeze/parents.json)：A/B沿用R107-A N15；D沿用R107-B同构建父控制，Top1、20步、volatility_target=1。R106-D祖先的0.5仅作历史引用，不能替代当前匹配控制。
- Root准备脚本最初两次误读`Ledger.audit`字段结构，均在创建批次前退出，未消费预算；已按实际`campaign.counts`结构修正。之后一次创建成功，无重复账户或重复批次。
- A/B/D采用独立随机密钥，密钥仅在D盘运行目录，未写入Git。MCP显式继承MySQL环境引用，临时文件和缓存均指向D盘。

## 五Agent已派发

五个`delegate_task`均已返回`running`，模型和xhigh参数与用户指定一致。配置请求及线程索引见[派发清单](dispatch.json)；实际执行模型在交付时再核验。

| 工作包 | 线程 |
|---|---|
| C1 | [R108 C1: blind persistent leadership](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Ac6b8407e-f6da-45b3-b17b-9dc4d03a16b0%3Adelegate-task%3Ar108-c1-persistence-20261211) |
| C2 | [R108 C2: blind volume-price breakout](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Ac6b8407e-f6da-45b3-b17b-9dc4d03a16b0%3Adelegate-task%3Ar108-c2-volume-breakout-20261211) |
| C3 | [R108 C3: frozen selection and timing interaction](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Ac6b8407e-f6da-45b3-b17b-9dc4d03a16b0%3Adelegate-task%3Ar108-c3-frozen-combination-20261211) |
| C4 | [R108 C4: blind market exit and recovery](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Ac6b8407e-f6da-45b3-b17b-9dc4d03a16b0%3Adelegate-task%3Ar108-c4-exit-recovery-20261211) |
| O1 | [R108 O1: unified economic review and website evidence](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Ac6b8407e-f6da-45b3-b17b-9dc4d03a16b0%3Adelegate-task%3Ar108-o1-economic-validation-20261211) |

工作树核对：五个隔离工作树均基于`8e42b3b0c`，物理路径位于`D:/agent-data/t3-worktrees/quant-research/`；C盘兼容入口仍为目录联接。当前没有额外第六Agent或独立集中度任务。

A/B/D执行独立盲探索；C3先交五个固定组合与收益前目标证据；O1并行准备复核和网站投影工具，收到锁定交接后执行。Root在各路结束后回收MCP入口、集成已验文件并清理工作树。当前阶段是已发车，尚无R108收益结论。

## D路：盲探索验收及账户阶段放行

- C4已按指定`gpt-6.2-astra`完成。中央18个V1定义、6个不同定义的精确V2重放均成功；其中1个V1及1个V2为继承父控制，新增定义17个。提案日志24份载荷与中央原件逐项一致，6个V2定义及假设/预测与V1原件一致，无预算外试验。
- Root按中央冻结排序锁定E4、D3、父控制P；前两名是新候选，第三名仍是父控制，不能算三个新策略。保留父控制的实际入围身份，不在看过结果后改排序。中央状态已由open转为sealed，Root尚未读取或执行V3/连续账户。
- 18个定义的构建均与父控制相同；Root用固定合成输入验证开放行等于父评分或关闭行全部为负哨兵、两个时间前缀及资产列置换。检查逐字通过。它们只证明这些探测下的信号行为，真实形成、目标持仓及账表仍须O1复核。
- Root初次列置换探测绕过`BlindTensor`，传入非C连续数组，产生最大`4.44e-16`浮点差、正负资格差0；诊断重试后按实际`BlindTensor`序列化为C连续输入，18项全部逐字一致。该夹具修正没有改变生产源码、策略或账户；保留本次Root验收失败记录。
- [Root验收及NAS引用](r108d-root-acceptance.json)包含锁定身份、原日志、封存前后中央审计及验收脚本，均已NAS归档并逐字回读。[完整提案日志](r108d-aer17-exit-recovery-proposer-log.md)已集成。O1获准在这些固定身份下执行一次V3并复核全部原账；后续连续账户沿原任务范围和真实形成认证执行，成功运行不重复提交。
- 墙钟：T3请求至实际启动30.311秒，实际运行456.062秒（约7.60分钟）；从首次V1调用至末次V2返回337.763秒，提交调用等待合计193.789秒。调用等待含队列/服务开销，不冒称纯机器时间。机器阶段及账户复用数待O1读原run记录。D路局部C5为679，不是全R108累计数。
- `blind-r108d`入口已移除；其他两路入口不变。D路工作树在已集成日志与NAS回读后清理，完成状态另记派发清单。
