# AER 主干合并与清理

2026-09-16，合并提交 299870a。AER 分支完整历史进入 main，五处冲突同时保留趋势和 AER 的规则与历史。47 项相关验证通过，20.93 秒。两 lane 的中心版本、暂停状态、用量和历史均未因合并改变。

699 个 artifacts 顶层条目在同一 D 盘移动到主干；同名目录移到 artifacts/aer-merged-legacy，没有覆盖原文件。原 NAS 对象保持不变。旧 worktree 已撤销，分支保留作为历史入口。

5 个未提交 H68 脚本和 7 个 Python/pytest 缓存目录移到 D:/quant-research-cleanup/20260916/aer-iter197，供用户检查后删除。H68 脚本另有独立证据副本；未发布研究不能当作新策略完成。

移动清单和核验记录位于 artifacts/research-efficiency-implementation-v1。旧冻结配置中的绝对路径保持历史原样；新任务依据移动清单和 NAS 内容校验恢复输入，不直接执行旧位置。新研究必须绑定合并后的新运行版本，不能以合并重置研究历史。
