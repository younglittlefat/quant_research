# Terra 独立接入试验：冻结范围

2026-11-01；基线 `15ed27e98`。用户授权一名全新 GPT-6.1 Terra、max、无对话历史的 subagent，覆盖本次任务中旧单 Root 限制；Root 仍负责最终复核与集成。不是新研究，不创建 task、不回放 NAV、不安装生产。

设计权威仍是[总需求](../../docs/research-signal-and-cohort-execution-requirements.md)、[信号规格](../../docs/research-signal-layer.md)及[既定收益门](../../docs/research-framework/composition-remediation.md)。这五例是新的工程接入试验，不替代原五 lane 各十例和旧失败，不冒称金融样本外。

## 范围与职责

- Terra 独占 `C:/Users/zijunliu/.codex/worktrees/terra-signal-adoption/quant-research`，分支 `codex/terra-signal-adoption`。先 FSTA05-02，再 TREND58-SESSION-ABSORPTION、FIRE57-03、EMN54-01、A197-01。五项均不在既有新50/旧48名单，名称/公式有界检索不证明全历史无别名。
- 每例先冻结有效来源、源码闭包、Base、全部角色、时点、金样、工作量、计时边界；不足明确拒绝，不换容易样本。A197 已找到的2026切片零干预；EMN54存在2020来源身份差异，必须核实代表性与正确身份。
- 只按实际缺口扩展现有 src 分层，公共核心改动明确记录；改核心后不能声称原核心不变即可接入。第一例独立提交后 Root 才给实现反馈，原提交保留。第一版、反馈和修复版分别报告。
- Root 在原工作树核原55角色实施声明证据、AER profile，负责首次交付复核及最终集成；不向 Terra 提供逐模块解法，不把合法能力缺口计为不遵守。
- NAS 工程根 `\\FNOS\backtesting_archive\quant_research\tests\signal-adoption-20261101`，Terra 只写 `terra/`，Root 只写 `root/` 及共同根的基线测试。生产、旧冻结输入/回执和成功账户只读。普通文档仅 Git。

## 冻结的验收与停止条件

1. 新路径准备到输出零 tools/旧 provider/CAS 源码执行；实际源码、环境、输入绑定；原计算和保存金样分别 exact，包含真实角色、decisions、receipt、implementation 及适用 trace/独立 N。缺证据不填通过，不用新代码生成 oracle。
2. B1 含私有 helper 和实际调用者共享摊销，逐 lane/总体 AST、有效行及配置/测试/整包规模分别报告，门为 B/A≤0.50。生产退役与工作树替换分列。
3. B2 必要机械编辑/命令步骤 B/A≤0.70，缺旧可比基线记未知；人工有效时间、系统耗时和协调等待分列。B6 查找解释目标≤30分钟，实际查阅/帮助/返工保留。
4. 同输入、角色、并发与输出的准备+公开信号路径三对 AB/BA/AB，配对中位B/A≤0.95、任一≤1.10；父进程和全部自有子进程同时RSS峰值B/A≤1.10。不是NAV或整轮研究提速。
5. 重复职责活动实现份数减少≥50%；相同源码只计一次，不把多候选旧文件全部计给单个策略，不把逻辑藏进harness。
6. 预算固定五个样本、零账户回放，每个有意义代码版本只执行一轮计时，最多两轮有实质修复的最终测量版本；诊断计时不得混入性能成绩。Root和Terra最终测量串行。证据无法从原合法来源取得则保留具体阻塞并完成其余可执行部分。
7. 首次提交检查硬规则违反、遗漏、提示和返工；正确拒绝计为守约，但不计为策略验收通过。一个模型五例不能外推所有agent遵守率。

## 基线与原始异常

- 实际导入已核为 Terra worktree 的 `src/quant_research_signals/__init__.py`。
- 首次pytest因未预建NAS父目录导致19个setup errors、8通过；Root补建父目录后同代码27通过（7.53秒）。不是金融/产品失败，也不是Terra产生的错误。原`baseline-tests.xml`与修复后的`baseline-fixed-tests.xml/.log`保留，测试临时目录不覆盖。
- 原工作树未跟踪审阅文档属于其他工作，不纳入提交，不移动。

## 收尾索引

最终结果见[集成报告](README.md)：五例、六个 cohort 切片完成原对照；公共核心实际扩展，单 Root 集成保留首版和帮助记录。正式时间/内存只测一个最终产品版本，旧十 AER 的优化另按原工作量复测。维护量及 EMN/A197 时间门未通过，继续保留 worktree。

收尾发现三组中间版 N 验证器只有 SHA、没有对应源码，不能复用为最终完整证据：补上验证器源码自动留存并重做这三组独立核验，不重放账户；原记录保留。具体来源、失败、测量、清理与归档引用均在报告，不修改本页事前阈值或用新统计取代原失败。
