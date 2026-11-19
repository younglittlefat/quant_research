# 趋势 Base 切换演算与配对影子验证

截至北京时间 2026 年 11 月 19 日晚，两项候选的切换演算已完成，20 个未来交易日的观察已登记，已取得 0 个开盘配对。正式实盘策略为 `trend_current_default_family_mix`。本次核验 LOW 与 TREND58-VOLUME-MAGNITUDE 在真实账户规模下能否及时形成可执行指令。实盘配置与订单由原服务管理。

## 已经核实的事实

- 使用当日同花顺同步的趋势策略持仓和可用现金。持仓按当日原始收盘价估值，加上现金与账面总值一致。按最近一次有效目标演算，两项候选都需要一笔卖单、三笔买单，按原最低票额、100 份整手、每笔最低 5 元佣金和单边 5 基点滑点，估计现金均够用。金额及持仓保存在受限 NAS 证据目录。
- 两个候选各与三个原冻结调仓日对照，七只 ETF 的目标权重最大绝对误差小于 2×10⁻¹⁶，27 笔原订单的标的、方向、份数全部一致。近期输入读取另在非调仓日验证了七只基金的三个新增交易日，该演练不计作信号。
- 两个候选保留 2020 年 1 月 2 日以来每 20 个交易日一次的调仓相位。11 月 11 日是最近一次调仓形成日。11 月 19 日 23:29 已冻结给次日的自然指令，两者均为零笔。一次性切换演算单列，不能计入自然调仓数。

## 怎样读后续结果

观察期为 11 月 20 日至 12 月 17 日，使用上交所交易日历。预计唯一一次自然调仓在 12 月 9 日收盘形成，12 月 10 日开盘核验。影子以同一份真实初始持仓起步，首次自然调仓前继续持有它。遇到影响该持仓的公司行动或来源缺失时记录受阻。

每个形成日晚固定两项候选的指令，次晨配对同日真实 Base 已生成的可执行指令。开盘时留存行情源的买一、卖一、显示数量和原始开盘价。用买单看卖一、卖单看买一，按整笔显示数量、可用现金和相对开盘价 5 基点检查。保留第一份同时到齐的当日开盘报价，单个报价距采集最长 10 秒，采集截止 09:30:25。盘口给出当时可见的成交条件，真实排队、成交和券商费用仍需相应实单回执。

每个候选需要 20 个有效配对、首次切换盘口检查通过，并至少有一次自然调仓实际产生指令，才可能通过本次操作验证。当天没有调仓可确认指令时点，但不能验证交易成本。缺失盘口和配对日期如实保留。126 日正式替代资格沿用[趋势合同](../../docs/trend-continuous-requirement.md)。

## 证据与运行入口

NAS 目录为 `\\FNOS\backtesting_archive\quant_research\research\trend-switch-shadow-20261119`。11 项启动证据已在 MySQL 和 NAS 注册并回读，登记键为 `operational_review/trend_following/trend-switch-shadow-20261119/registration`，版本为 `a77a880210273982d71bbd10334728e815ff5c764dcfff40978fa078190ced29`。其中 `study.json` 含准确日历、冻结目标及初始持仓，`parity-readback.json` 含六次原账对照，`installed-effective.json` 含实际验证过的采集入口和时刻。

Windows 任务 `QuantResearch-TrendShadow-20261119` 使用冻结包，已从计划任务身份连接 MySQL、回读初始持仓身份，验证退出码为 0。首份信号已手工执行原入口，后续 39 个一次性触发逐一与交易日历核对。任务依赖采集主机开机、用户已登录及网络可用。每天的 `*-signal.json` 和 `*-open.json` 可按 SHA 配对，结束日正常执行后生成 `final-observation.json`。以下命令随时可读实际进度。

```powershell
$shadowRoot = '\\FNOS\backtesting_archive\quant_research\research\trend-switch-shadow-20261119'
& D:/miniconda3/envs/backtesting/python.exe -B (Join-Path $shadowRoot 'paired-observer.pyz') $shadowRoot status
```
