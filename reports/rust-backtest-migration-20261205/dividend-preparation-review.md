# 分红准备接口工程审查

2026-12-05。本记录对照 Rust `dividend_preparation.rs`、`http.rs`、`main.rs`、计划读取器及 Python 原接口与现有测试，范围为授权、原始字节、模板绑定、发布和恢复。审查者未运行服务或金融账户；Root 后续提供了下列固定版 Windows 测试结果。当前 `worker_isolation::require_registered_isolation` 仍恒拒绝工程写入，原生 runner 也尚不可用；下述测试和静态检查不代表安装、生产或迁移验收。

## 尚待解决的边界

1. **静态与动态准入的同名研究存在竞争。** [`dividend_preparation.rs`](../../rust/backtest-service/src/dividend_preparation.rs) 的 `Service::prepare` 先扫描计划目录中同 `task_id` 的静态计划，再将完整动态研究文档以 hard link 方式无覆盖发布。若有权写计划目录的操作员在扫描后、发布前另行恢复或准入同一研究 ID 的静态计划，两者都可落地；重合试验身份还可能使读取器报 `shadowed_plan`。已有测试只竞争两个动态请求；旧 Python 的扫描与发布之间也存在间隔。两类准入在跨进程、跨实例共享的登记或锁下完成前，不应声称此竞争已解决。

2. **目录检查和实际发布之间存在 TOCTOU。** `Service::prepare` 在检查 `prepared-dividend` 非 reparse 并规范化之后，仍以路径创建临时文件和 hard link。若具备计划父目录写权限的另一进程在检查后替换该目录为 junction，后续路径操作可能被引向别处。此触发条件依赖对受保护目录的写权限，不是说普通 HTTP 调用者直接拥有该权限。需要受限 ACL 与稳定目录句柄、安全相对打开或等效同步；事后再次检查本身不能消除竞态。

3. **来源引用不等于来源可读性证明。** 模板准备检查原定义字节、计划摘要、来源文件名、来源 SHA 和引用的正字节数；它没有在准备请求中逐个回读全部市场来源对象。Python 原接口也有这一边界。`prepare` 成功不能单独证明后续回测所需来源均可恢复；正式执行前仍须按原合同读取并核对每个来源。

4. **旧安装不能直接当成 Rust 准入。** `main.rs` 的分红接线要求 installation 的 build 与当前 Rust 可执行文件身份一致，模板也绑定同一 build；现役 Python 安装及其旧模板的 build 不会自动匹配。需要由操作员为实际隔离安装完成受控准入，保留旧结果和原信任锚。

## 发现后已见的源码修复

- **读取侧 junction：** 先前 `plan.rs::read_in` 只比较规范化后的文件父目录，指向外部的 `prepared-dividend` junction 可使两边一起解析到外部。当前源码已增加读取目录及文件的 reparse 拒绝；上面的检查后替换竞态仍需解决。
- **独立来源集合：** 先前旧定义与模板都以编译内嵌 `SOURCES` 为预期，若内嵌清单与两者同时缺少 `input/calendar.parquet`，Rust 会接受而 Python 的固定 `SOURCE_FILES` 会拒绝。当前源码已加入独立八项文件名校验，并加入缺项反例；现有仓库原定义与内嵌清单均为相同八项。
- **Python 数值等价：** Python 对冻结 V1 配置中等值整数和浮点数比较相等，先前 Rust 的 JSON 值比较会拒绝 `[1000000.0, 1.0, 1.0]`。当前源码新增按 Python 行为的比较和对应 fixture；原始定义引用仍按原字节求 SHA。
- **JSON 字节编码：** Python `json.loads` 可读取 UTF-16/UTF-32 字节定义，先前 Rust 只接受 UTF-8。当前 `wire.rs` 已增加 BOM 和零字节模式识别，并保留原始字节供摘要；已有 UTF-16 fixture。审查者只读运行了 Python 解析与定义校验，未运行 Rust 测试或声称覆盖所有编码边界。

## 接口与验证范围

Rust 路由先认证 bearer，再按允许的 principal 调用准备服务；原始请求字节参与 definition SHA，提交后写入 CAS 并回读。源码将模板 plan SHA、build、账户矩阵、角色、来源引用和披露规则绑定到新计划，并对同一研究 ID 的不同原始字节返回冲突。上述是静态调用链观察，尚需在隔离安装中完成真实 HTTP、CAS/数据库中断和静态与动态并发准入验证。

Root 报告固定版 Windows `dividend_preparation_native` 测试 11/11 通过，覆盖 UTF-8/16/32（包括无 BOM）、原字节 SHA、Python 数值等价、八项来源的缺项、动态研究并发以及真实 junction 拒绝。该测试不覆盖静态与动态准入并发，也不消除检查后目录替换的 TOCTOU；真实 HTTP 和 CAS/数据库中断验证仍待完成。
