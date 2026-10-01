# FIRE62 过程和更正原件

本轮五候选均在收益前冻结，共同资金100万元、969会话/17次形成、真实Base和1872格继承参考未改。所有本轮原生账户均在最终严格时点代码之后生成；无候选账户重算、无生产变更。实际阶段时钟由中央`task-stage`的reading、design、target_preparation、representative_validation、native_comparison、reporting_archive各span记录；工作区设置的不可还原时间不臆测。

1. 初稿04设想原生股息经济除息到付款的滞后，源审计发现全部为0日。该定义在收益前废弃，原[初稿](plan-draft.md)和来源审计v1—v3的代码、stdout/stderr仍在原始运行证据中。v4改为股债历史协动；其两债加权log参考不是实际组合净值。历史相似性以FIRE50-01原件对照，不能由未命中证明新颖。
2. v4来源审计首次计算完成后，`numpy`值无法直接JSON序列化，落盘失败；[原stderr](../../artifacts/research-sessions/fire-b04-bootstrap/source-audit-v4.stderr.txt)和失败代码/输出保留。仅修JSON序列化后重新运行，[重试原stdout](../../artifacts/research-sessions/fire-b04-bootstrap/source-audit-v4-retry.stdout.txt)及结果保留。这个失败不计研究比较，也不能称零错误。
3. 父收益前一致性检查指出上一财年辅助报表的原公告日若恰等于形成日会被误认为可用；当前年度已由适配器转为下一交易会话。保存[更正前study](../../tools/research/research-217e30aeefc8448e86965e2e3792bc03/study-before-parent-consistency.py)、[原plan](plan-before-parent-consistency.md)和[原审计](../../artifacts/research-sessions/research-217e30aeefc8448e86965e2e3792bc03/source-audit-before-timing-correction.json)后，将四处上一年度公告检查改为严格`< formation`。重跑17期来源数量未变，但这不抹除原时点错误；正式[计划](plan.md)与[代码](../../tools/research/research-217e30aeefc8448e86965e2e3792bc03/study.py)之后才冻结目标和收益。
4. 原生事件审计逐个event_id无重复；审计中的“非两国债现金动作”只排除511010/511260，不证明全为股票。05最后仍与合法主板股票及同财政年度正利润联结；52个无法解析财年的原生正现金动作不进入05。当前供应商修订版本不是已证首发PIT。
5. 首个完整账户FIRE62-01跑完后立即核原生现金、订单、费税、NAV和资格，并中央登记，进度当时N/M/R=1/1/1；随后其余四项运行并逐项100%复盘。普通与双费提款强卖不混用：[03补注](candidates/FIRE62-03/review-addendum.md)和[05补注](candidates/FIRE62-05/review-addendum.md)保留注册原件而澄清0/1。
6. 收口时从FIRE61复制的旧summary helper首次因为过期`study_v3`导入失败，[原stderr](../../artifacts/research-sessions/fire-b04-bootstrap/progress-final.stderr.txt)保留。保存[原helper](../../tools/research/research-217e30aeefc8448e86965e2e3792bc03/summary-before-fire62-correction.py)并改为FIRE62完整叙述后，中央进度重试N/M/R=5/5/5、ready=true；不是账户计算错误。旧叙述从未用于中央closeout。

原始命令脚本、各次stdout/stderr、来源审计版本与修正前代码集中纳入[bootstrap证据映射](receipts/bootstrap-evidence.json)并随artifact bundle异目录恢复核验。研究结果限已暴露窗口的描述性比较，独立功效/首发PIT缺证、正式替代资格和生产状态分开判断。
