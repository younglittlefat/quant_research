# 当前恢复批次：FIRE68-03 首次统一 Pool 被正确性门阻断

2026-10-21：有限关联仍为 **2096/3840，余1744**；FIRE68-02 已闭合，不重计。FIRE68-03 尚未完成，04未派发，05原零事件STOP保持。下文首批报告是当时已完成的历史状态。

本次先把原任务已使用的NAS账户缓存正式纳入同经济合同（技术Source54→55、seq139→140），并把五个原2024真Base做完整NI技术关联：所有非计算身份、目标/回执及10表typed exact，金融重放0、新经济账户0。原run/start/42MB时钟前缀、经济来源/资本/控制/科学门保持。

随后实际首次Pool requested5/submitted3：candidate缺少原runner的实施检查元数据，在candidate账户计算前因完整NI不符停止；control与extra仍各成功保存5个原生账户，合计10个。parent与真Base未提交。不能把这次整格写成“资金0”，也不能把部分账户写成已完成格。

| 阶段 | 实际耗时 | 实际结果 |
| --- | ---: | --- |
| NAS缓存合同正式续接 | driver43.0046062秒；含Root等待外96.2604349秒 | 技术Source55/seq140；463比较/934交付保持 |
| 五真Base完整NI技术关联 | driver8.5759073秒；含Root等待外77.5496150秒 | 五原账10表exact、重放0，不计新资金 |
| 原03/04完整Pool profile/jobs绑定 | driver68.0812615秒 | 3 worker、11 jobs、原26角色/21pairs；没有金融派发 |
| FIRE68-03 首次Pool | outer50.3724817秒 | 2成功job/10账，1失败job，2 job未提交；非完整交付 |
| 同次Root整程 | **466.2713304秒，CPU62.46875秒** | 含Root等待、预检、部分计算和失败登记；不是A/B倍率 |
| 原candidate元数据诊断 | 不作为金融或性能样本 | 原`prepare_check`按实际target/receipt/sessions/原历史准入重算后，五个完整NI exact，资金0 |

实际Native5门保留2成功/1失败，delivery门保留1失败/1unknown，两原block与baselineNULL均未恢复。两个成功job返回`gate_decision.allowed=false`是candidate先阻断后的组状态；其各自observation correctness/complete、完整NI、原父审计和100表metadata成功事实保持。首5尚未形成，不能重置后重新校准。

Root已保全完整失败M、Pool输出、10成功NI/100表metadata、Root真实内外钟、诊断、原Src快照与Gate原字节前缀，NAS原件/编号回读/CAS实核均通过。当前FIRE原任务为464 comparisons/464 campaigns/935 deliveries，Source55/seq140未因本次失败改变。有限格数增加0，PUBLIC0。

修复当前只到CODEPREP：worker按原实际输入重算实施检查；显式saved resume复核旧成功账后只派发未完成job；显式运行时修复保持原Gate、计数、基准与全部前缀，普通append仍拒绝运行时改变。须完成当前Src有限正确性/耗时A/B、正式技术运行时续接和原block证据绑定恢复后，才能继续原格；不得改旧计划/NI或重算10成功账户。此次补验不冒此前13工程模型已覆盖这个失效路径，也不把计算倍率外推到Root整程。

最终Src聚焦回归使用正式Python3.10.19：102通过、1跳过（NAS链接测试未给显式根）、1未重复的原计算集成用例，pytest113.94秒/命令外114.5233164秒。原计算集成用例已在首轮103通过中实际通过；首轮另1跳过/1失败（NAS临时Git目录信任，不是金融失败），该Git用例限定到测试目录修正后已通过。新恢复负例包含错格failure、类型改变、丢失Gate前缀/计数、改来源/规则、未recover前门及重复成功cell拒绝。Agent错误的3.11探索和误称3.10缺pytest不计正式验收，原件保留；8个Root helper正常compile及默认STOP通过，默认验证不冒实际业务调用。

大产物、账、数值、Agent全文及完整日志直接NAS，无D回退。Backtesting/imported75继续延后；股票whole dailyBase/18权益/36来源、Trend20/prelisting及其他旧STOP保持。严格证据见相邻`evidence.refs.json`。

---

# 原生剩余研究恢复：逐批进度与真实耗时

用户已授权按通过 A/B 的方案恢复 quant-research 原生剩余研究。范围仍为原生480定义/3840格，Backtesting/imported75延后；统一 Pool、原始 provider/完整 NI/真实 Base/全部控制、单 Root writer、最多3计算进程、原 STOP 与科学门保持。历史工程报告中的“暂停”是当时状态。

