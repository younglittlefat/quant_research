# FIRE65 只读取数热点优化工程验证

最终结果：三项热点均已实现并实测；采用源码 closure 与只读行情复用，两版账表缓存均回退，已彻底撤回。最终代码 `fcdaa41d1` 在真实 FIRE65 四年度公共 collect 的三块 ABBA 中，墙钟中位从 **125.634s 降至85.151s（减少32.22%，B/A 0.67777）**，CPU减少42.34%；保守RSS峰值从3.248GiB降至1.367GiB，原4GiB上限保持。12轮评价、24次prepare目标/receipt和代表全表均exact。

## 边界与冻结

A 为独立 `14e048891` checkout，最终B为 `fcdaa41d1` checkout（仅保留源码/行情两项优化）；两臂加入完全相同的 `fa332f6b5` observatory模块库存，8个Python文件共94,397字节，每件SHA及Git blob均绑定。解释器 `D:/miniconda3/envs/backtesting/python.exe`；每臂进程启动前设置该 checkout 的 `src` 为 PYTHONPATH、PYTHONDONTWRITEBYTECODE=1、PYTHONHASHSEED=20261020，OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS 均为1。公共 placement 将两臂均固定到性能核并退出 EcoQoS。

冻结负载为 FIRE65-01 的四个既有独立年度，共124个含别名账户引用、104个唯一账户，实际通过 `workflow.collect_batch`、ProviderCampaign、24次公共 prepare 和原 FIRE evaluator 取数。新操作只读原完整账户和输入；工程产物位于 `\\FNOS\backtesting_archive\quant_research\tests\observatory-performance-20261113`，不写生产任务或中央事件，不改原冻结包。

原 FIRE packet 已不接受14e源码：原 `continuity/delivery.py` 金融身份与当前版本不同。第一次原包公开 collect 拒绝及日志保留，不删除门。分别使用公开 `fire_provider.freeze_declaration` 从同一原始声明冻结 A/B 工程 provider，串行重放一个2023 Base，通过原完整审计、逐表回读和 `compare_account_tables(check_exact=True)`，再据真实证据生成各自 engineering_execution_equivalence 准入及正式 research 请求。工程只读任务投影保留原NI/账表/结果，以独立SHA引用重绑当前准备代码；不将原生产身份篡改成新版本。冻结源码清单、工程准入、完整账表及引用映射分别留在 `fixture-A-01`、`fixture-B-verified`。

冻结验收：总体墙钟中位 B/A≤0.80；组件不得实测退化；全表/目标/评价 exact，不用epsilon；峰值进程树RSS不增且保持4GiB上限。20%为本次热点基线的门，不替代历史W8的1/10约束。

## 最小实现

仅公共 collect 边界启用显式操作缓存，结束后清空，无跨操作全局结果缓存。

- 源码：每次重读完整源码字节与模块清单，按全内容SHA及根集复用 import closure，避免重复 AST 解析；新增/删除模块、同长度且还原时间戳的修改均失效。原提交来源、所有 release SHA 与输入引用校验继续执行。
- FIRE行情：每次读取 market.json/quotes.npz 全字节，以两SHA及 Snapshot 身份复用解码；数组使用不可改写的 bytes backing，调用方拿独立可变元数据容器。未启用collect缓存的路径保留原文件式 NPZ 解码。单次逐数组冻结避免持有两份完整市场。
- 账表：两版缓存均实测退化，最终load_account及saved_books逐字恢复14e原函数，保留原逐表完整SHA、schema、manifest、audit检查及独立读回；未留下未采用的缓存预算、参数或分支。

最终源码/行情缓存有效负载预算分别16/512MiB；这是操作内缓存上限，整体4GiB预算不变。首次128MiB行情缓存实测24 miss/0 hit，因为7个矩阵本身共424,786,824字节；该失败未当作优化结果，改用512MiB并实测命中及整体资源后再验收。

## 已完成的正确性与旧失败

新增作用域、容量淘汰、源码修改/删除、完整账表篡改（恢复时间戳）、嵌套对象隔离、行情只读数组及元数据隔离用例通过。最终与现有源码release测试合计13项通过；Root独立运行observatory、collection_reuse与release共54项通过。另补UTF-8格式拒绝反例；中间版本的object dtype推断修复已随账户缓存整体撤回。原 session account storage 套件存在 `ArchiveFixture` 缺 `prefix` 的既有失败，在独立14e A复现（A15通过/1失败；初版B19通过/1失败，含4个新增用例），未以无关修复掩盖。

