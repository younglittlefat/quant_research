# R107 因果聚合与资格排除修复

本阶段仅修改现有 sandbox、提交准入、中央 campaign 资格和操作员 CLI；未提交账户、未读写 NAS campaign、未重启服务、未修改网站或提交 Git。Root 验收后负责部署及逐定义登记，B 路晋级继续等待该验收。基础版本为 `3cc96679e`。

## 行为与兼容边界

- 新 V0/V1/V2 提交在 reservation 前拒绝 `mean/std` 函数或方法调用，返回既有公开错误 `SIGNAL_PermissionError:<line>`。被该静态校验拒绝的请求不产生 trial 或扣预算；历史已提交失败/成功均保持原计数。
- 新 `cs_mean(x)` / `x.cs_mean()` 仅接受 T×N，按资产 axis=1、逐日期求均值：忽略行内 NaN，全 NaN 行仍 NaN，拒绝无穷；广播回 T×N。调用者显式 `fillna`，算子不推断资格掩码。每行先排序再归约，使列重排下的结果逐字节一致。它不跨日期读取；仍执行既有 future canary。
- 原 `OPS.mean=np.mean`、`OPS.std=np.std` 及旧调用路径保持不变，旧定义身份、原信号字节、恢复语义、账户和反馈不重写。此次静态拒绝只在 `submit`，不放入历史 `_execute` 或 `run_signal`。重提旧表达式属于新提交，会被拒绝；修改为 `cs_mean` 是新定义，不能拿旧账户冒充修正结果。
- `oracle_describe_schema` 公开算子限制和 `excess_cagr_band` 四值顺序：`[point_estimate_bin_lower, point_estimate_bin_upper, interval_lower, interval_upper]`。中央 CAGR 排序仍用 index 0，再用 excess Sharpe、定义摘要、trial ID；index 2 不是中央排序依据。详见[现有公开契约](../../../ops/blind_oracle/README.md#signals-and-feedback)。

## 已证实反例与尚未声称的结论

[Root 合成诊断](../r107b-aer17-entry-exit/aggregate-diagnostic.json)指出三个 B 定义错误地把全局 `mean` 当逐日截面均值：`4f84a65823cd4446a5a2423c7e144700`、`98c7a44fe3ce414890e1794b25864c57`、`274eb8911ab14b6cbea3255a434791fd`。

代表测试用一个 8×3 合成矩阵：前半不动，只把未来后半从 +1 改成 −10，旧全局门控的前半评分改变。另在首行放一个 NaN，`fillna(mean(x), -999)` 会把全期门控固定关闭或开放，且既有随机 canary 可以通过。该反例证明算子语义和缺失值塌缩问题，不证明原真实账户发生了未来污染。原账户目标/订单核查归 O3，此处不重放账户、不写经济证伪结论。

## 操作员资格入口

现有 campaign JSON 中按冻结定义 digest 附加 `qualification_exclusions[digest] = {reason, evidence_ref}`，不新增表/账本。只能在 `phase=open` 且定义已存在时登记；相同重试幂等，冲突覆盖被拒绝。`Ledger.seal` 先剔除这些定义，随后完整沿用原冻结排名。所有原 trial status、feedback、receipt、counts 和 C5 保持；全部被排除则 `NO_FINALISTS`，phase 仍 open。

Root 验收后，用既有可信环境和中央 `audit-export` 的 **definition** 摘要逐项执行（不是 trial ID）；本阶段没有执行这些生产命令：

```powershell
python -m ops.blind_oracle.cli --campaign CAMPAIGN audit-export
python -m ops.blind_oracle.cli --campaign CAMPAIGN disqualify-definition DEFINITION_DIGEST --reason "Global reduction does not implement the declared per-date mechanism" --evidence-ref "reports/blind-oracle-r107-20261211/r107b-aer17-entry-exit/aggregate-diagnostic.json"
python -m ops.blind_oracle.cli --campaign CAMPAIGN audit-export
python -m ops.blind_oracle.cli --campaign CAMPAIGN seal-finalists
```

这不是 proposer MCP 工具，也不退款、清预算或人工按收益替换赢家。原接口仍只有五个工具，stdio 回归证明无法调用资格入口。

## 验证

已核活动 import 指向本工作树 `src/quant_research_blind_oracle/sandbox.py`，解释器为 `D:/miniconda3/envs/backtesting/python.exe`。每次离线测试显式移除继承的 `BT_ARCHIVE_ROOT`；临时目录和证据均在 D 盘。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path + ';' + (Get-Location).Path
Remove-Item Env:BT_ARCHIVE_ROOT -ErrorAction SilentlyContinue
& D:/miniconda3/envs/backtesting/python.exe -c "import quant_research_blind_oracle.sandbox as s; import os; print(s.__file__); assert 'BT_ARCHIVE_ROOT' not in os.environ"
& D:/miniconda3/envs/backtesting/python.exe -m pytest tests/engineering/blind_oracle/test_causal_qualification.py tests/engineering/blind_oracle/test_sandbox_and_budget.py tests/engineering/blind_oracle/test_anonymizer_and_canary.py tests/engineering/blind_oracle/test_feedback_quantization.py -q --basetemp D:/agent-data/tmp/r107-c3-targeted
& ./ops/verify_gate.ps1
git diff --check
```

- 定向测试：**66 passed，20.68s**。覆盖函数/方法及 V0/V1/V2 拒绝、旧反例、逐日前缀/未来尾部、列重排、行内缺失、原输入不变、广播及未受影响父评分 exact；两种冻结排名的排除、完整历史及 C5 保留、相同重试/冲突、未知 digest、空证据、封存后拒绝；MCP 公开 schema 和权限边界。
- 合成兼容对照：使用 `git show 3cc96679e:src/quant_research_blind_oracle/sandbox.py` 的原解释器，对仓库原 A 三个 finalists 代码和 B 提案日志中 11 个非全局聚合代码块，分别输入完整、预热 NaN、局部 NaN、有限未来尾部四种 64×11 固定随机面板。**14 个代码、56 格评分字节/原错误 exact**。仅比较信号/错误，不生成研究收益。原 sandbox SHA256 `d0b7fc9698da8206e100451011fcdd28f3b7381015e3dbfedfccb717c66c11fb`；输出 `D:/quant-engineering/blind-oracle-r107-20261211/c3/compatibility.json`，一次性复核命令 `python D:/agent-data/tmp/r107-c3-compatibility.py`。
- 完整离线 `ops/verify_gate.ps1`：**PASS（docs, python），98.68s；197 passed、11 skipped、2 warnings**。11 项有条件在线 fixture 跳过；两条 warning 来自既有 cash-gate 全缺失诊断的 NumPy 归约，不在此次改动路径。完整日志为 `D:/quant-engineering/blind-oracle-r107-20261211/c3/verify-gate.log`。`git diff --check` 通过。

## 修改文件

运行代码：[sandbox.py](../../../src/quant_research_blind_oracle/sandbox.py)、[oracle.py](../../../src/quant_research_blind_oracle/oracle.py)、[ledger.py](../../../src/quant_research_blind_oracle/ledger.py)、[cli.py](../../../ops/blind_oracle/cli.py)。测试：[test_causal_qualification.py](../../../tests/engineering/blind_oracle/test_causal_qualification.py)、[test_feedback_quantization.py](../../../tests/engineering/blind_oracle/test_feedback_quantization.py)。文档：[操作说明](../../../ops/blind_oracle/README.md)和本报告。未修改其他代理所有的 `market.py/schema.py` 或账户审阅文件。

## Root 集成验收

Root逐项检查准入/历史执行路径、现有中央状态的附加资格记录、冻结排序及stdio暴露边界；8文件逐字复制到主树。主树定向测试66 passed（17.66秒），使用主树src并移除BT_ARCHIVE_ROOT，无新账户计算。提交钩子另执行完整适用门禁；实际登记B路排除与V3结果另记，未以本工程测试代替金融验收。

主树完整门禁197 passed / 11 skipped / 2条既有全缺失诊断warning（54.56秒），提交 `ba615b5e6`；新算子及分档解释同步进入skill提案模板与CHANGELOG。随后Root通过操作员CLI将B三条既定定义摘要及NAS反例引用登记到中央，核所有原trial逐字相同、counts不变，再按原排序封存三名。[实际封存记录](../r107b-aer17-entry-exit/root-seal.json)及NAS回读已完成；Root没有计算新账户，B的V3由原账户验收执行者顺序运行。该修复已实施，网站接入仍在同一C3工作树继续，不提前清理活动工作树。
