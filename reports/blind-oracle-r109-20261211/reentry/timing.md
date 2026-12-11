# C2 阶段计时

下表来自NAS MySQL服务事件链，逐事件核对序号及摘要，包含6成功运行和2个失败支持工单。

|阶段|状态迁移墙钟合计秒|worker自报秒|
|---|---:|---:|
|queue_wait|10.122267|未知|
|order_replay|7.987813|7.597625|
|order_audit|8.170856|8.071911|
|order_seal|2.845529|2.754777|
|order_archive_files|1.330960|未知|
|order_archive_catalog|0.123019|未知|
|order_archive_bundle|0.327535|未知|
|order_archive_readback|0.675767|未知|

正式订单形成与全计划登记17.364464秒；初始特征/目标3.497129秒，R06复用增量0.763700秒。最大机器状态阶段为order_audit，合计8.170856秒。

迁移墙钟包含转换开销，worker自报是其中的计算时间，不能相加。archive四项是sealing内部子步骤，不再叠加到总墙钟。客户端轮询/verify墙钟与服务时间也重叠。最初冻结至本次计时读回的墙钟为1291.867秒，包含研究分析、通信、等待与补充报告；冻结前阅读总时长及修复登记子步骤耗时未知。

final-review.json内的successful_jobs为状态投影，完整机器阶段以本补充事件链为准。没有定位到值得扩张工程范围的性能热点；后续同路复用冻结q、目标和既有控制。

[认证事件及计时原件](bt-archive://quant_research/sha256/9f/e0/9fe00a51d89cd109def5be2a29f616fd6a2ae0bce9d1bfa9f91fd8c5e9240df4)
