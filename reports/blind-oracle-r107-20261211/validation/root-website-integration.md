# R107 A/B 连续账户网站接入验收

Root 实际读取[侧车引用](website-projection-ref.json)指向的工程 NAS 对象 `44ca75afcd88c7b220225bafb510853ac67baad0a2dc389e79afed1587cb248f`（1,064,221 字节），含 A/B 六名固定入围者。此处只确认 API 与实际账表连通，不替代 O3 最终连续账户金融复核和点名判定验收。

初次接入失败于 `连续账户复核账表引用不符`。实际清单同时含 JSON 元数据和 Parquet 账表，而侧车 tables 仅列账表；全部共同账表的摘要和字节本已一致。Root 将 `_review_account` 的比较范围限定为 manifest 中的全部 `.parquet` 表，再与侧车逐项严格比较，未放宽角色、场景、cohort、computation_id 或账表 SHA/bytes 核对。已有回归加入 admission/audit JSON 的真实失效结构，且继续拒绝缺表、摘要错误、字节错误及账户身份错误；两项定向检查通过。

修后六名真实曲线 API 均返回 200，Continuous 每条均覆盖 2020-01-02 至 2026-12-07 的 1,679 个交易日。候选年化、累计收益、回撤与侧车对应账户一致，固定研究 Base 日历一致，榜单与曲线的 nomination 一致，C1–C10 完整，Continuous 未添 p 值。六个侧车状态均为 ineligible；它们是已归档复核的投影，本验收不重算或改变点名决策。完整读回结果已入 NAS，见[Root API 证据引用](root-website-readback-ref.json)。

当前尚未更新 8788，也未完成 Root 最终桌面/移动浏览器验收。待 O2 完整报告及 O3 最终金融交付、C 路连续证据集成后统一发布；现役每日服务和影子账户未改动。