A/B公开collect correctness trace的24条实际prepare返回目标/会话/列/dtype/receipt均exact；最终12轮collection除顶层唯一 `seconds` 字段外，与原生产FIRE65整体JSON exact。比较采用保留数值类型及正负零的canonical JSON字符串，未删除金融字段或用epsilon；原生产collection SHA为 `a2b97f60c0084406793a7f656d141c0641ef800362726a2da99a750c28b25125`。两臂及最终B的2023 Base均10张完整账表exact，账户ID列映射数为0，目标及审计亦与原件exact。路径、时钟、PID、资源与缓存计数仅属于外层观测信封，差异另记。冒烟与准备存在重叠工作，不纳入正式性能结论。第一次128MiB缓存试验、首次旧运行时拒绝、错误lane名称查询（零金融/零中央写）、工程验证投入与日志均保留。

## 正式测量与解释

最终宏观每臂从新Python进程启动，操作内缓存初始为空，顺序ABBA三块。0755阶段的6臂、beb6阶段的一块及早期smoke全部标为pilot，不混入最终版本。称为冷进程，不声称清空Windows或NAS文件缓存；内部热命中计数单列。墙钟、父CPU、Windows父进程历史峰值和公共observe_process采样的进程树RSS分别记录，不互相替换。观测包含实际完整输入校验、目标准备、全表读取及原评价，无mock计时。工程冻结/代表验证成本另列，不能算作collect的提速收益。

| 最终公共collect，A/B各6轮 | A | B | B/A |
| --- | ---: | ---: | ---: |
| 操作墙钟中位 | 125.634331s | 85.151300s | 0.67777 |
| 操作墙钟范围 | 123.696–126.584s | 84.091–86.343s | — |
| 父CPU中位 | 95.421875s | 55.015625s | 0.57655 |
| 完整子进程启动至退出墙钟中位 | 128.476255s | 88.033134s | 0.68521 |
| 采样进程树RSS最大值 | 3,487,240,192B | 1,445,457,920B | — |
| Windows父进程历史RSS最大值 | 3,481,513,984B | 1,468,116,992B | — |
| 两种RSS取大值用于预算 | 3.247746GiB | 1.367290GiB | 0.42100 |

| ABBA块 | A墙钟中位 | B墙钟中位 | B/A |
| --- | ---: | ---: | ---: |
| 1 | 124.793477s | 85.050564s | 0.68153 |
| 2 | 125.167577s | 84.584029s | 0.67577 |
| 3 | 126.209097s | 85.850362s | 0.68022 |

12轮均退出0，资源观测无错误，性能核0–15（mask `0xffff`），EcoQoS关闭。每个B公共collect内部source与market各为1 miss / 23 hits；resident分别59,126B和468,042,156B，scope结束清空。组件source为25次调用，因此1 miss / 24 hits。计时中既包含首次解码，也包含后续热命中，未用热命中单次耗时冒充冷进程总体。0.2s采样不能覆盖每个瞬时子进程峰值，因此同时保留Windows父进程高水位，预算采用两者较大值；未声称连续监控所有进程的精确瞬时峰值。

先导第一臂于UTC16:21:05开始，已知外部data验证读取于UTC16:20:45.6215结束，无重叠。之后在正确性收敛和组件复核期间明确允许看板初始化；最终宏观在Root确认所有大读停止后开始。原4GiB规则与冻结原件均保持。

AER254的原峰值4,323,135,488字节、超限28,168,192字节仍为失败。原观测仅有全过程峰值、564次样本和最终预算拒绝，没有峰值所在阶段，不能据此归因具体数据结构。本轮缓存仅在collect启用，未改变AER派发准备和账户执行，因此本次FIRE证据不能宣称解决AER内存超限；仍须原同负载独立验证。


## 组件实测与撤回决定

组件为同数据、同环境的真实调用，不是mock；各一块ABBA。源码含25次runtime_paths；行情含24次Snapshot校验、原行情加载及完整数据指纹；账表第一个实验含124次原load_account及完整指纹，第二个使用两臂相同的真实saved_books边界，包含manifest SHA及audit核验。最终源码与行情组件均绑定fcdaa及共同obs库存，四臂完整输出各自exact。组件仅用于定位和决定采用项，各两次重复的范围完全分离，故不再重复三块；总体另以三块验证。组件与宏观内部工作重叠，收益不相加。

