# FIRE56 原动作表未来付款探针勘误

原 `tools/research/research-c3171e3edafa4ca8afc1e0bb8ebac48b/action_probe.py` 和 `artifacts/research-sessions/research-c3171e3edafa4ca8afc1e0bb8ebac48b/action-probe.json` 保留。原代码仅在表存在 `ann_date` 时才筛公告时点，但原生动作表只有 `record_date`、`ex_date`、`pay_date` 等，没有公告日期。故其中 `known_future_paid_count` 实际是事后完整动作表内未来付款计数，不能代表形成日已经公告或已知。`pay_date` 和 `ex_date` 均不能代替公告可见时点。

本轮正式策略完全不使用未来付款或“已公告”判断，只使用严格早于形成日的历史真实付款；ETF历史分配也仅在付款已发生后纳入。原计数不用于候选、形成目标、来源准入或经济结论；若未来研究要使用待付分红，须回到含真实公告时间和版本可用日的来源重新冻结。
