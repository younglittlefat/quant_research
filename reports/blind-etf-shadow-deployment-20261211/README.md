# 两条黑盒 ETF 策略的每日影子部署

用户于 2026-12-11 明确选择以下两条重点策略进入每日影子。每本账独立 50,000 元模拟现金、零持仓；不占用券商资金，不改变现役实盘策略。影子观察不改变原点名复核结论。

| 策略 ID | 冻结定义 | 真实 trial | 构建 |
|---|---|---|---|
| blind_etf_2a089478_shadow | 2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425 | 62b1fc04e0684ad5ae0657a2494c4205 | 双 ETF、10 交易日、单只上限50%、波动目标95% |
| blind_etf_2c2adbc5_shadow | 2c2adbc597d3ea139ebfa537d0b292cc462d6fcc798ccf786858b853ab963e67 | feca49e41a39402e844372659aabb11c | 单 ETF、20 交易日、上限100%、波动目标100%、正分现金门控 |

## 每日执行

复用 `QuantResearch-Daily-signals` 的 09:00 盘前生成及 22:30 数据刷新、收盘结算。一个 `blind_etf_shadow_daily_signal` 引擎、一次共享 17 ETF 数据刷新、现有 `daily_signal_*` 表；没有新增服务、数据库表或常驻任务。两条配置均为 `research_shadow_signal`、`auto_trade_allowed=false`，券商对账排除该引擎，数据刷新不阻塞实盘 ready 批次。

基线日期为 2026-12-11；首个前瞻影子交易日为 2026-12-14。原 2018-01-02 形成锚点保持，不因部署重置。按当前交易日历，2a089478 下一形成日为 12 月 14 日，12 月 15 日开盘模拟执行；2c2adbc5 下一形成日为 12 月 28 日，12 月 29 日开盘模拟执行。期间每天更新账户，未到调仓日保持现金或原持仓。

冻结 ETF 原始输入沿用 `987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad` 至 12 月 7 日。其后从既有 Tushare 接口补 `fund_daily`、`fund_adj`、`etf_limit`、`fund_div`，存既有行情、涨跌停和分红表。复用原 MarketAdapter 形成特征，保持原 expanding percentile 的完整历史起点。每次正式盘前运行将实际消费面板压缩归档 NAS、按 SHA 读回，运行元数据绑定原定义、源码摘要、Git 提交和输入引用。

盘后只接受当日 09:30 前完成且由正式 scheduler 提交的信号。前收价格定整手、真实开盘价模拟成交，3bp 佣金（最低5元）加2bp滑点；先卖后买、现金约束和开盘涨跌幅代理与原账户口径相符。成交可用性不读取当日全日量。`None` 目标表示维持，空目标表示清仓。登记日记权益、除息形成应收、支付日收盘转现金；未知份额转换明确停该影子账，不猜测份额。此为前瞻模拟账，不是券商成交证明。

## 验证记录

- 两条评分与原 V1 AST 解释器逐元素一致；跨历史抽样形成日目标权重与原 adapter exact。
- 金融专项：4 项通过，覆盖买入现金不足、持有、空目标清仓、分红除息至支付、幂等和不可执行开盘。
- 双仓接入专项：10 项通过，包含原有主板影子回归，覆盖刷新去重、券商隔离、实际 dispatcher、拒绝盘后补造开盘交易、前瞻目标结算。
- 实际 17 ETF 行情及限制已补齐至 2026-12-10。读回面板 NAS SHA `91b837864a27ba5dece144388d26227d2f085b1edd8a46326644fafa138cf3f5`，743,210 字节。

最终部署、门禁和进程验收记录在本目录 deployment.json。源码分别位于 quant-research 的 `src/quant_research_signals/live/blind_etf_shadow.py` 与 backtesting 的 `web_api/services/shadow_blind_etf.py`、`scripts/ops/refresh_blind_etf_shadow.py`。未来停用只需禁用对应配置；历史信号和账本保留。
