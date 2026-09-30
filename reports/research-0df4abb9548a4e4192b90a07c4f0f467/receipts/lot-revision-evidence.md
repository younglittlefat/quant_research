# AER230 收益盲整手修订证据

两次修订只依据首个正目标、可观察收盘价、5万元初始本金和一手成本检查；两份原始 JSON 均记录候选账户数 0、尚未检查候选回报。原始设计、provider 与失败回执各保留原字节，支撑证据随本轮 support bundle 进 NAS；下列 SHA 可独立核对。

|对象|原设计 SHA|失败回执 SHA|首正长债目标|一手成本|处理|
|---|---|---|---:|---:|---|
|AER230-01 50/50医疗/长债|`08bc97cd29ef18e8be2a1932efb44d87a50bbe2d22e43de0a323844eab687175`|`c4b4113adb8581676da273e4863d1976d3bf76c57db47302b408b5a6a35a0be4`|2984.87元|11504.49元|10/90医疗/长债|
|AER230-04 股票回撤垫/国债余量|`3ac162b2a9ee1683dfa59a1156dde1867573df6af4b774ea2352ba7d8ca5d474`|`b981f70ae379360f8c9c45f1e46d2ad8b90e5d36f2bd2bf7f3af58005e49592c`|3974.29元|11504.49元|股票回撤垫/现金余量|

01 的修订见 [plan-v2](../candidates/AER230-01/plan-v2.md) 与冻结 `frozen-designs-v2.json`；04 的修订见 [plan-v3](../candidates/AER230-04/plan-v3.md) 与冻结 `frozen-designs-v3.json`。这些 JSON 的完整绝对路径、原 provider SHA 和来源 SHA 在各失败回执中。目标探针不是收益回测；先后目标检查既不能证明最终整手每一天均成交，也不能用作效应估计。

01 的 `medical_sovereign_half` 只是从 v1 继承的 selected 标签；目标生成器在 v2/v3 以医疗0.1、十年债0.9 的原始权重乘当日 Base 尺度，再按风控向下缩放。实际成交及新规则段权重见 [01 复盘](../candidates/AER230-01/review.md)。标签并非 50/50 的证据；冻结代码与原生账保留原样。
