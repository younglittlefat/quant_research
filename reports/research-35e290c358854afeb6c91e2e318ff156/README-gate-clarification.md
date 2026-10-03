# AER251 资格定义补注

[原README](README.md)原SHA `b3133793ea23c8247067905042ce037454a896b99d723c7568298657241f55e0`保持原字节，原账户、评价器和正式复盘均不改。

四比较的 `passed` 只检查目标事件、有效成交事件、活动收益日、权重/净值/最大单日绝对收益差异，以及development功效/MDE。源码中的 `return_gap` 是最大单日绝对收益差超过差异阈值，不是年化增益门。年化收益增量1pp、Sharpe增量0.1、风险不增加属于另行原晋级要求；02 matched普通与成本两门true不表示收益、Sharpe或风险要求通过，也不是替代部署许可。

精确执行依据：公共 `tools/aer_a12_decomposition.py:67` 的 `effectiveness`，SHA `5249f499672490a17d960672e607bc4ed0117a7045caebf3bb28535e834c3bbe`。该补注在support已开始冻结原README后追加，纳入结案交付及后续NAS原SHA回读；不覆盖旧manifest、不重算账户、不重复经济登记。
