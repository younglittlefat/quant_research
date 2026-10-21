# 当前三任务形状的真实 A/B：2026-10-21

本次完成真实原生 AER242-01/2024 的三任务计算 A/B。结论仅限这组固定输入：B 三对都更快，配对倍率中位 1.9035435769。尚未生产采用，不代表整格或 PUBLIC 提速。原十四任务的 2.40775 倍结果不与本次不同任务形状直接相除。

| 对次与次序 | A：逐任务新进程，秒 | B：三 worker 并行，秒 | A/B |
| --- | ---: | ---: | ---: |
| 0，AB | 21.5379593 | 11.4120186 | 1.8873049594 |
| 1，BA | 21.1312195 | 11.0921109 | 1.9050674566 |
| 2，AB | 21.8741549 | 11.4912814 | 1.9035435769 |

预先固定三对均 B 更快且配对中位至少 1.10，实际通过。A、B 各自耗时中位为 21.5379593、11.4120186 秒。只有三对，不套用原十四任务试验的置信区间。

每臂三个原方向任务，九个完整 NI 对应六个候选/控制新算账户槽、三个原真 Base 读回槽。六臂合计18 jobs、54账户槽，其中36新算槽、18 Base读回槽；仍仅九种NI、三个不同真Base，不称54个独立策略或新研究账户。Base重算0。

每臂63张原表，六臂378表槽逐文件 SHA/字节与原七表一致；各原 NI、原审计、manifest、所有父回调均通过。独立 Agent 另核所有原件、worker输出、时钟和生产状态；Root再完整typed核121224节点/98952叶、54套身份与审计/manifest身份及378个物理表槽，差异0。

A的三臂内 worker 时钟重叠对数均0，B均3，支持实际顺序/并发。worker结果未记录child PID，不能据此声称取得子PID清单或跨任务PID复用；本次B每批只有三个任务。

完整工程 helper 墙钟106.4234630秒，Root启动至退出169.3531967秒，后者包含Root输入等待。Root CPU13.609375秒不包含worker CPU；人工耗时NULL，不扣等待、不据此构造整格倍率。

## 输入适配与原 STOP

attempt02 的 v8 在缺少顶层 environment 的原十键请求处于 Pool 前 STOP，旧错误/时钟/生产状态快照保留。原正式入口在准备时补环境，环境权威在原技术183/184七步owner的完整identity原件。

v9实际通过完整技术请求、运行时和环境检查后，在三条模块物理路径不同处再次零Pool STOP。诊断保留双方完整回执：旧coverage D路径与当前Main/NAS路径不同，模块名、顺序和SHA相同；六个物理文件的字节数/SHA核同。没有把不同回执冒称全文相等。

v10只接受Root事先冻结的三条精确物理路径映射，同时要求完整原回执等于原Pure、完整实际回执等于冻结实际值、所有其他字段和原shared-runtime技术续接匹配。任意其他路径、模块、SHA、字段或权限变化仍STOP。原账/旧文件/原Source均不改。

正式A/B前，另owner的零Pool预检实际7.3839127秒通过九个原NI、三jobs/九情景及原三个真Base的21个物理表；Root32101个typed节点/27072叶0差，Agent还核三job共222个原输入引用。预检不计A/B样本。

## 生产边界与剩余工作

六组生产性能Gate共18个状态/事件/完成文件及Main五个源码pin，前后独立核原字节不变。工程normal样本0，不重置、填补或替代生产首五、失败、恢复和baseline。原Source184/seq3006及原金融账保持；本次Source/Pure/M/N/PUBLIC业务调用0。

原PUBLIC收尾随后另owner读取AER24303既有M/N，在采用行缺role_account_ids处于原helper写入/性能reserve之前STOP。PUBLIC仍0。Root派生v2只从原spec补12角色到9账户ID映射，旧经济内容、M/N、旧采用及146归档保持；新v2仍须原build_review有限构建、新归档和原活门后才能绑定。此结构修复不算金融失败、完整N或新增格。

新增资金仍暂缓。当前三任务计算正确性与耗时已验证，但之前观察到的76.16分钟完整闭合耗时尚不能宣称修复。继续补齐已有结果和外层流程的实际验证，不将工程倍率外推到整格。

