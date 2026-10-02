# FIRE70 原失败、纠正与时间边界

收益前初稿的OHLC几何方案因实际原生报价无high/low撤回，source_audit_v1_failed.py保留KeyError失败。实际收盘支持01/04，各自来源窗口检查；金额来源仅03/05需要前两形成暖机。无依据合并资本实收惩罚撤回改为有原累计季报来源的公司内部季度现金缺口。初稿/筛查/必要控制均不计五个候选。

inspect_sources_api_failed.py原误猜CentralStore.restore_object接口报AttributeError，后按object_path读取NAS真实原件并核SHA。最初run.ps1将-c文本作文件名产生PowerShell路径错误；后改时间戳python.txt稳定捕获stdout。错误命令不产生候选账户。Windows rg通配/误名路径的失败查询保留工具输出；实际来源、历史和原件另由成功回执确认。

source_supplement.py在np.where条件分支计算log(零金额)产生divide-by-zero警告；有效金额掩码先排除非正值，最终价格幅度/金额零方差检查无排除、同键50重复行无数值冲突。警告原stdout保留，不能称无错误。父原driver SHA保护曾因后续收益前审计补证版触发，父保留旧回执后核精确新版本；非账户失败。

阶段计时真实记录：初始建worktree、接手读取及task启动早于稳定wrapper，原始工具输出可见但不冒充后来重录原stdout。source_history_design包括来源、历史、设计、代表验证与父交流；execution_review包括比较、原账读取与复盘。阶段按实际结束，不虚构CPU时间或填补未覆盖秒。最终原生task时钟与缺口保持，task_finished后归档/提交为交付操作时间。

当前只有本lane run报告/脚本写入；原代码、当前冻结经济定义、其他lane runtime和生产不修改。修订档案不可抹去，结果后解释另写复盘/补注，不按收益改变定义或重跑已有效账户。

首项完整比较后book_checks.py沿旧回执读顶层signal_start报KeyError；实际字段为implementation.candidate.declaration.signal_start。原失败脚本book_checks_field_failed.py和stdout保留，仅修正补充读取、复用有效账户，未更改目标、执行或比较结果。

首项原复盘的共同名单措辞及无直接指标支持的现金股东分散句经父纠正，原review.md/judgment.json/原注册路径字节保留；judgment-corrected.json、review-corrected.md及explanation-correction.json显式关联原SHA并以新economic-review-corrected交付身份登记。仅解释纠正，无账户重算。

模型服务Selected model is at capacity外部错误造成父两次续接提醒。实际容量错误的精确开始/持续秒未知，不补时；原run、原时钟、工作区、模型及冻结定义保持。恢复时先只轮询现有42538进程，确认01纠正版注册、02原账读取仍活着，再待其结束；未启动第二个恢复进程或重算有效账户。父只读核中央active/01与02比较，全部中断/已有结果保留。

02原复盘“同年度资产分母”范围过宽，最终解释版明确candidate/control/extra三季度特征共用最新已知年度资产，弱两年FCF父保持各年度自己的资产分母，是历史强控而非精确同分母消融；原稿及原指标小摘要保留，corrected新交付身份关联。03“前三段暖机”笔误与−CV²等式括号歧义另存更正版，实际始终前两形成暖机、2022-07-07起848会话、−CV²=−(n×HHI−1)。无公式、排名或账户更改；旧文仍留可追溯。

现金压力补充读取全部候选提款原账：02双情景2022-08-01各1强卖，04双费2025-03-03有1强卖，05双情景2024-10-08/2025-01-02各2强卖，均在各自实际新机制期。收盘现金是强卖后的余额，0breach/0unmet不等于无压力。原账户/指标不重算；cash-pressure-diagnostic.json为附加原账定位。