| 组件/版本 | A中位墙钟 | B中位墙钟 | B/A | 决定 |
| --- | ---: | ---: | ---: | --- |
| 源码，最终共同obs库存 | 22.890s | 1.956s | 0.08547 | 保留 |
| 只读行情，最终布局修复 | 58.950s | 41.727s | 0.70785 | 保留 |
| 泛化账表缓存（531e） | 13.150s | 16.202s | 1.23213 | 撤回 |
| 仅重复NI账表缓存（a5bf） | 13.127s | 13.937s | 1.06170 | 撤回 |

最终源码父CPU中位22.9375→1.960938s，预算RSS峰值156,082,176→152,244,224B；行情父CPU58.875→41.351563s，预算RSS1,075,023,872→804,290,560B。完整单臂数据和范围见performance-summary.json，不用组件单独节省量推算公共collect收益。

首次账表缓存给104个唯一账户也增加副本和缓存占用，仅20个重复引用命中；改为仅重复NI显式请求复用后，在真实saved_books边界仍无净收益（父CPU中位9.195313→9.5625s，保守RSS峰值218,140,672→230,219,776B）。因此不以总体收益掩盖组件回退，也不继续堆拷贝特例。两轮负结果及源码提交0755/531e/a5历史都保留。账表损坏反例在最终原读法上继续通过。

最终工程驱动为tests/engineering下四个collection_*.py；工作区源码及实际NAS运行副本逐文件SHA见harness-adopted-bindings.json，已保存的历次驱动独立保留。计划修订链ab-plan.json→ab-plan-final.json→ab-adopted-plan.json→ab-verified-plan.json明确最终采用项、冻结来源与被排除的先导；common-inventory.json绑定共同非金融模块库存。最终performance-summary.json逐臂绑定观测及launch原件SHA；exact-summary.json绑定12个完整评价、24条目标trace、代表比较、完整release和驱动证据。


布局收敛也保留了确定反例：强转原Fortran矩阵为C会让同一2×8输入的sum(axis=1)从[0,0]变为[4,4]。最终同时保留npy原C/F布局、dtype、shape、strides和逐位数据（含NaN/Inf/负零），并修复空NPZ的临时变量释放边界；这不增加金融功能。真实七个FIRE数组的npy头均为C，原组件数字未受其数值影响，但最终组件和宏观仍按最后fcdaa源码重新实测，不混旧臂。

保存边界：旧泛化account和alias-only两次负结果所用driver原字节均保存，三个历史/最终bindings共12件映射全部有SHA匹配原件，见driver-preservation-audit.json。最早未提交的128/512MiB探索probe及无采样初始smoke driver未逐字保存，只有诊断测量，不作可独立复跑的正式性能证据。最终四个驱动已stage并逐件通过git-show回读，Git blob、工作区及NAS运行副本SHA全部相同，见harness-git-bindings.json；没有在保存时规范化或改写运行原件。

## 验证投入与复现

五次工程freeze各串行重放一个Base，共164.692s准备阶段墙钟；最后A/B准备分别36.473/30.463s。正式宏观12个子进程启动到退出共1,297.758s，最终组件8个共260.774s。独立观测的操作墙钟累计：已排除宏观pilot 12臂1,327.920s，早期组件14臂409.484s，撤回账表两实验8臂112.833s，三次correctness trace533.570s。详见validation-cost-summary.json；各组是不同实际运行，不把组件内部计时再加进宏观。未覆盖的早期失败、测试、编写/阅读时间及主动投入没有可靠独立计时，保持未知；这些小计不是从用户请求到交付的总历时。

复现时先保留 `14e048891` / `fcdaa41d1` 两个独立checkout、相同common-inventory，按上述环境设置，用collection_fixture.py分别在新NAS工程子目录公共freeze，再调用collection_ab.py（mode components、blocks 1；mode collect、blocks 3），指定新prefix及B fixture，避免覆盖证据。最终实际调用参数保存在各 `.launch.json`；控制器拒绝已有输出，并在进程失败或4GiB超限时停止。correctness trace使用collection_readonly.py的targets-output参数，明确排除于计时。

采用结论仅覆盖FIRE65四个冻结目标cohort的公共取数路径，任务元数据由只读FrozenStore提供，不含生产中央SQL任务查询/写入成本。不推广为原始金融信号公式重算、账户回放、其他lane或AER内存的提速结论。金融阈值、审查结果、原NI与账表均未改动。
