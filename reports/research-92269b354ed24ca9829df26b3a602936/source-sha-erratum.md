# FIRE60 冻结计划来源哈希抄录更正

收益前已冻结的 `plan.md` 与 `plan-v2.md` 将 paired grid 哈希抄成截短字符串 `261944f986cf26eb9249289f375b7b0fb06c5a497fc`。两份冻结文件保持原字节；正确完整 SHA-256 为 `261944f986cf26eb9249289f375b7b0fb06a0588da998153eb729f06c5a497fc`。

`artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936/bank-pair-audit.json` 的原始 SHA-256 为 `3ef529b7dad06132eace94beb353b92737fc80a98c49fb57f31672d190f3b6f8`，其 `paired_sha256` 字段记录的就是上面的完整值。修正版本实际账户使用 `bank-source-grid-full.parquet`，冻结源码内绑定其正确完整 SHA-256 `225ebd5da696bb42a360c9afde7c0d4cf051236b43d0835ad476e364ec3a9aa1`。此处是报告抄录更正，不改源帧、公式、目标、账户或收益。
