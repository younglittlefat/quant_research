# R107 C1：已支付现金分红特征的有界可行性核验

2026-12-11。结论：**现有冻结证据不足以为完整 V1/V2 和已声明 V3 窗口准入该特征，停止特征实现。** 这是工程支持任务的缺口交付，不是候选、收益结果或已通过的 PIT 特征。未计算账户收益，无法对净 CAGR >25% 作判断。

仅检查当前主板适配器的两个冻结股票包及其原始 dividend 响应；未重做 NAS 目录普查，未查询新供应商数据，未使用 ROE/PB/dv_ttm，未缩短窗口。R106 的价格特征、cash gate、旧配置及 off 行为原样保留，`PIT_EVIDENCE_REQUIRED` 未放开。

## 核验对象及准入边界

拟核验的单一特征为：过去 365 天**实际已支付**的税前现金，按形成日已可用股份单位折算，除以形成日未复权股价，再在相同可交易资产半池内排名。现有 `paid_yield_at_dates` / `PaidCashHistory` 可提供该计算，但同时检查三年支付记录的有效性；必须保留这一预热依赖。形成日 t 仅可使用 `pay_date < t`、经证据核实的实施/修订披露早于 t，以及 `share_available_date < t` 的股份变化。不得把登记日、除权日、支付日、送转可交易日互换。此段描述被核验的候选含义，不是已冻结研究定义。

实际窗口从当前 `MarketAdapter.window` 读取：V1 与 V2 均为 2018-01-02 至 2024-12-31；原 Early 为 2015-01-05 至 2017-12-29，使用已声明 supplement 后为 **2010-01-04 至 2017-12-29**；Recent 为 2025-01-02 至 2026-12-07。V0 是合成窗口。V1/V2、原 Early、扩展 Early 和 Recent 均未获得本次分红特征准入；未以更短窗口替换。

## 关键证据

1. **原始早期历史存在，处理表被裁剪。** Early 处理表最早支付日是 2009-07-01，但原始响应含 1992 年起的支付记录。在 2007-01-04 至 2010-01-03 的三年区间，Early 原始响应有 2,448 条正现金支付记录、1,091 个供应商代码；单年区间有 869 条、850 个代码。主包对应三年为 2,425 条、1,079 个代码。这些是保留重复/别名的原始记录计数，不是唯一支付数或历史可交易池覆盖率。**不再将处理表缺少前半段等同于 NAS 原始历史不存在。** 现有处理表不能直接供给完整三年预热；原始响应即使重建，也仍须解决下述时钟及版本证据。

2. **原始载体是晚期供应商快照，未提供历史修订的可用时钟。** 主包全部 3,409 个主板原始响应采集于 2026-12-08，Early 的 2,134 个响应采集于 2026-12-10。每页原字节、SHA、bytes、行数均已核对；最大 110 行，未达到请求声明的 6,000 行上限。它证明这次响应被完整保存，不证明供应商历史无遗漏。两包的 2,115 个共同页面有 7 个数据载荷变化，不能据此猜测修改发生的历史日期，也不将变化一概称为历史重述。

   主包 metadata 明确写有 `Provider snapshot has historical economic dates but no complete history of corrections or original publication times.`；Early 也明确声明缺少历史披露及修订时间。当前 normalizer 将 `known_at = imp_ann_date`，`vintage_id` 是整页响应哈希；主板处理表全部行符合这一赋值。它们没有逐事件原公告/更正原件、版本披露时点及替代关系。仅筛选 `imp_ann_date < t` 能阻止未来实施计划，却无法证明某条今天保存的旧期金额在 t 当时就是该值。仅按 fetched_at 则整个截止日前的研究窗口都不可使用这些新快照。这里认定的是**无法证明准入**，并未声称每一条实付金额都被重述。

3. **存在真实的股份单位歧义，不能靠补零或加总解决。** 主包主板处理表有 101 条 `overlapping_implementation`、8 条正送转缺少可交易日、4 条正现金缺少除权日。例：`000033.SZ` 同为 2016-04-14 登记、2016-04-15 除权，两条记录的股份可交易日分别为 2016-04-15 与 2017-05-24，送转率分别为 0.30454572 与 0.3045457，一条现金为显式 0，另一条为空。不能将两条都乘入股份分母，也不能据今日顺序任取一条。Early 有 22 条 overlap；`000738.SZ` 同实施/登记/除权时钟却有 0.041 和 0.021 两个现金值及不同报告期，需要原权利证据判断可否相加。原页没有 `base_date/base_share` 或原公告单位定位；现有 CNY/股及股数比例字段名不足以裁决上述案例。普通分红之外的配股、合并、面值变化等股份映射也不在该表的完整证明范围内。

4. **未记录、未知、零现金和无支付不能混同。** 主板处理表仅保留正现金或正送转实施事件；主包 3,407 个已协调实体中 157 个没有处理事件，Early 2,132 个实体中 307 个没有处理事件。该集合不是“零分红公司”。主包还有 530 条现金为空、38 条显式零现金；Early 分别为 284 和 9。显式零只描述那一个事件，不证明整段无支付。原始实施记录中，主包 401 条、Early 411 条正现金缺支付日（全历史计数，不冒充窗口内计数）；缺日不能以除权日代替。处理表中的主板现金还有 27 条支付晚于 Recent 截止日，故“已实施”也不等于“截至形成日已支付”。

