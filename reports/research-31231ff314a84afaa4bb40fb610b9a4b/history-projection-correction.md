# 历史补充投影路径纠正

v1使用旧声明SHA目录承载当前MySQL投影，不同logical_name的包装共用目录，三份索引哈希与最终现存字节不符。这是本轮准备脚本错误，父收益前发现；没有新候选账户。v1索引、最终各原路径字节、已结束stdout均保留。冻结design/plan/targets不修改。

v2按run_id/logical_name及当前内容SHA唯一保存，逐SHA验证；从当前MySQL重取并核对v1的当前投影哈希，若不等再尝试原stdout。回执history-supplement-originals-v2.json逐项记录当前投影与v1恢复结果；没有把数据库投影叫旧历史声明SHA原件。旧历史冻结字节缺证仍未知；恢复失败不得隐去或称通过。
