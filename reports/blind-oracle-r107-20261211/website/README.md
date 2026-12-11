# R107 Observatory 结果展示

本阶段扩展原 Observatory，不新建网站、金融账户或研究账本；未提交、部署或操作 8788/每日影子。第一阶段八文件保持本工作树原字节，本阶段交付不应覆盖 Root 在主树追加的验收段。

## 展示与来源

- batch summary/detail、lane.batches 从中央 `qualification_exclusions` 读取定义数及理由。锁定时仅公开数量和概括说明；解盲后 trial 的 `qualification` 与原 `status/feedback/threshold` 分列，不删除原实验、不改历史成功或 C5。正式榜单仍只投影中央 `finalists`。
- [website-summary.json](../website-summary.json) 只保存四条路径的文字说明和报告路径。A/B 状态及指标来自中央/原已核账户投影，手填状态或指标不会被采用；原报告按解盲边界展开并标为历史记录。目标显示完整 V1 普通扣费净年化严格超过 25%。C 未交付时显示待完成；PIT 准入状态读取原 `pit/evidence-ref.json`，不创建不存在的候选。
- O3 已确认 R107 projection 契约：`validation/website-projection-ref.json` 的 SHA256/bytes 定位 NAS 同字节 `qr-r107-nomination-projection-v1`。逐候选按 `batch_id + trial_id + definition_sha256` 绑定中央名单；读取已生成的 nomination、C1–C10、C3 和比较决定，不在网页推导点名结果。
- `nomination.account_refs` 按 run/artifact、role/scenario/cohort/computation_id、完整表摘要与中央成功且 formation_authenticated 的工程 manifest 核对，再沿原 `read_account` 读取账户字节。普通候选与 research_base 进入原 `Continuous` / `series.strategy` / `series.liquidity_base`；完整交易日必须相同。实盘/市场覆盖仍走原共同区间与内部缺日拒绝规则，不拼接 V1/V2/V3。
- 缺 sidecar、定义不匹配、未观测或回读失败均显示待核验；不生成假的连续窗口。R105 原验收路径、sticky 表头、右侧宽可关闭抽屉、Sharpe、市场/实盘两类 Base 保持。

## 验收记录

源码实际导入本工作树 `src/quant_research_observatory`。临时只读实例使用 `create_app(..., start=False)`、本工作树 workspace、D 盘日志及工程端口 **18797**；没有后台刷新或新金融计算。

- 定向离线：**37 passed、3 skipped，1.71s**。覆盖锁定不泄漏、资格与历史结果分列、手工报告不能覆盖中央状态/指标、CAS 候选绑定、缺失降级、角色/情景/cohort/表摘要、日期不匹配，以及现有 R105 回归。
- 显式 NAS 只读：**40 passed，19.09s**。仅运行两个 Observatory 测试文件，包含原 M3/R105 真实回执、连续账户及市场/实盘两类 Base；没有运行账户提交测试。
- 本工作树真实 HTTP 读回：A 3 名入围记录仍来自中央；B 此次观测为 sealed、counts=13/6/0、技术排除 3，未返回其候选私有细节或 V3 收益。A 的新连续证据未到，3 名均为 unavailable、Continuous 窗口数 0。读回摘要 `D:/quant-engineering/blind-oracle-r107-20261211/c3/website-readback.json`。
- T3 preview：1920×1080 与 390×844 均无页面横向溢出，四路径说明及报告入口可见；A 入口打开原宽抽屉（1920 下宽约 1689.6px），两类 Base 与 Sharpe 保持，表头 sticky，Esc 关闭。未调用刷新。此验证仅覆盖当时已核的 A 分段账户和缺失降级，不冒充 R107 连续新证据验收。
- 本阶段路径 `ops/verify_gate.ps1 -Paths ...`：**PASS（docs, python），148 passed、3 skipped，27.05s**；无 warnings。完整日志 `D:/quant-engineering/blind-oracle-r107-20261211/c3/website-gate.log`。最终 `git diff --check` 通过。临时 preview tab 和本阶段工程实例已关闭，控制台错误/失败请求均为 0。