5. **资产范围与半池规则已核代码，未伪造每日覆盖率。** 现有 `main_directory` 从协调身份和主板区间投影，包含退市边界（主包 213 个、Early 211 个），不是今天幸存者名单。原始响应数 3,409/2,134 与实体数不同，存在历史别名，不能直接按供应商代码当独立证券。当前 `BlindOracle._run` 在 V1/V2 中先用原 seed 分半，再调用适配器；若以后准入，分红原值和排名都须使用传入的同半池实体及同日可交易资格，不能全池排名后切半。当前未生成分红面板，因此每日 eligible formation × reconciled entity 覆盖率为 **未测/null**，不是 0% 或 100%，也没有声称完成新的半池隔离测试。

两个包里的 notice PDF 是现有代码映射的股票更名/代码变更原件（`stock_source_capture.py` 的 000022→001872、000043→001914），本次未把它们当分红逐行披露证据。FIRE 银行子集和 Dividend R1/R3 的已知范围/版本限制沿用准备审计，未扫描或混入这两个包补齐窗口。

## 最小可复现缺口与重开条件

最小反例可直接由主包 `implemented_dividends.parquet` 筛选 `entity_id == '000033.SZ'`、`record_date == '20160414'`、`ex_date == '20160415'` 重现，再沿 `source_ref` 读取 `raw/dividend/000033.SZ.zip/dividend-0.json`。机器证据的 `sources.stock.normalized.examples.overlapping_implementation` 保存这两行及页哈希。

该反例本身可以屏蔽；**仅屏蔽 overlap 仍不能为其余行补出历史版本时钟和缺失/无支付覆盖证据**。要重新评估一个明确子集，需要其真实实施及更正原件/已保存历史观察、对应披露时点、现金与股份单位和适用区间，以及每个形成日所需三年支付与单位转换历史的完整性证据。允许无法证实的单元保持缺失；不得宣称没有响应的单元为零。先用这些具体原件证明子集，再决定是否接入已有组件，不需要新增通用证书平台、引擎、表或账本。当前任务未授权新采集，未启动该步骤。

公共计算函数读取现金、支付和股份时钟，不能核实原公告或版本。`ex_date_paid_features` 是另一份经济除权日合同且还绑定既有财务有效性列，不能为缩短预热或绕过缺失来源而默换。没有合格输入时，添加一个数学上只读过去日期的函数或合成 future-poisoning 测试不会补齐真实来源。因此本次没有实现特征，也没有宣称新增金融事件时钟、未来污染、账户或侧信道验收通过。

## 交付、归档及复现

- [小型证据引用](evidence-ref.json) 保存窗口、精确来源身份、计数与被核代码 SHA/bytes；不是准入证书。
- [有界核验脚本](../../../ops/blind_oracle/audit_paid_dividend_source.py) 固定这两个既有包，只读包内主板 dividend 响应和少数元数据成员。复用现有归档 API，没有新增状态表。
- 完整机器证据：`4326ae9d5f391a238a97f07aa1c14cc68b00289900dc4ed352b13b3ec2a72fc4`，**5,940,252 bytes**。已通过 `CentralStore.archive_evidence` 归档并 `resolve` 回读、重验 SHA/bytes。对象 URI 在小型引用中，原始大包继续使用 NAS 的已有对象；D 盘文件只是可丢弃副本。
- 主包：`2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3`，1,469,941,968 bytes；其分红表 `d4d5cbf9b6cf3d2e9d4f4b9dc32c374ab2a7b6c7f30bd04033f98571efa83802`，855,543 bytes。
- Early 包：`734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491`，251,220,168 bytes；其分红表 `07ff31d82d36307948879ba9309d4a341c80df41985cb252a5268b6cf32ec014`，181,301 bytes。

```powershell
$env:PYTHONPATH="$((Get-Location).Path)/src;$((Get-Location).Path)"
$env:PYTHONUTF8='1'
$env:TEMP='D:/agent-data/tmp'
$env:TMP='D:/agent-data/tmp'
$env:BT_ARCHIVE_ROOT='\\FNOS\quant\backtesting_archive'
& D:/miniconda3/envs/backtesting/python.exe -B -c "import quant_research_blind_oracle; print(quant_research_blind_oracle.__file__)"
& D:/miniconda3/envs/backtesting/python.exe -B ops/blind_oracle/audit_paid_dividend_source.py --output D:/quant-engineering/blind-oracle-r107-20261211/c1/paid-dividend-source-audit.json --archive
```

已核导入位置属于本工作树 src。重复执行产生新的审计时间/摘要，但输入对象固定；历史审计原件不覆盖。归档前仅检查既有 `qr_object` schema；对象登记是唯一中央写入，无研究 task/trial/PUBLIC/campaign/lease 更新。没有账户回测、工程服务运行、Rust 构建/发布或 8788 操作，没有修改受保护执行路径、部署 shadow 或 G 盘工程。

首次核验因 pandas 对 `str` 与 `None` 日期比较抛出 TypeError，尚未写出证据；脚本改用 nullable string 保留未知，随后完整核验成功。终端两次 `rg` 的 Windows 通配路径错误仅影响辅助代码定位，已改用真实目录下的 glob 参数，未影响包核验。生产代码未变，Root 负责集成和提交，本工作树不提交。

验收：`ops/verify_gate.ps1` 通过 docs + Python，**180 passed、11 skipped、2 warnings，115.43 秒**。11 个跳过项需显式 NAS 服务环境；本次去掉 `BT_ARCHIVE_ROOT` 运行离线工程 fixtures，未触发服务账户。两个 warnings 来自已有现金反馈空/全 NaN 负例。`git diff --check` 通过，`src/` 与 `rust/` diff 为空，七个被核实现/脚本文件的引用逐项匹配实际字节。真实证据核验是两个整包摘要及 5,543 个主板原始响应的字节/页行数检查、已有对象 schema 核对和新证据归档回读；这不代表缺失的 PIT 来源验收已通过。交付共三文件：本报告、小型引用、核验脚本。
