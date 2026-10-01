# FIRE64 源、时钟与更正核对

中央 `history_ref` SHA256 `0ed0eb4fc0c1ca3a9d3ed0d52e45027dac711c2e0be661402398d384d9ee3c5c`、收益前[原方向审阅](../fire-ten-rounds-20261001-b/round-06-direction-review.md) SHA256 `a8cae8243f2b2f7fb84ec2c93639e45cd888d9b2f2961b8364787431e718a239`、[最后方案审阅](../fire-ten-rounds-20261001-b/round-06-final-plan-review.md) SHA256 `d99072d095f68621dc14b7c38db31940e113bdfbd07d2ce53742c7018fbd4646` 均为父任务独立回读/归档的原件；父文件在父分支，本子分支不复制或改写。FIRE63 五份复盘、03现金本金补注及FIRE54-05/I12A5近邻NAS原文的SHA列于[冻结方案](plan.md)。词法未命中不推出新颖，旧窗口暴露及当前修订供应商财报不具首次公开时点认证。

本任务首先从中央新建FIRE64，前驱FIRE63已completed；继承1872参考格、未重算旧参考。研究角色与真实部署Base的本金、资产池、日频、费用、提款及资格函数按中央合同，不改生产。来源初筛 `artifacts/research-sessions/<run>/source-probe-v1.json` 漏将借还分量纳入融资候选共同字段，原输出和`bootstrap/source-probe-v1.stdout-stderr.txt`留存；`source-probe.json`校正后最小融资联合181。其后用实际执行代码重算原生已付每股、非金融共同池和逐形成日财政年/上一原披露可见日；源审 `source-audit-final-inputs.stdout-stderr.txt` 曾因局部变量 `current` 遮蔽同名模块而异常退出，失败日志留存，改名后v2/v3/v4逐次保留，不覆写原件。

最终收益前的 `source-audit-final-inputs-v4.json` 绑定执行 `study.py` SHA256 `a41c293fa4743ac4ba1e017f824769e77e34c494433fef09a85cd365e2447853`、原财报帧 SHA256 `f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93`：17形成日非金融共同池最小214，融资联合181、投资214、收款/应收214、事件登记股214；02—05行业最多两股后容量最小44，01活跃价格池912、容量60、真实24段中债负段至少5。04形成日除权实有0—21股，各角色统一排除；锚按最后已付款事件的登记日/event_id排序，后续已付现金逐笔按锚原股单位折算。初次口头将最后一形成日5股误说成全期最大5股，后按全部17行更正为21；此更正不动已冻逻辑。来源格数不是目标形成、成交、统计功效或未来股息保证。

父在最终冻结前纠正01从风险预算改为同十股股票袖定权、02应收扩张只是占款惩罚、03/05完整报告净额不是全部投资/净债务、04付款日锚改登记日原股历史价值并纳入后续已付现金及当日除权边界。早期[草案](plan-draft-v1.md)、[后续草案](plan-draft.md)与最终[冻结方案](plan.md)分开保存。五项4角色原生preflight及implementation v2目标检查通过：候选对control/parent/reverse不同形成日，01为15/15/15（两期共同预热），02与03与05均17/17/17，04为17/14/17；目标差不计实际填单或功效。父独立源/代码/目标核验已归档。七步代表账户通过后才运行候选账户。

第一项完整比较完成后立即复盘并中央登记，`task-progress-after-first.json`实得N/M/R=1/1/1；然后才累计`--limit 2`启动第二比较。第一项另用冻结输入及原目标做[同分诊断](../../artifacts/research-sessions/research-2bd52b8318e448178f6e8c7e0e50edbe/analysis/FIRE64-01/source-tie-audit.json)，并读取原账户做[目标/实持仓诊断](../../artifacts/research-sessions/research-2bd52b8318e448178f6e8c7e0e50edbe/analysis/FIRE64-01/target-execution-audit.json)。这两诊断在**首账户之后**；`returns_observed:false`只限定同分诊断没读取收益，不表示它发生在收益前。具体平局、整手零订单和两个提款强卖场景在[补注](candidates/FIRE64-01/review-addendum.md)保留。

真实阶段/试验时钟及所有运行的stdout/stderr在 `artifacts/research-sessions/<run>/timing.jsonl`、各 `campaign-limit-*.stdout-stderr.txt` 与 `bootstrap/`。只将已实际关闭的阶段记completed，不补填未知历史时间。归档时将报告、代码、原账与源失败日志纳入NAS并异目录恢复；不以本地JSON或Git替代中央原账。
