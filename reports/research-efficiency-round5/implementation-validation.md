# Round5公共实现验证

2026-09-19，最终组合105项通过（96.63秒）。执行范围：round_delivery、round_delivery_aer、round_delivery_retry、campaign_delivery、research_session、continuity、workflow_hardening、publication_recovery、lane_publication、aer_development_gate、fsta_migration、weight_cash_roundoff、round5_onboarding、round5_fsta_onboarding。工程fixture不计真实研究候选。

公共交付由原session统一核验N≥5、M>0、R=M；正式trial和原生campaign分别引用自己的冻结计划、原生账户和真实Base。没有新增数据库、调度器、策略评分器或五套lane流程。

本轮实际发现并修复：多cohort按任一成功误计数、候选身份交叉归属、原生campaign缺接线、低干预直接跳过描述性账户、真实Base与control混用、原worktree退休后的账户恢复、正式试验重试目录被拒、迁移后新评价相对路径误归属、多次部分复盘仅恢复第一份账户。旧失败和原科学资格不被追认。

重试回归保留首个attempt真实候选账户与失败：成功重试或同合同显式repair只补齐一次比较，改变cohort不豁免原比较，所有已产出账户的attempt均需复盘；退休后不从新attempt伪造旧attempt缺失账户。原目录尚在但账表损坏时保持失败。

FSTA亿元本金满仓10bps路径暴露浮点支出多出约1.49e-8元；修复向下微调可负担成交量，原现金容差不变，既有成功路径保持。原14角色+5个Base路径满仓fixture通过。新增research_base保留历史研究比较身份；父级删除了无全lane原门槛依据的first_vintage硬要求，具体来源限制仍需逐候选核验。

中间测试失败均为真实记录：原blocked-only完成测试与新需求冲突、测试fixture方向/计时参数设定错误、真实list版本被误作dict、测试运行时修改代码触发运行时身份拒绝、初始迁移/部分复盘反例失败。修复后最终组合通过；并未将测试运行中变更源码的结果当作稳定验证。

开发细节及原失败见[AER报告](../research-efficiency-round5-aer-implementation/README.md)、[campaign报告](../research-efficiency-round5-campaign-implementation/README.md)、[接入报告](../research-efficiency-round5-onboarding/README.md)。真实市场研究与归档清理进展见[Round5第8节](../../docs/research-efficiency-round5-requirements.md)。
