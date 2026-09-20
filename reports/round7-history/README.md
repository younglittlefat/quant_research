# Round7 历史缺口实机验收

13 条已逐项核对：8 份文件恢复后与旧登记 SHA256、字节数完全一致，并恢复了旧逻辑名查询；3 条趋势记录是请求了未登记的文件名；2 份 AER 原件仍缺失。不能称为 13/13 原件恢复。

本次没有运行策略回测、重新计算收益风险或重写经济复盘，因此新增候选/回测/复盘均为 0。这是历史原件恢复任务，不计入每轮 5 个候选配额，也不改变旧研究资格。

| 原研究 / 文件 | 分类 | 具体恢复方法或原因 |
| --- | --- | --- |
| `20260625_adaptive_etf_rotation_iter105_research_retrospective` / `artifact_paths/mechanism_cards` | 原字节仍缺失 | 旧机制卡与其依赖的原 outcome CSV 都不可读；原路径、同 SHA 别名及精确 Git 路径无原件，保持缺证。 |
| `20260625_adaptive_etf_rotation_iter104_research_retrospective` / `artifact_paths/mechanism_cards` | 原字节仍缺失 | 旧机制卡与其依赖的原 outcome CSV 都不可读；原路径、同 SHA 别名及精确 Git 路径无原件，保持缺证。 |
| `20260625_adaptive_etf_rotation_iter104_pit_stress_source_rebuild_batch` / `artifact_paths/strategy_contracts` | 精确恢复 | 使用已归档 JSON 原值及原 dataclass 键顺序恢复原缩进格式；整份旧 SHA 相同。 |
| `20260625_adaptive_etf_rotation_iter102_research_retrospective` / `artifact_paths/mechanism_cards` | 精确恢复 | 从历史实际目录找到原文件，不改变任何字节。 |
| `20260625_adaptive_etf_rotation_iter102_tail_budget_resurrection_batch` / `artifact_paths/strategy_contracts` | 精确恢复 | 从历史实际目录找到原文件，不改变任何字节。 |
| `20260616_adaptive_etf_rotation_iter53_research_retrospective` / `artifact_paths/mechanism_cards` | 精确恢复 | 已有原内容仅恢复 LF→CRLF 换行；整份旧 SHA 相同。 |
| `20260615_adaptive_etf_rotation_iter52_research_retrospective` / `artifact_paths/mechanism_cards` | 精确恢复 | 已有原内容仅恢复 LF→CRLF 换行；整份旧 SHA 相同。 |
| `iter42_retro_smoke` / `artifact_paths/mechanism_cards` | 精确恢复 | 已有原内容仅恢复 LF→CRLF 换行；整份旧 SHA 相同。 |
| `20260509_trend_risk_budget_defensive_sleeve_feasibility_after_refresh` / `research_item_contracts.json` | 原请求名称不成立 | 精确 MySQL 目录和该 run 全部留存 Git 版本均无 research_item_contracts.json；改读实际 summary.json 的合同/假设，不制造同名文件。 |
| `20260509_trend_true_pit_cross_sectional_candidate_panel_after_refresh` / `research_item_contracts.json` | 原请求名称不成立 | 精确 MySQL 目录和该 run 全部留存 Git 版本均无 research_item_contracts.json；改读实际 summary.json 的合同/假设，不制造同名文件。 |
| `20260511_trend_technical_method_family_smoke` / `research_item_contracts.json` | 原请求名称不成立 | 精确 MySQL 目录和该 run 全部留存 Git 版本均无 research_item_contracts.json；改读实际 summary.json 的合同/假设，不制造同名文件。 |
| `20260618_equity_market_neutral_iter10_research_retrospective` / `artifact_paths/mechanism_cards` | 精确恢复 | 使用已归档 JSON 原值、原 writer 字面列顺序与原换行格式恢复 CSV；整份旧 SHA 相同。 |
| `20260618_equity_market_neutral_iter11_research_retrospective` / `artifact_paths/mechanism_cards` | 精确恢复 | 使用已归档 JSON 原值、原 writer 字面列顺序与原换行格式恢复 CSV；整份旧 SHA 相同。 |

逐份文件指纹如下；“相同”指原 SHA 与恢复后的实际字节 SHA 相同。无原 SHA 的 3 条请求不能用新文件补写成成功。