当前有限关联 **2096/3840，剩1744**（AER435、FIRE1245、趋势28、股票36、FSTA0），不是全局 fresh。本批仅增加 FIRE68-02 原2024一格；原M复用、有限N、独立审阅/Root采用、原API单PUBLIC和NAS归档均已实际完成。

| 本批阶段 | 实际范围 | 实际耗时 | 状态 |
| --- | --- | ---: | --- |
| 原M60808 | FIRE68-02 原2024，21新原生+5真Base，26完整NI | 190.8449011003秒，原局部钟 | 已成功保存，本次重放0 |
| N69424 | 旧引用缺失，在输出前失败 | 阶段1.9365586000秒；含Root等待外钟79.247637秒 | 性能门实际阻断，原失败保留 |
| 限定N46672 | 26NI、260表、104344行，saved-only | N内105.6071665999秒；限定完整观测114.3738509999秒 | 成功；不计普通首5样本 |
| 门禁恢复 | 原block/原entry，精确原输入修复及限定验证 | 不作为计算或完整交付倍率 | failed1/unknown1保留，baseline仍NULL |
| 独立经济复盘及Root采用 | Root先署，Agent独立后读，Root1072项typed核同 | Agent首读/完成原UTC另存；人工耗时NULL | 五景输真Base、CI跨0、4<12，不晋升 |
| N与采用归档 | 32成员，NAS原件/编号回读/CAS | 10.1549686003秒，仅归档局部钟 | 已通过；尚非PUBLIC闭合 |
| 恢复旧输入引用 | 38精确SHA原件，419423383逻辑字节 | 3.7556933002秒 | D只链接，regular大payload新增0 |
| 当前运行时验收首次尝试 | 原快照路径边界在实现检查前STOP | 含Root等待外钟111.8177666003秒 | Source/资金/新格0，原失败保存 |
| 修复快照物理布局 | 原19文件/395978403B在NAS同一目录 | 复制及两侧SHA4.4566819002秒 | 原Snapshot边界检查实际通过，原identity不变；D为整目录链接 |
| 当前运行时七步及同经济续接 | 1个原NI/10表缓存代表；Source53→技术54，26旧账及1872不回放 | 归档前106.6563677997秒；含Root等待外197.9423089004秒 | 当前preflight通过；463比较/933交付/run/start/42MB原钟前缀精确保留 |
| 本格PUBLIC | 原generic单绑定，fresh raw核验原26NI | generic84.3884363002秒，其中record_deliveries40.6265734001秒；含Root等待外236.4324997999秒 | Source54/seq139全state不变，463比较、933→934交付 |
| 独立归档核验 | adoption16/generic29/final8及N-adoption32，共85编号槽 | 不作计算倍率 | 原路径/编号回读/CAS及4张receipt实SHA、长度一致，0失败 |

这些分段钟不能相加冒充整个研究交付，也不能用原M或有限N校准新Pool基准。正常交付仍须固定首5成功样本和不重叠5样本窗；连续两窗中位数超过基准20%即停止新派发。正确性/时钟未知及代码漂移立即阻断，不自动重试或重置基准。

Root首署曾互换parent/extra文字，原件保留并追加源码行勘误；Agent旧稿的滑点泛词和未注册Source54措辞也另署文本勘误，原账户/数值不变。本cash_account按原open及佣金/印花/过户和FIFO股息税解释，不增设独立滑点或二次扣费。原positions.weight以前NAV为分母，末NAV比重另算；NULL、原峰回撤、partial/零股/权益/carry保留。

旧资金结果仍冻结在Source53/historical51。本次主干实际缓存七步通过，正式以相同经济mandate续接到技术Source54，随后在当前`_preflight`与原API下绑定旧计算的经济复盘；不能把旧计算当成新资金结果。原task/run/start、全部历史和42MB原钟接回NAS，旧默认Main pointer已保全。所有新状态、原账、数值、完整日志和缓存直接NAS，无D回退。

保存N阶段曾实际阻断，只有同block/entry的修复证据与限定验证才恢复；failed1/unknown1、recovery_count1、baselineNULL保持。这份旧尾部的有限验证和PUBLIC不充当新Pool计算/完整交付的首5样本。后续03/04须先完成正式NAS cache合同、完整原Base NI和稳定profile/jobs/binding，当前没有新资金派发，也不回退旧串行入口。

原股票whole dailyBase、18权益/36来源、Trend20/prelisting及其他Recent来源/权限STOP保持。FIRE68-03/04未资金、05原零事件STOP；已有Source/Pure和M不重放。每批在实际PUBLIC/NAS闭合后才更新进度与提交。

证据目录：`\\fnos\backtesting_archive\quant_research\maintenance\native-research-resume-20261020`。严格引用见相邻`evidence.refs.json`。