有限关联仍2100/3840，余1740（AER433/FIRE1243/趋势28/股票36/FSTA0），非全局fresh。股票whole dailyBase/18子集、趋势20/prelisting/Gap及资本/真Base/全控/周期/科学生产门保持。仅原生480定义，Backtesting/imported75继续延后。所有大状态、账表、日志与证明直接NAS，无D回退。

关键实测入口为NAS的Root-AER24201-real-threejob-AB-saved-Base-attempt03/result.json、Root-finite-correctness-and-speed-decision.json、Root-full-six-arm-typed-identity-audit-and-raw-table-adoption-v2.json及Agent-AER24201-attempt03-six-arm-independent-physical-proof-attempt01/proof.json；严格引用在同目录evidence.refs.json。

## AER24303 经济PUBLIC的行政修复时点

已保存的M/N、Agent独立六字段、Root完整typed采用未重算。原采用行少`role_account_ids`时，第一次PUBLIC上下文在reserve/API前STOP。Root v2只加原spec的12角色→9真实账户ID；原`build_review`/`verify_review`有限纯构建与19件NAS归档完成，Agent逐原路径、编号与CAS核同，Root本人采用。纯构建owner外钟274.9526645秒含等待，归档局部1.7942538秒；它不计PUBLIC完成或正常性能样本。

第二次PUBLIC owner76044的原hour/session和CP已通过，但Root CP的`observed_UTC`来自PowerShell通用`ToString('o')`，含七位小数；当前Python3.10原`datetime.fromisoformat`在原PUBLIC API前拒绝该输入，`PUBLIC_API_started=false`、无新钱。owner外钟230.1024765秒，保存PUBLIC阶段61.8881174秒，其中Root等待61.7341303秒；原Source184/seq3006、比较1377、交付3620均未增加。这是输入格式错误，不是经济复盘失败，也不把失败或时钟抹去。

Root新增的`Root_protocol_utc.ps1`仅为未来鲜CP的`observed_UTC`产生六位UTC格式，不改CIM进程出生时间格式、原解析器或600秒时效。独立owner39884对旧七位作阴性、六位作阳性并按原表达式核0/600秒及越界；有限样本0.0035004997625947秒、driver1.2167646秒，Gate三文件前后原字节同。该样本只证明metadata格式修复，不代表完整PUBLIC耗时或生产基准。Root本人阅读Agent独立证明后，owner83932仅调用原`PerformanceGate.recover`同`cefb5f6fb8f046c98249e3bb912c67a6` block、同`35f3`入口与acceptance一次；helper1.7070098秒、Gate局部0.2552805秒、launcher外38.2978823秒。Gate旧事件/index前缀保留，失败3、正常成功1、恢复2→3、基准NULL及原584.556532099843秒`baseline_pending`不变。恢复只开放bounded pilot，没有追加正常样本或再做PUBLIC。

本节成文时52504后续原PUBLIC尚在鲜owner流程，结果未知；不预写成功、收益或全流程提速。研究有限关联仍2100/3840，余1740；三任务AB中位1.903543577只限工程计算，未生产采用且normal0。新资金仍暂缓。严格原件引用见`evidence.refs.json`新增尾段。
### 52504 原guard31再次STOP（更新前节“结果未知”）

原PUBLIC owner52504在原hour/session检查通过后，helper第313行原guard31发现三个新出现、尚未由Root检查的其他项目mxd进程（6756/30656/15112）；原30秒退出等待未使其获得授权，遂在CP上下文、输出目录、性能register/reserve和PUBLIC API前STOP。完整owner外钟191.99736430030316秒、CPU33.65625秒，04:08:52.998973Z exit1。原日志与外钟留存。M/N/Source和新资金0，未增加金融失败、正常PUBLIC或Gate样本。前节所说“52504结果未知”保留为当时事实；当前确认该STOP，本格仍无成功PUBLIC、总关联仍2100/3840。Root后续必须另owner鲜读CIM/父进程并签只适用当次的receipt，不热换旧receipt或预授未来进程。