| 原研究 | 原 SHA256 | 恢复 SHA256 | 字节数 |
| --- | --- | --- | ---: |
| `20260625_adaptive_etf_rotation_iter105_research_retrospective` | `a1048c6dad4e50152667d87384d00e3756bc5d235061f82d821e5812e6fe6c0f` | `未恢复/不适用` | — |
| `20260625_adaptive_etf_rotation_iter104_research_retrospective` | `aed46f6f5eff4868cf5ea940bc8cddd4b98d20fb74e3505248ef31bcb58d90c5` | `未恢复/不适用` | — |
| `20260625_adaptive_etf_rotation_iter104_pit_stress_source_rebuild_batch` | `5d86885ce938de47eb8220d7bd380e2ce98145a44393994eb9e6e22b47ac9f9e` | `5d86885ce938de47eb8220d7bd380e2ce98145a44393994eb9e6e22b47ac9f9e` | 18967 |
| `20260625_adaptive_etf_rotation_iter102_research_retrospective` | `ef12256d04643c17974e77a6e95245c3c47e149c4ec25bc4d96c15013a78e0d0` | `ef12256d04643c17974e77a6e95245c3c47e149c4ec25bc4d96c15013a78e0d0` | 17657 |
| `20260625_adaptive_etf_rotation_iter102_tail_budget_resurrection_batch` | `03fbc0df5c02039a9f4c96ce2dd98a8d39b47bd683c12846eb92692363074912` | `03fbc0df5c02039a9f4c96ce2dd98a8d39b47bd683c12846eb92692363074912` | 18369 |
| `20260616_adaptive_etf_rotation_iter53_research_retrospective` | `83330b141d694badab7f20b304dc89cb255b981b8995c5ede505a03879debd5b` | `83330b141d694badab7f20b304dc89cb255b981b8995c5ede505a03879debd5b` | 28288 |
| `20260615_adaptive_etf_rotation_iter52_research_retrospective` | `5960e9863bb86ccdb80e4d6d377d954a42abfcab9021edbe4b17200f0b2adeb2` | `5960e9863bb86ccdb80e4d6d377d954a42abfcab9021edbe4b17200f0b2adeb2` | 26428 |
| `iter42_retro_smoke` | `8d0dd60d502be097e340b4d9ceee7192de61b3b162bea2908850b3c9a30840dc` | `8d0dd60d502be097e340b4d9ceee7192de61b3b162bea2908850b3c9a30840dc` | 26834 |
| `20260509_trend_risk_budget_defensive_sleeve_feasibility_after_refresh` | `未登记` | `未恢复/不适用` | — |
| `20260509_trend_true_pit_cross_sectional_candidate_panel_after_refresh` | `未登记` | `未恢复/不适用` | — |
| `20260511_trend_technical_method_family_smoke` | `未登记` | `未恢复/不适用` | — |
| `20260618_equity_market_neutral_iter10_research_retrospective` | `e9d2149ea89874908353871192a9efae5fdb8765732e22819d2d7d8b64156796` | `e9d2149ea89874908353871192a9efae5fdb8765732e22819d2d7d8b64156796` | 17232 |
| `20260618_equity_market_neutral_iter11_research_retrospective` | `ab23c5d8ff463d812db44634b03adf0bc06941fdfc3360ab423b23a4e5769644` | `ab23c5d8ff463d812db44634b03adf0bc06941fdfc3360ab423b23a4e5769644` | 19166 |

趋势的三个实际入口：

- `20260509_trend_risk_budget_defensive_sleeve_feasibility_after_refresh`：`summary.json`，SHA `b9e6f0f8a1de53c9ec66f748c01ac41f80f150ef8755a9bd11619bab36099408`，其 `contract` 包含该研究的实际定义；完整已登记文件列表和 Git 路径证据在归档 `result.json`。
- `20260509_trend_true_pit_cross_sectional_candidate_panel_after_refresh`：`summary.json`，SHA `25cec852cd814fcd0bd7821dbae360809633784b555e883701f2f5c70701ca19`，其 `contract` 包含该研究的实际定义；完整已登记文件列表和 Git 路径证据在归档 `result.json`。
- `20260511_trend_technical_method_family_smoke`：`summary.json`，SHA `17c20ba87bd5963cc1a6e0a312feb5fd9fc5461c7d386789c48d5e842f742890`，其 `hypotheses` 包含该研究的实际定义；完整已登记文件列表和 Git 路径证据在归档 `result.json`。

验收与限制：8 个原件均通过旧 `legacy_document(run, logical_name)` 实读；整个证据包从 NAS 恢复到另一目录，逐文件 SHA 复核。未修改旧 research_artifact 表、各 lane 正式头和事件、评价结果或生产配置；AER、趋势、股票的正式头/事件与调查前快照相同。完整回执及异目录路径见同目录 `receipt.json`。

AER104/105 的整改边界：只有找到旧备份/存储快照中这两份卡片或其完整可验证原字节，才能关闭这两个缺口。现有代码重跑得到的新研究必须使用新身份，不能替代原文件。本轮保留错误路径、缺证原因和关联原 SHA，后续精确查找不会把它们当作“没研究过”。

实现范围：仅增加一次性定点调查、原件登记和回读脚本，复用现有 NAS CAS 与 MySQL operational_review；没有新增公共存储层、自动全库下载器或数据库表。
