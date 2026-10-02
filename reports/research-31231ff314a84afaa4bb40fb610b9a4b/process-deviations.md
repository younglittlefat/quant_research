# FIRE76 原件、修正与边界

所有实际候选账户仍为零时记录以下来源/准备问题。错误不是新候选，不计比较数量。原版本及失败 stdout 保留；修正不改旧冻结历史字节。

- 初始 worktree 创建、读取和脚本拼接错误发生在统一 stdout wrapper 建立之前；本地完整原始 stdout 未覆盖，工具历史不能冒充磁盘原始日志。中央领取 task 的原始 stdout 保存在 bootstrap 文件；没有覆盖的时间仍未知。
- 前驱按 SHA 取回时，NAS opaque 扩展名不能直接决定报告后缀。history_entry 首次读取失败原稿和日志保留，后按目标后缀读取 SHA 核验的原件。history_exact 首次猜 plan.md 路径失败，后读取真实 plan-v3.md；没有改前驱文件。
- 首次现金流采集在 2022 年一页 SSL EOF 失败；原 manifest、35 个成功页及 stdout 保留。第二次仅补缺页，复用旧成功页，40 个成功原始页包含空尾页，errors=[]。旧 sourcecalls_actual=40 标签撤回；重建实际 HTTP 请求为 41（含失败、缓存复用另列），无逐请求仪表，不能把页数当请求数。语义修正独立文件保存。
- 初拟取得业务支付减处置流入的 05 来源共同池首形成只有 21，未产生目标或账户即撤回。原 sources/source_audit v1 及失败预检保留；当前取得业务净支付单列共同池最低 65。未填缺、放宽最低池或扩资产。
- 旧 legacy 声明 SHA 的 NAS 字节取回失败，历史原件缺失仍未知。后通过 CentralStore.legacy_document 读取 MySQL 当前 content_json 投影，另存当前投影哈希，不宣称同字节恢复。最初只挑 contract/mechanism 漏 summary-only 命中，后补 summary/decision 并读取正文。父补查税词源 gate 原文也已按父新归档 SHA 取回；税词位于 forecast 样本原因，不是税净调节策略，但不据此声称全历史新颖。
- Base seed 首次把 base_accounts 误当 accounts，第二次 cache 层级多带 bank_fire_cashflow，均在新候选账户之前失败，原稿 v1/v2 和 stdout 保留。修正后五个有效原 Base 的 identity/manifest/表 SHA 逐项从 NAS 核验，复制不可变 cache，不重新回放。

父收益前纠正已写入 plan-clarification-v2.md：decr_oper_payable 按官方中文为经营性应收减少；取得业务支付与处置流入不互换；P−M 仍是混合利润/股利/利息支付；01 共偏度仍含 beta×peer 三阶矩；03 control 为未减 W 的间接 CFO；04 有符号税分量相抵不等低毛幅度。未来独立确认、首发 PIT、2019 覆盖和原科学门保持，已暴露窗口不改称样本外。

账户执行与经济解释阶段的实际问题另追加于最终版本，不删除本段收益前记录。

父目标归档校验发现 history-supplement v1 的当前投影路径冲突：不同 logical_name 包装同用一个旧声明 SHA 目录，三份 v1 索引哈希与现存文件不等。旧索引、现存旧路径字节及 stdout 保留；v2 按 run/logical_name 与当前内容 SHA 唯一存放，13 份 MySQL 投影重取全部精确等于 v1 当前投影预期哈希，含三份被覆盖包装；第14份为父新归档税投影独立分支。这是当前投影恢复，不是旧历史声明 SHA 字节恢复。冻结 design/plan/targets 未改；关联 history-projection-correction.md。

首项经济解释登记 v1 保留，v2 将“同暴露”精确为同源池、同事前配置并列实际股票暴露差，将未观察到增量的范围限于全期五情景对必要强控，补列各提款控制强卖计数。父曾误把多数角色12槽推广为全项最大12，直接原表证实 candidate_delay=13（60日，含603337的100股），父已撤回该要求；13是正确原读数，未按错误建议改账或改成12。原表/哈希/探针保留。全部当前账户不重算。

02 初次人读解释有“三年内”残留，真实评价账户为2022—2025四个日历年切片。原 review/judgment/登记保留，v2 只纠正文句并关联更正，未改结果或重跑账户。其对P的五情景小正差保留，同时明确对−M和Base落后、控制风险取舍与净实付覆盖下降。

统一 wrapper 的研究命令真实 stdout/stderr 逐次落盘；部分初始及后续只读文件/Git工具输出没有另存原始磁盘日志，覆盖缺口如实保留，不事后转记为原始日志。最终账户、归档与结案命令仍由 wrapper 原时记录；最终稳定封存采用树外 stdout，封存进程结束后另登记/resolve 已结束日志。自建阶段按真实时刻关闭；未记的启动、CPU归因和阶段外时间未知，不回填。一次性 build_closeout.py 是未执行的早期生成草稿，不能用它覆写正式 finalize.py。
