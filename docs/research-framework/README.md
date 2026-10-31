# 研究框架开发与接手

当前：设计与文档整改已完成；信号层实现获准但未开工，新框架API/CLI、50策略回执、生产安装均未交付。不要把规格里的build_signal等设计名称当已有命令。本文随实现更新实际用法，不复制另一份验收门槛。

## 选择工作

- 信号层开发：读[总需求与进度](../research-signal-and-cohort-execution-requirements.md)和[信号规格](../research-signal-layer.md)。下一步P0冻结五lane各10策略的输入、旧结果、身份影响、收益基线和预算。
- 执行层开发：读同一总需求和[执行规格](../cohort-execution-layer.md)；当前保持设计阶段。
- 接入3840生产或维护其载体：才进入[该任务契约](../native-3840-execution-contract.md)。普通开发不读整份补录历史。

## 已有可核查入口

在本工作树执行git status、git rev-parse HEAD确认实际版本与他人未提交文件。使用已有Python环境时将PYTHONPATH指向当前工作树src，并核对quant_research的实际导入位置；不修改共享editable安装代替版本绑定。

现有输出边界为[lanes/adapters.py](../../src/quant_research/lanes/adapters.py)的targets及details中的decisions/receipt，账户仍使用[runner.py](../../src/quant_research/runner.py)。REGISTRY列出五lane；这些是现有接口，不是新框架验收证明。

## 实现后必须补齐的使用资料

随首个可运行切片提供真实导入/命令、最小入参及返回、冻结输入取得方式、正常示例、缺引用/时点错误等失败示例、测试和同输入比较方法。每条命令绑定实际版本并运行验证，不放不能执行的占位命令。

新增策略应说明哪些只改定义/机制、哪些需新增算子或核心准入；记录旧spec如何取回原依赖。五lane结果指向单个工程报告索引，每项可追到原结果、新结果、完整核验、计时和限制。

接手先读失败/未知及下一步，核回执再复用成功阶段；实现、安装、验收和采用分列。普通README、规格和开发记录由Git保存，文档修改只检查内容、链接和差异。清理核引用；研究/回测证据另按合同核NAS取回，不移走仍被使用的工作树或原件。
