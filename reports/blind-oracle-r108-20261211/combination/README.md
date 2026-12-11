# R108 C 收益前交接

五个冻结组合在 V1 全段形成五个不同目标，每个组合相对自身 A-only 与 B-only 均有实际干预。C 路登记账户计划、提交作业、计算组合收益和查询 R108 后续窗结果均为零。当前交付范围是收益前设计与目标核验；研究是否达到 25% 尚无新账户证据。

|组合|开门调仓日|关门调仓日|相对 A-only 改变日|相对 B-only 改变日|相对 P00 改变日|
|---|---:|---:|---:|---:|---:|
|C01 · N15 × 离散度下降|87|83|82|9|91|
|C02 · N15 × 离散度 <0.75|130|40|38|14|53|
|C03 · N16 × 离散度 <0.75|130|40|38|14|53|
|C04 · N16 × 波动率 <0.75|122|48|48|16|64|
|C05 · N08 × 波动率 <0.75|122|48|48|13|61|

共同 V1 有 1,699 个交易日、17 只 ETF、170 个 A 方调仓日和 85 个 Base 调仓日。关门时有些 A-only 原来已是现金，故关门日数可大于改变日数。十组两两比较相差 6–100 个调仓日。最接近的 C04 与 C05 共用波动门控，另有六日权重相异。以上均为收盘目标，实际持仓和费用仍待 Rust 账户回执。[配对、假设和账户协议](design.md) · [冻结身份与完整公式](freeze.json)

## 可复核的原件与探针

- 从 R107 中央冻结 A/B 试验原件和 B 正式 seal 选定 N15、N16、N08 及三条技术准入规则。直接父控制为 R107-A P00 的 V1 试验 `b4220241027f4db48c5c4dfb32f05788`，原运行 `55c5f8aa31d7451b85848c1b8416c31d`。B 的 Top1 旧账及旧 `neighbor` 都不代表本次 P00×B 控制。历史账表的原构建为 `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`，回执范围为 engineering。
- 从原 strategy 取稀疏形成目标，再对原 formation receipt 及 frozen target parquet 的全部单元逐值核对。P00、三项 A 和每次相同的 Base 均通过，每次比较 28,883 个日×ETF 权重；实际形成日期也完全一致。从冻结行情包读取特征、从原 signal_code 独立重放得到相同结果。原行情包、开盘裁决、市场输入和后续可复用的已形成账户输入均有 SHA 引用。一次操作内用 FrozenReadback 复用同摘要只读对象。
- 组合逐形成日复制原格或写入现金事件。另用原 B 程序只替换最终两个分支的输出，以 1/0 显示原谓词，1,699 日均为市场广播，对齐 A 形成日后逐格验证。首次无前值、前值缺失、当日缺失、恰等于阈值、当日并列两名等边界有定向反例。
- 此次四条原选强在 V1 实际调仓日上，错误加入正分过滤碰巧产生零处差异。按真实 AER 构造注入两只可买 ETF、评分 −0.2 与 −0.3 的反例，原规则各持 50%，误开 `positive_score` 后两席均消失。关闭时给两者同赋 −999，又会按最大并列名次 2 买入。市场层显式写空目标可在这两种情况下正确执行。
- U6 对全部特征、波动、日期对应的代码和列做同步随机双射，U7 另将全部会话平移 727 天，两项均从冻结收盘输入重跑评分、排名和目标，13 条流全部同构。U4 保留固定池覆盖未知。源名册未证明历史全市场完整，未使用当期基本面或资产分类。

## 归档与恢复

首次形成任何组合目标前，已将设计和冻结 JSON 归档并逐字回读。该清单 SHA 为 `65e260c34ca695b80930d8d98a47cd03b81601d1d002a73ec51509cbc512d78b`，483 字节。最终目标证据包回读了 19 个成员，合计 611,454 字节。输入引用、SHA、存储命名空间与包清单均在 [NAS 回读引用](evidence-ref.json)。

