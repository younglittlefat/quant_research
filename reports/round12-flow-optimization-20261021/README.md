# Round12实测结果

同输入AB/BA/AB：跨格worker中位80.420926→60.237899秒（-25.10%）；5格保存证据机器链347.256364→166.532018秒（-52.04%，配对中位2.122000倍）。两组原NI、原审计/全部账表和财务载荷exact。最终代码有限B校验162.967020秒通过。

方法、原始三对、median/p90、阶段归因、七项落地边界及未验收项见 [Round12](../../docs/research-efficiency-round12-requirements.md)。完整原件在NAS maintenance/round12-flow-optimization-20261021/attempt01/，本地仅 [三键引用](evidence.refs.json)。正式原生回测和Backtesting继续暂停，正常整格基准0；这些是工程/机器链结果，不宣称含Root等待和真实PUBLIC写入的正式整格倍率。

修改前源码/文档和旧harness均已按SHA保全。归档/版本接入失败保留，原生产Gate未重置。原生动态状态只读 [统一投影](../native-period-status.json)。

用户已明确选择全部直存NAS、仅优化NAS读写，不启用C/D盘磁盘scratch。本轮全部A/B原已采用NAS直写，此选择不改变实测结果，也不授权恢复正式回测。
