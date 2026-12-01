# A 股现金分红研究 · 首轮

本轮比较跨行业持续派息、股息覆盖、税后换股、派现 ETF 和股票/ETF 分散组合。每个账户独立投入 100 万元现金，另用 50 万元考察整手和最低佣金。2020-01-02 至 2026-11-30 的连续账户共 1,674 个交易日，七个独立年度另算。[策略与对照](freeze.md) · [基金公告核对](etf-source-audit.md) · [研究合同](../../docs/research-framework/a-share-dividend-income-lane.md)

## 复核方法

研究目录为 `\\FNOS\backtesting_archive\quant_research\research\dividend-income-20261201`。在主库将 `PYTHONPATH` 设为本次源码的 `src`，使用项目 Python 环境。`$round` 指向该研究目录，`$tokenFile` 为既有市场数据凭据文件。对已有冻结包可直接执行后两条命令，账户按各自身份及校验和恢复。

```powershell
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage static
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage events
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage formations
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage verified-formations
python -m quant_research_signal_runtime.dividend_market "$round/input" --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research references $round --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research prepare $round --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research run $round
python -m quant_research_signal_runtime.dividend_report $round $release reports/dividend-income-20261201
```

`prepared/manifest.json` 绑定行情、来源、月末特征、目标、公司行动与缺口。每个研究账户保留实际订单、持仓、现金、应收、补税及日净值。正式服务的范围通过 `ops/backtest_service/client.ps1 plans --lane a_share_dividend_income` 查询。当前混合股票与 ETF 研究回放登记为工程环境，正式采纳须取得对应服务的准入和签名。