|成员|字节|SHA-256|
|---|---:|---|
|收益前 freeze.json|40,176|`b9c3f30a370331c5b2861ffddaad8fd0b44aeae163f45cf090a0246cdb437b6f`|
|收盘目标 targets.json|186,542|`ea46b46cf64407c9437747487af45261cdfa5d5f129b14bd8ee0cc1505503d10`|
|逐日门控输入和状态 regimes.json|181,117|`238a28b9a14160c5b20cdaf81e2873d48e9f07808dac342b8aac955715584e02`|
|逐项核验 close-only.json|7,624|`0290f31d8013a46b078ce85954d05800b88a228bd32933a41ae3158b8d32c5ae`|
|最终 NAS 包清单|5,002|`f61f3454c83acc866a0975151b4391a5ee823fc7f86282462c92d94b912a0843`|

在本次 worktree 或已集成相同源码的仓库根目录，可以取回原包。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path + ';' + (Get-Location).Path
$env:TEMP = $env:TMP = $env:TMPDIR = 'D:/agent-data/tmp'
@'
import json
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
ref = json.loads(Path("reports/blind-oracle-r108-20261211/combination/evidence-ref.json").read_bytes())
store = CentralStore(prefix=ref["store_prefix"], archive_root=ref["archive_root"])
bundle = ref["bundle"]["sha256"]
manifest = store.resolve(bundle)
assert file_reference(manifest) == ref["bundle"]
output = Path("D:/quant-engineering/blind-oracle-r108-20261211/combination/root-restore")
store.restore_tree(bundle, output)
for name, member in json.loads(manifest.read_bytes())["files"].items():
    assert file_reference(output/name) == {"sha256":member["sha256"], "bytes":member["byte_size"]}
'@ | & D:/miniconda3/envs/backtesting/python.exe -B -
```

独立重算收盘目标使用 [prepare_combination.py](../../../tools/research/blind-oracle-r108-20261211/prepare_combination.py) 的 `targets --recheck <新的D盘子目录>`。子目录须位于上面的 combination 工程目录内；不重新执行 freeze。实际复算确认 targets 与 regimes 两个文件逐字一致，诊断除起止时间外全部一致。

## 工作记录与后续依赖

2026-12-11 北京时间 19:06:30 开始，19:14:41 固定设计，19:15:27.615 至 19:15:31.830 完成成功的目标核验，19:17:15 完成 NAS 回读。设计前检索误向 Windows 原生 rg 传入通配路径，后改为目录检索；首次探查将 identity 从 schema 导入，核对源码后改读 ledger；首次按通用归档根查找未命中，随后按 R107 回执的 four-lane-rust 命名空间定位。首次目标诊断假设真实样本必有正分过滤反例，在空清单上退出；只修正了零例的记录分支，原设计与五个配对保持原 SHA。首次最终归档遇 C 盘联接路径和 D 盘物理路径混用，在发布前退出，规范化脚本路径后归档成功。失败均未产生研究账户。

定向测试 10 passed、3 skipped，覆盖市场门控构造和既有现金过滤。离线 `ops/verify_gate.ps1` 通过 docs 和 python，211 passed、11 skipped，耗时 93.62 秒。两项 NumPy 告警均来自既有全缺失现金诊断。清除了测试进程的 BT_ARCHIVE_ROOT，跳过依赖真实账户服务的用例。阶段起止、总墙钟、可复算的读回数和门禁原日志见 [验收记录](verification-ref.json)。未单独观测的时段不填零。

Root 集成 [AER 的 market_gated_grid](../../../src/quant_research_blind_oracle/adapters/aer_etf.py) 后，先按已冻结输入、源码及目标核 SHA，再决定放行账户阶段。V1 已准备 13 条目标流，对应 39 个唯一的流×情景比较格；仍需按原作业及工程回执核对可复用格。现有 form_aer 的普通 V1 默认只给候选跑压力，旧 neighbor 为多一席的排名控制。后续形成时要显式绑定 P00、A、P00×B、A×B、真实 Base 的 role/target_event_dates/scenario，可复用 R107 市场及各情景的已形成输入，以本次候选目标替换目标字段并绑定原形成日。验收时逐格比较实际消费的冻结目标、日历和情景，已验成功的同格按原运行复用。新账户要经 Root 放行的既有隔离 Rust 工程入口，O1 在 V1 前三锁定后接手后续窗口。此阶段未安排新账户作业。