复核命令（代码 gate 显式清除继承 NAS，避免触发无关真实金融 fixtures）：

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path + ';' + (Get-Location).Path
Remove-Item Env:BT_ARCHIVE_ROOT -ErrorAction SilentlyContinue
& D:/miniconda3/envs/backtesting/python.exe -m pytest tests/test_observatory_blind_research.py tests/test_observatory_blind_completion.py -q
& ./ops/verify_gate.ps1 -Paths src/quant_research_observatory/blind_research.py,src/quant_research_observatory/blind_nomination.py,src/quant_research_observatory/static/blind-research.js,src/quant_research_observatory/static/styles.css,src/quant_research_observatory/static/app.js,src/quant_research_observatory/static/index.html,tests/test_observatory_blind_research.py,tests/test_observatory_blind_completion.py,reports/blind-oracle-r107-20261211/website-summary.json,reports/blind-oracle-r107-20261211/website/README.md
git diff --check
```

真实只读复核仅在上述两个测试文件范围设置 `BT_ARCHIVE_ROOT=\\FNOS\quant\backtesting_archive` 后运行。代码门禁不设置该变量。

## 依赖与交付范围

O3 的真实 `website-projection-ref.json` 尚待交付：当前完成契约读取及缺失降级，尚未完成 R107 连续账户真实端到端验收。其真实侧车到达后须核 CAS 字节、定义/账户绑定、API 与抽屉，不以合成测试代替。C 白盒验收报告及最终文字由 Root 补充；目前小报告预留 `allocation/README.md` 路径，需按实际交付调整，不把它当已验收事实。

本阶段只集成以下十文件：

- [blind_research.py](../../../src/quant_research_observatory/blind_research.py)、[blind_nomination.py](../../../src/quant_research_observatory/blind_nomination.py)
- [blind-research.js](../../../src/quant_research_observatory/static/blind-research.js)、[styles.css](../../../src/quant_research_observatory/static/styles.css)、[app.js](../../../src/quant_research_observatory/static/app.js)、[index.html](../../../src/quant_research_observatory/static/index.html)
- [test_observatory_blind_research.py](../../../tests/test_observatory_blind_research.py)、[test_observatory_blind_completion.py](../../../tests/test_observatory_blind_completion.py)
- [website-summary.json](../website-summary.json) 与本报告。

## Root 集成验收

Root逐项检查十文件并集成主树，未覆盖第一阶段修复或追加验收文档。主树显式NAS只读专项40 passed（18.75秒）；实际TestClient读回A的3名入围和0个新Continuous窗口、B sealed及3项技术排除、C待完成、PIT未准入，未生成缺少证据的连续指标。读回为 `D:/quant-engineering/blind-oracle-r107-20261211/root-website-readback.json`。Root另将总览中的多个同目的地链接合并为准确的“进入本路账户对比”入口；进入方向后，各具体策略按钮仍直接打开右侧抽屉。

正式8788尚未更新。最终部署及Root浏览器验收等O3真实投影引用与C路结论齐备后执行，不将此阶段契约测试或代理预览冒称完整金融交付。

主树提交 `42df52130`，自动门禁148 passed / 3 skipped（21.62秒），JS语法检查通过。Root核原两个阶段18个文件均已保存（两报告仅追加验收段、JS仅上述入口小修），其余差异逐字相同；工作树忽略文件仅Python/pytest缓存及Rust target构建输出，共2016文件、1,537,610,418字节，无目录联接，也未被当前安装引用。核D盘绝对路径及临时分支为已合入祖先后，已移除 `t3-4763e3c7-f81c2976f39dfe78` 工作树、Git登记及 `t3/repair-causal-sandbox-qualification` 分支，原目录不存在，无需cleanup搬迁。操作映射为 `D:/quant-engineering/blind-oracle-r107-20261211/c3-cleanup.json`；正式NAS输入/账户未动。C3交付已结束，O3后续真实引用直接交Root处理。
