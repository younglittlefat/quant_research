# Rust 回测迁移：代表策略与签名参考

四条线从冻结定义到普通客户端验签的运行、R85 八周期读回、逐表对照及墙钟数据见[工程验收实测](r85-wall.md)。全项目历史性能与修复问题的覆盖范围、原提交和新增测试见[独立审查与落实清单](project-history-test-audit.md)。

2026-12-05。本文记录代表样本和签名参考，不是 Rust 迁移验收报告。先前六条研究线各选 10 个不同策略；用户随后确定一期只实施趋势、FIRE、AER 和红利四条线，共 40 个选中策略。FSTA 和 EMN 的 20 个选中策略留作二期资料，不再安排一期迁移或对照。周期、情景、账户角色和同一作业中的多个账户不单独计为策略。样本用于覆盖不同输入和账户行为，不能替代一期实际 runner 和市场的功能清单。

60 项均有工程环境签名参考，涉及 59 个不同服务作业：DSS01 与 DSS04 是同一作业的两个候选角色。其中六项 EMN 依原准入计划在原工程服务补签；这些参考尚未完成 Rust 对照。

新接口的独立验收已从原签提取 R85 八周期的候选与对手、FIRE 强制卖出及提款、AER 零成交买卖和红利 FIFO 延迟扣税。参考运行、具体事件及客户端逐账对照命令见[四条研究线的逐账验收样本](four-lane-acceptance.md)。

参考材料包括[候补复测和逐格限制](../salvage-reserves-20261129/README.md)、[历史原费率对账](../live-execution-cost-20261204/original-cost-control.md)、[AER 原费率对账](../live-execution-cost-20261204/original-baseline-aer.md)、[FSTA 原费率对账](../live-execution-cost-20261204/original-baseline-fsta.md)和[分红核心与卫星验收](../dividend-core-satellite-20261201/README.md)。

## 趋势与红利螺旋候选的通用订单迁移清单

2026-12-05 按实际派发过的正式候选逐 ID 统计，两条线合计 **234 个**。以下数量是需要覆盖的策略数。实际迁移验收按冻结定义生成的原始委托、Rust 签名账和同版本参考逐项登记。旧服务的成本复测和专用内核的代表账可用作对照。

| 研究段 | 候选范围 | 策略数 | 原始研究入口 |
| --- | --- | ---: | --- |
| 趋势 R63–75 | 每轮 `TS轮号-01…05` | 65 | [第一阶段](../../docs/research-framework/trend-spiral-improvement-20261202.md) |
| 趋势 R76–82 | 每轮 01–05 | 35 | [进攻阶段](../../docs/research-framework/trend-offensive-spiral-20261203.md) |
| 趋势 R83–85 | R83、R84 各 01–05，R85 为 01–09 | 19 | [回撤改善阶段](../../docs/research-framework/trend-offensive-drawdown-spiral.md) |
| 红利 A–D | DSS、DSB、DSC、DSD 各 01–05 | 20 | [寻找主动基准](../dividend-advantage-search-20261201/README.md) |
| 红利 F–R、T、U、V | DSF 到 DSR，以及 DST、DSU、DSV，各 01–05 | 80 | [挑战固定六槽](../dividend-active-challenger-20261201/README.md) |
| 红利 X、Y、Z | DSX、DSY、DSZ 各 01–05 | 15 | [挑战 DSV03](../dividend-frontier-20261202/README.md) |

趋势核对 [23 轮逐轮索引](../live-execution-cost-20261204/README.md)对应的 NAS 冻结清单及 184 份对账件。每轮八个周期的候选 ID 集合一致，按冻结定义、周期、任务和原运行匹配。119 个候选各有八周期、三情景，共 2,856 个候选账户格。被动参照、真实 Base 和控制作为配套角色随原计划核对。

红利从[31 个已签作业的对账表](../live-execution-cost-20261204/dividend-original-cost.md)逐件核对候选角色或具名试验。表中 135 条候选记录，M、N 的来源修订各重签五个，去重得 125 个。主动搜寻开始前的首轮 DIV01–05、双 ETF 的 DCS01–05 共 10 个，单列为前序参考。实际三阶段搜寻为 115 个，各含八周期、四情景，共 3,680 个候选账户格；部分格依原合同受公司行动等证据限制。E、W 和 AA 仅有条件计划或草稿。DSV03 等候选后来担任基准，策略数只计一次，基准、固定六槽及去机制控制的账户仍须核对。

## FIRE66 通用订单工程验证

`FIRE66-01` 的 `continuous` 候选普通账户以旧工程签名运行 `32390ff559b5435d9945d24ebc57853f` 为参考。提取原始形成时委托和目标后，通过隔离 Rust 工程安装的普通客户端提交；新运行 `ba205c73ab38431d93ff3be290356680` 经独立核账、归档、签发，旧客户端及 Rust 均验签通过。签名包 SHA-256 `a1a49fd8ae71ca1b4b7c51d096b10c06188ee814c72784decd1910f08c848e9a`，服务构建 `4c6c2b702f218ea1404430687a65bfe2d5be086e6eb790a2096e26366371cb64`，工程证明 SHA-256 `7afbfb003a71905cd8aea0b6ebf1f4a141ea00d5b53a6210b58f4cb18b0ed472`，提交至验签墙钟 30.44 秒。

579 笔非零原始委托、578 笔成交，以及 1,636 日的资金和净值、19,807 行持仓、294 条公司行动和 138 条税务账按共同字段与旧签逐项一致；签发账表的摘要及字节数与已对照账表相同。独立审核通过 188,308 项检查。原始零值和空值请求未作为标准委托输入；旧目标权重与订单标识的输出格式不完全相同。对照证明 SHA-256 `8e5e98c4eac9eb24be314b7807ed9f458a42ab6173ca974e5754dce9ca6e1cd1`。旧签原始目标、决策委托、输入和构建均已归档回读；策略信号并未重新生成，行情来源及正式采用资格未获认证，审核和签发仍共用一个 Windows 安全身份。

首次只读对照发现 16 个成交记录的 `adv20_cny` 浮点末位差异，失败证明 `75920c05aa27eb223737729d9f7ed1edc04a7700cc8590ac50c40843750b9be1` 已归档。启用 JSON 浮点精确往返解析并使对照走与服务相同的解码路径后，上述比较通过；原结果和修正均保留。此处只计 40 个选中策略中一个候选账户，其他账户和策略仍待通用入口对照。

## FIRE 四个通用订单工程验证

以下各取一个 `continuous` 候选普通账户，使用原签形成目标和原始非零决策委托，分两批经普通客户端提交、独立核账、归档签发；旧客户端与 Rust 双方验签通过。旧签与新签的资金、每日净值、持仓、公司行动、税务、非零委托及实际成交价的共同字段逐项一致。零值和空值请求没有作为标准订单输入，原目标权重与订单标识的输出格式不完全相同。

| 策略 | Rust 工程运行 | 非零委托 | 成交 | 持仓行 | 对照证明 SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| `FIRE54-01` | `984d0954d577451f840d3514da121c1e` | 440 | 430 | 19,685 | `032de54cd942a79c44f2a7de5ed07e31f1d50cfcfd99476abedcc1b8ce3b2e97` |
| `FIRE65-02` | `984d0954d577451f840d3514da121c1e` | 398 | 372 | 19,654 | `52d1f39d27924c36d0d2c7d6435f2244c08853c59724105c794aa07aae238f10` |
| `FIRE69-03` | `5b9edbd34bf34dc8969dca0813d02135` | 542 | 540 | 19,776 | `0d903ffc727702aec458252870c269e67ee8b9e056d8350222623dc0bc9118cc` |
| `FIRE70-05` | `5b9edbd34bf34dc8969dca0813d02135` | 534 | 526 | 19,881 | `4cb927dac33948a31121e76156da79762de44b53f1254798e1d6ae1446a71aa0` |

两批签名包分别为 `7aa51cdfb88054808fd37f5c4326c83c2a275aeb1cbc910afa8865726e84cd6e` 和 `8dad0cc54b4ca7bcf63ee749b63d0fbe088ce7b6a200ba7ea8e2aea84736e1c9`。工程汇总证明 `2c9b579debf746320b5fad28699fd25c2f24b75e9cfe5e0721b3df4caa66339b`，两批提交至验签及逐表比较合计墙钟 70.07 秒。输入准备证明 `1a1d07211103170b87c2f46bc70d12d668df92017846dae67300e5c151319981`；冻结行情、目标、原始订单及构建已在隔离工程归档读回。这些账户没有重新生成策略信号，行情来源及正式采用资格未获认证，审核和签发仍共用一个 Windows 安全身份。

## AER235 通用订单工程验证

`AER235-02` 的 `continuous` 候选普通账户以中央当前旧签运行 `3fbd46a346ef4e8abbb1a2f4b9e6b39c` 为参考。原始请求列提供 248 笔委托，其中 73 笔未成交；未使用成交数量代替订单意图。新工程运行 `1cac01d5d69a4612b3294116cabe276a` 使用普通客户端、独立审核与签发，旧客户端和 Rust 均验签通过，且 `verify --tables` 已读取账表。

1,636 日净值、248 条委托、1,757 行持仓、238 行公司行动和 73 条分红权益与旧签的共同字段逐项一致。独立审核完成 26,673 项账户检查和 622 项来源字段检查。对照证明 SHA-256 `bd9beb909590e7ecff7e0e43770ce3910a7fa7b3b19ae5a740214e362f2a34e1`，签名包 `4552da2e9432ec3a77e0d3f83bf86fb8d51dea1cd164271456cd8efb61eca5de`，工程证明 `19a5489d1b9d330e157352f7b092a5bbce69f68dad003ab15de77ec6a8b611e3`，构建 `87b83570e008dd2a3b0862b5a6069653ba1fa88f775c925351a5df763e03b2d9`，墙钟 21.62 秒。原签、冻结输入、源码和证明已归档并读回。历史目标和原始订单作为输入，签名不认证策略形成、行情来源或正式采用资格；审核和签发仍共用一个 Windows 安全身份。

## 只读验证与适用边界

对 53 个已有作业，本次从各自 MySQL 队列读取作业并核对记录摘要，按签发时的构建、密钥及计划摘要寻找原安装或归档发行包，使用现有 `verify_attestation` 检查签名、完整角色矩阵、归档清单及每个成员的登记、字节数与 SHA-256，53 个作业均通过。该操作不经过可能记录首次披露的结果接口，也不重放账户。DCS01–05 的专用实例已撤下，使用归档发行包 `//FNOS/backtesting_archive/quant_research/tests/dividend-study-20261201/release-evidence/baf8d0c0a.zip`、旧工程数据库和归档完成验证；发行包 SHA-256 为 `779ea12551334ab00e67fee5b0c0ec24a19ff405958741846cf189c22cb4467a`。

表中的签名运行是**可验证的工程参考**。本轮已逐项检查其与中央当前交付的关联：九项已换成中央当前签名，其余已关联项及未能确认项见文末。仍需按精确比较编号、股票池、真实 Base 和逐格限制判断适用性，不能仅凭旧报告或安装目录把回执当成当前历史结果。正式冻结对照前应再次读取中央 `result_ref`；原始 SHA 继续用于恢复冻结合同和审计。

表中“签发来源”是签发该参考的旧安装或归档发行包，并不表示该安装当前在运行。本机安装名称位于 `%LOCALAPPDATA%/QuantResearch/BacktestEngineering/releases/`；不同实例、构建和信任锚不得混用。普通客户端提交前应使用活动实例查询其当前登记计划。`trial:` 前缀标明这里列的是服务试验 ID，尚未据此断言中央比较 ID；搜索批列出其逐候选的交付编号。六项新增 EMN 参考的来源 catalog 摘要和中央引用保存在下方补签证据中。`cash_start_YYYY` 为该年独立空仓起账，`continuous` 为连续账户。分红搜索批的年度标签为 `2020`–`2026`，DCS 批的年度标签为 `cash_start_2020`–`cash_start_2026`，两者原样保留。

## 六条 lane 的参考矩阵

选样跨趋势信号、债金和风格轮动、财务及现金流、金融股权重、ETF 分红与股票分红。AER255 的五项分别使用 `model_participation`、`trend_participation`、`style_leadership`、`weak_market_recovery`、`core_relative_risk`，属于不同冻结定义，但共用部署 Base 和载体；TREND60/61 的五项共用七只 ETF 的行情，R5 与 R8 同属风险预算家族。EMN 的多个 E53 候选共用账户载体，但比较不同财务信息。DCS 的五项共用两只 ETF，却使用不同卫星选择或防守规则；同时加入股票分红搜索补充账户差异。这些共同部分仍需通过其他 runner 和市场样本补充。

### Trend (`trend_following`)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `T43-CROSSASSET` | `campaign:14b86fde133621ee3e33ba901d9858a2b6da5c17866f4053116aa3904e126e59:T43-CROSSASSET` | `cash_start_2024` | `engineering` / `5d400e279a8b4459a2fd2405587f591c` | `8f85151a4fccaa445e7212166465747869c25fa5a6e694a2041ef39108fc0084` | `t43-salvage-02` |
| `T45-BOND-INCLUSIVE` | `campaign:609b5250269bb2670b0d131278a95f5899627250a31f1e966f804ec08f255bf1:T45-BOND-INCLUSIVE` | `cash_start_2024` | `engineering` / `49b360e7e6fa414886292b00c07d1914` | `59d5a88e243a43137fefb8c34c963aadd7c44564318ecf3eb51205b3cd57fe6c` | `census-03` |
| `TREND62-CONSENSUS-TRANSFER` | `campaign:bf4cdad3410e548c8fbb550bf773856a899172c0666632ce63db7eb9cc6b7c03:TREND62-CONSENSUS-TRANSFER` | `continuous` | `engineering` / `e9ba3ae94bfb468aad05a0d645e9daf7` | `363a47576e96083ec47a9c3fdc412b8d1e1ba50ac972cfca9f7f7b59ffa8973e` | `live-cost-trend-native-recovered-20261204-a46dcd1` |
| `TREND-R5-DOWNSIDE-BUDGET` | `campaign:3527ec45eaf507318c7d7e9c9f7efbdde6cd09d143478ddafdbe4c184ad8fdb7:TREND-R5-DOWNSIDE-BUDGET` | `continuous` | `engineering` / `16546c75ebd340158781ff1abec24fdb` | `88660ac486a18d454cc6f61dbd46ef34e96117bb97565f14d0b4fca4b116913e` | `reserves-04` |
| `TREND-R8-TAIL-BUDGET` | `campaign:885625aa2052c7e9114f6a9831413900e203183226879ee454a96a838fd66f5a:TREND-R8-TAIL-BUDGET` | `continuous` | `engineering` / `c36719a09c49400c96aea1defaac8ccf` | `1187bc938bade99b9d1fc99f757cad9483ef025a4b2fded3b9bb76814443d468` | `reserves-04` |
| `TREND60-LOW-CORRELATION` | `campaign:f17f762211f4cbd717de0195b23a8e532972b6943feb6b65175dbf318f60a472:TREND60-LOW-CORRELATION` | `cash_start_2021` | `engineering` / `ad087b3407aa4fb3976cc27450a00b01` | `dd7ef47b5abc7459ce695d27c76a3733071e11f74d976715e4e8cbcfa9af31bf` | `reserves-04` |
| `TREND60-PATH-EFFICIENCY` | `campaign:4f14de5793c8aab470176124c44720579e1576a90c2f5066118b02c8fc65db94:TREND60-PATH-EFFICIENCY` | `cash_start_2021` | `engineering` / `2a6138476dd84b458c1951cf1c0866aa` | `e33b8d7900009a8b4e3bcd6cd345e40e6d28f32f893f31e12de2c8ab4c45c91b` | `reserves-04` |
| `TREND61-CLOSE-VWAP` | `campaign:32602b1c43049ea1b29c6e67f330d8f0d734a19f65d236f480d8c998a1aab4b7:TREND61-CLOSE-VWAP` | `cash_start_2021` | `engineering` / `e6da2aa451964657b054984e4c27ffa4` | `e57ceb02e05db6ae8c32c691f9f34581a9af67fb50c57853304d61a44959b9ea` | `reserves-04` |
| `TREND61-LIQUIDITY-RECOVERY` | `campaign:4aee116f0ee356d02878f5d3038561195dc506d27a181482b9385ed3f595f744:TREND61-LIQUIDITY-RECOVERY` | `cash_start_2021` | `engineering` / `b6dd9ec945174fadb4071aa75f6adc6a` | `0e0131ba1df937577c996e171c08c515f5b1702e574d1a12c5f01a373aa50dd8` | `reserves-04` |
| `TREND61-PATH-JACKKNIFE` | `campaign:9865909ca89a29267b526ba233b115f5550b5df4af37f52936c6082ffd5c937d:TREND61-PATH-JACKKNIFE` | `cash_start_2021` | `engineering` / `a2cbeee5dc354eb3b8a211cb160506c9` | `9bd09056121bc760ebbddb2e100c2c2720ca3670024022236ad00eae0cfaeb85` | `reserves-04` |

### AER (`adaptive_etf_rotation`)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `AER232-04` | `campaign:2dc44d29ae5571ce35185c58054ee90862ac7004489e59dfa88c7951b71cfec1:AER232-04` | `continuous` | `engineering` / `a0384849ffe74782b3a2b2b35be60c34` | `a23e49cae9a3c25276fd65750d214fc8f24e787310df48311588ccfa4aacfc28` | `census-07` |
| `AER234-05` | `campaign:f22b264ee4a12f0fa18f7a4a6f441d6863f39aa68f3935db4f164068feef5863:AER234-05` | `continuous` | `engineering` / `1b3b3ab126084523b4b1fb2de1693432` | `9b6c2c252c710b53a3b37feeeaac2377fc560a48422a3a27b676703e40137732` | `census-02` |
| `AER235-02` | `campaign:3a39f8c037220281bcd8345cf82767303204e9facb02a528d977796d2de090d5:AER235-02` | `continuous` | `engineering` / `3fbd46a346ef4e8abbb1a2f4b9e6b39c` | `79b813827b694d71be87561bd58814b4824558be467659f1ca169e76b7ce5797` | `census-07` |
| `AER253-04` | `campaign:a30d6d9a66ff6862f0341895ac7988630c32d1bbb9932dfcf02325844525fd5a:AER253-04` | `continuous` | `engineering` / `d08b7eef535d4ec5ae1f719b167e0cab` | `03f7dc3d047c976650647e92f29e7cf8a17cac4719e50261f9ba7fd856e92f25` | `reserves-03` |
| `AER255-01` | `campaign:f9a298809842ba678185d9daf3dd9d73d2b6a1860ec02b63086b79cf81d48b50:AER255-01` | `continuous` | `engineering` / `25cbe54ef2db4d30884f1f04f2807bca` | `efbd88756360a53a91390dba8bcab24e6bc7ff1bb28e404417dfeb37fbc3e02a` | `census-03` |
| `AER255-02` | `campaign:5a33ec5f21400774baba62a069fb5f57a05d13dc31c5f1acd9abe68d45bbec3b:AER255-02` | `cash_start_2021` | `engineering` / `f70ae7ad61d34f7a89b71387586039ce` | `58a4cc840dacf2d1b3dd80ee33c8c45211155c0aeed51689ffd940f1a315f13f` | `live-cost-historical-originals-20261204-a46dcd1` |
| `AER255-03` | `campaign:7f4aeaa866cc2ba9a7a5f84947ea1146470028d7296b3dc94e498958faa611d5:AER255-03` | `cash_start_2021` | `engineering` / `773c4400cf074fd585f730a7813cd6cc` | `619963dcba4e4f8ddee3cfa87afbea43b39371ea2213f9bc4704ec3ef0190a2d` | `live-cost-historical-originals-20261204-a46dcd1` |
| `AER255-04` | `campaign:103e58a70860525d1abf6d0adf9310b14b87300bc84fbd4b00815b1363f43db3:AER255-04` | `cash_start_2026` | `engineering` / `0c5eed57991a4ad28587477e23fa1fde` | `9ea0c15360a5c5a2eaa0fd5a4952ed965fea74e91887dbbe0d0afe96a5d93b68` | `live-cost-historical-originals-20261204-a46dcd1` |
| `AER255-05` | `campaign:5e16f3b9ff1ff5c7acbe4713408198977954f40b1fff3ee01d8813069fc51358:AER255-05` | `cash_start_2023` | `engineering` / `f0a221449061499385abf0c7bb516cdc` | `73b8593b2058a21e04305741d4556b247b09142fa7b49b1c31f050c8b4252bc2` | `live-cost-historical-originals-20261204-a46dcd1` |
| `I77-D01` | `campaign:71fedbce023b8824b2f07f2075a13e0f5a338c5f2a62bf1d26ae5cdef4748ee2:I77-D01` | `cash_start_2025` | `engineering` / `7ff53f5d9cd34bc0be6babeefa3a4cdf` | `b70ef6d237e5aa07f0dd2b36c63a02c2ab97afa7feb57f4f5fedde5baaf3e309` | `live-cost-historical-originals-20261204-a46dcd1` |

### FIRE (`bank_fire_cashflow`)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `FIRE-R6-03` | `campaign:d5c108b454cf71e521823e661efb5203e888fff3869694e10030b19f1a2483d2:FIRE-R6-03` | `continuous` | `engineering` / `0d44f1f2cd654f80b53118ca76275bb4` | `8abb9171a0e6df774974420d64614865b0d6d69db54dc2a35a6bbc46d299292a` | `fire-reserves-03` |
| `FIRE-R8-01` | `campaign:341fad0fca85e1a0b856432a7b977697b876b19a27fc63e205aa8cba864cb1db:FIRE-R8-01` | `continuous` | `engineering` / `63f029c320a74fbd8e6628bbf9dec319` | `0a8596db0682fdeb61054e5afe5b1ea0600a824900e1a794f5918200ee7990d8` | `fire-reserves-03` |
| `FIRE44-01` | `campaign:c7c3ab404cbcf5dc98e1041b39dc49b25188040094f72c06c09e3f892edbae1c:FIRE44-01` | `continuous` | `engineering` / `71c9ccd42d8448cd88d8d09ed75d462f` | `3a6fb94141d87f261c2b465e7ef088ab08b4edaab4311db2c13940b16218a648` | `fire-reserves-03` |
| `FIRE49-02` | `campaign:15be254ef06f401acc9bda1500387a2d92a11f8efba5bf9c1cf1c9beefda6a85:FIRE49-02` | `continuous` | `engineering` / `8a919c99c22c4a85b33f470f61b2e15a` | `a5094150fe0ebb6a1cc041bc29a1f46a9552c2617bf73a30c6010d72b340c747` | `fire-reserves-01` |
| `FIRE54-01` | `campaign:f7e7b53b2428df464ffee1ea67eb16285beb27da6ada4ef06f0bdb222246bb9d:FIRE54-01` | `continuous` | `engineering` / `00ca689a96854640b75c3538394a9d66` | `31fb7348beca919ec26f9d620ab44b5daad6e47e08bb7a147aab55b4a09ce235` | `fire-reserves-03` |
| `FIRE65-02` | `campaign:01e053bb3a656609d0e806e7ba3a6f2f5e842abb64b4d20b817043176474080a:FIRE65-02` | `continuous` | `engineering` / `f31ff03c398d4ae99685be0d4f143fe5` | `7ca6f2091b27d56627b46b51421ec3d08b774cba8c66969be06d8f7dde64bdb4` | `fire-reserves-06` |
| `FIRE66-01` | `campaign:ab2cb5ea6ac7adedec14385b7f3163d4986520e6d21927dfac0551188d817172:FIRE66-01` | `continuous` | `engineering` / `32390ff559b5435d9945d24ebc57853f` | `c04d6dcdb8319b28c4e24765b6f5acbdb95389ab604f9c67fa3fe86b54e29dc8` | `fire-reserves-06` |
| `FIRE69-03` | `campaign:3b879f9140e6a5f76b7408a285fe57449d42e0a5b6e1325f8bd59490af0e8f6e:FIRE69-03` | `continuous` | `engineering` / `63c630970643469780ab5bc01e073150` | `5c5ded7d46369961c4c94eeb67a26756e5d6285b16a73c3f000faaaa4bcfd0a1` | `fire-reserves-07` |
| `FIRE70-05` | `campaign:fbef6b5fca47c3e7d924828064a1a6a61d1c425babc39eb3992d0da6c84b031f:FIRE70-05` | `continuous` | `engineering` / `4f3f0836b9764c8594000cb311e782f4` | `4ba7013abe6c492d30dcfe8156dd4a714f9284b5a443ebe3c7c9ac8ef038a000` | `fire-reserves-07` |
| `FIRE73-05` | `trial:research-fire-reserves-salvage-20261129:FIRE73-05:continuous` | `continuous` | `engineering` / `bb911ff0aaba40f0957c7b6774982096` | `2afb1ab010edd8c9b09b367947a30ef33b84d75c618688f1c673e7eea8ff810a` | `fire-reserves-07` |

### FSTA (`financial_sector_tactical_allocation`，二期暂缓)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `FSTA02-01` | `campaign:9e53557739b0f8582abfa7d7ba100ac76c6836eb4b59ec4b9322bff4379a08ab:FSTA02-01` | `continuous` | `engineering` / `409c5aa48dc845b38bf61f2ba20bc1f0` | `83d2f0e6252d8721f51aa48c2c4bccee53c70b3c0ccf635ab4eb6d1a28bdcae8` | `census-03` |
| `FSTA02-15` | `campaign:7949ebc92ed16722b18d26889fd6e09c7c92b450ba060af03f6f307452554560:FSTA02-15` | `continuous` | `engineering` / `23ccc678b5e94674862db2ab5e19ff0a` | `0059ad02543f05587c2e51cf2f908d3f7bc4a2b4c5a8be2bbaadcf7d968fb695` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA05-03` | `campaign:c7d24d3b45053fb9f264cae230fcf923243d32764e72d43fd7fa79ecaa8d081e:FSTA05-03` | `cash_start_2023` | `engineering` / `3de0cc1d052b4911904c043276a45f0f` | `a8a6cce3786fbad77fc337e5578343d5f9364b18c53e37c0fdd2c7891fa7467f` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA05-05` | `campaign:3bc310a3fa66578bac32fee8d28ff913c3980e436c07f7342e81bfcdb098d920:FSTA05-05` | `cash_start_2021` | `engineering` / `7fea4e0150be4cfc97f87c0926be7501` | `377309e18570a274bbf886b83fc43d1d7da75b4f0635b789fd2e73f1471d7605` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA08-01` | `campaign:e110b92250b809013f375a2fc629b2e6c5dbe1ed2bf41562b6a83f4075544d67:FSTA08-01` | `cash_start_2026` | `engineering` / `979f5ab91677447a971b3df208969855` | `06e484ab5ac3c90923fd78586d1475178134f8b30ffc60f4c08a6f5f38ca4197` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA09-03` | `campaign:b6495a381d880e8dedb09cbf4f24a982067a002f259a1a9953fdeb642bb3159a:FSTA09-03` | `continuous` | `engineering` / `f798e5c1624b497d8afd3149f176e6bc` | `cfd833767dd95728dc5392b4b7ab42466eae988728ce8e88594f95104679a589` | `reserves-02` |
| `FSTA09-04` | `campaign:ed309baf8358901d786560ea76319f24cf2b1b0ea98e2ea1387b0d4f7d8caae3:FSTA09-04` | `cash_start_2025` | `engineering` / `eb78eff409f748539e21cf25be416d58` | `1ac3d53dca0045b52f48278a7898f03fbc3d13381032f4a252a2b4381cf9e3ef` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA10-01` | `campaign:df3a81ed794023a7f0de79a9bae6a18a3a70d448aba68c1173463d1533417b8b:FSTA10-01` | `cash_start_2020` | `engineering` / `8f2a8e3426c54816a3271acffc9ae84b` | `06e7f6b9e2991c189301f5af489bd10affa8affbf1ac2c7fedad554b97400fd3` | `census-03` |
| `FSTA11-02` | `campaign:16d1df68e79c483d95bf9b3b7fe937e2de72b599071576cbbdc28e12a1dffcb7:FSTA11-02` | `cash_start_2024` | `engineering` / `3debb7e35e6a4030b66b5ac57277fac9` | `39a2bf30cb802fd0c00f52c4e0b133124a0d776991011b4f03c0236a250b2c7f` | `live-cost-historical-fsta-originals-20261204-f264e8d` |
| `FSTA11-03` | `campaign:52d42cfdbca20d3e2650744b6d5e900a341a8cb41cf2877159177ccaa329f92f:FSTA11-03` | `cash_start_2024` | `engineering` / `cecb3853ae414c8b807ffb4add04083d` | `44d2c39c9568ec83bea569a1fd7281778d9e6b170c162102a6d1f1628201bc88` | `live-cost-historical-fsta-originals-20261204-f264e8d` |

### Dividend (`a_share_dividend_income`)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `DCS01` | `trial:dividend-income-core-satellite-20261201:DCS01` | `cash_start_2020..2026 + continuous` | `engineering` / `e32630b85e074185bfedff5477efbef5` | `146c379db705a64653b456153bb168b89cc6c2582e1006b7a826974b7150055c` | `baf8d0c0a.zip` |
| `DCS02` | `trial:dividend-income-core-satellite-20261201:DCS02` | `cash_start_2020..2026 + continuous` | `engineering` / `1bdb688f414b4da6bb55dacbb8320b2a` | `98e2d2dee4a0db15f950871fae9409c778ad910e2716300ef864e0e72f5e8402` | `baf8d0c0a.zip` |
| `DCS03` | `trial:dividend-income-core-satellite-20261201:DCS03` | `cash_start_2020..2026 + continuous` | `engineering` / `1052eaabf7ff4d1b99b55e9347a2238b` | `77d5b85117c7ff0d52df46cd10842f49f844726db870054d5ab8097e7da2f318` | `baf8d0c0a.zip` |
| `DCS04` | `trial:dividend-income-core-satellite-20261201:DCS04` | `cash_start_2020..2026 + continuous` | `engineering` / `f8407a774efc4befb229265ff2e194fc` | `813a71053bfd6bb5d750843e3414a0d559ff7808992afa09d65aef0bbffac43c` | `baf8d0c0a.zip` |
| `DCS05` | `trial:dividend-income-core-satellite-20261201:DCS05` | `cash_start_2020..2026 + continuous` | `engineering` / `d52d9cc4d2b04900bbfa9e62d8d9e2f0` | `070cd9032f7c39f6bffa5b3451937d1804f08bfd39f9c9af7c819dc62609483a` | `baf8d0c0a.zip` |
| `DSS01` | `dividend-advantage-search-20261201-a-r1/DSS01/signed-historical` | `2020..2026 + continuous` | `engineering` / `3fefab811a3f4bf883c385a6e05db945` | `37d7fcfbf1cb095243fb2a75c598a0c34c2faddbdaa53f66ee3be325ae199c95` | `reserves-dividend-perf-7fab3c0a2` |
| `DSS04` | `dividend-advantage-search-20261201-a-r1/DSS04/signed-historical` | `2020..2026 + continuous` | `engineering` / `3fefab811a3f4bf883c385a6e05db945` | `37d7fcfbf1cb095243fb2a75c598a0c34c2faddbdaa53f66ee3be325ae199c95` | `reserves-dividend-perf-7fab3c0a2` |
| `DSB03` | `dividend-advantage-search-20261201-b-r1/DSB03/signed-historical` | `2020..2026 + continuous` | `engineering` / `2c329aaeb1b5489aa32dcccc9fe6e30c` | `3c1ce9af56e5a3b58ef510529021404776d199a5f07469b4da929e044e2563ef` | `reserves-dividend-perf-7fab3c0a2` |
| `DSC05` | `dividend-advantage-search-20261201-c-r1/DSC05/signed-historical` | `2020..2026 + continuous` | `engineering` / `67c898f7e5ec4d2288bd072cdeaf8d4f` | `bf39ea6bbd071945d7d63c6f8cda688f9da2cf60f95c1385e65bbc9f10010484` | `reserves-dividend-perf-7fab3c0a2` |
| `DSD01` | `dividend-advantage-search-20261201-d/DSD01/signed-historical` | `2020..2026 + continuous` | `engineering` / `8032ab92f71c4f88b2a558fe83ab1baa` | `3a7328c6a08d9d1032172891385a9fcd904f049bb2544be3d44e3f249d73dd99` | `reserves-dividend-perf-b23db5619` |

### EMN (`equity_market_neutral`，二期暂缓)

| 策略 | 比较或试验 ID | 周期 | 签发环境 / 运行 ID | 签名产物 SHA-256 | 签发来源 |
| --- | --- | --- | --- | --- | --- |
| `E53-01` | `campaign:f4f03c19b108eb0cccd6237271ccc6781a02846f767c91418ffa80a3726f91ac:E53-01` | `continuous` | `engineering` / `2816c5f6dc614c3f99be7e902d8c7bc2` | `f89bf40e42dd7d52aaf2ba783671afdb52e95054e9776289d4b4291f07d78fd1` | `census-02` |
| `E53-02` | `campaign:d83c0c96a272c0f48b2660b75d89143d57bec40bfe55b8c5a68763cba992f866:E53-02` | `cash_start_2021` | `engineering` / `97d9cdf6d7f145e8b5afbf670358814f` | `c9ab35710b24f4b1ebf8e89d509ad0f8df6dc62de7808885d850286e466faa3a` | `census-02` |
| `EMN42-B1` | `campaign:a517ed02fb3e100e408673eddb0c56b4d2754806611c9a81d45670875104e1d8:EMN42-B1` | `cash_start_2020` | `engineering` / `341cd607fac64d2b8fc39001ef8b7eb8` | `bc42ba247f3101a6d2e845ddb9b7e56f090f63970c351ff6308ea60d9f6ae12d` | `census-03` |
| `EMN56-01` | `campaign:68c89352b37662a8652eebdef9fcf37abd64e7431b212844ae0a3a7072e82314:EMN56-01` | `cash_start_2020` | `engineering` / `af52670d7f00412a8f301bf1e39482aa` | `5e7dc03821d64be0f6548589358f78ca9b3466ce07c36b53a49c12192eb6913c` | `reserves-03` |
| `E53-03` | `campaign:fa449a5b0e09ef023e75973850027c0ec6f119ac1494ff8208efffb22c4842fb:E53-03` | `cash_start_2020` | `engineering` / `b3fb8f1d71f047a58fdffe28b5f6fd01` | `503870a9038c94c8940a25ac6ce02d839746c29cd707e65795e8ec37da303b3e` | `census-11-reserves` |
| `E53-04` | `campaign:ba8f47454ef0633da64a97e95ff56df66a0f20d8ebff7af7f5ccf0a5da4d6ecf:E53-04` | `cash_start_2020` | `engineering` / `c2350d47572b4e66a4b1d14cca87c05b` | `3420f75de9bdac817cce0c04ad10d97da26bf1171a589042ef83e57518e91e74` | `census-11-reserves` |
| `E53-05` | `campaign:a402fc462875772b6017eaf0245ab1c1f81cffd7820820f962b76ab610d6f157:E53-05` | `cash_start_2020` | `engineering` / `ff719597efc7493fb952c226d0bb25b6` | `453f7c280842ef815a21cf66bb057819dbc14e17cea589f59c99cd331df2040a` | `census-11-reserves` |
| `E53-08` | `campaign:aafccc01e1450a51b23383da13ed3c3e56c55d4ac1e96c9e2e6e36af1800d88b:E53-08` | `cash_start_2020` | `engineering` / `51fa2c6def3547a7875971c5a3ccc614` | `47a0503603e02ec616359805b2fcdfd1c9bcce61993941b41d48879bd9317dc2` | `census-11-reserves` |
| `E53-13` | `campaign:dfa7e48dfb062085a97938f62f6e41707b019ec482c226050f858ea658eddb1d:E53-13` | `cash_start_2020` | `engineering` / `d552131d470e4437b09e09291b6c918c` | `a73ac52ccacb5ca04a39985f9f3dc60c6d248cf3f7d7e8c0d1cbb5021e8c2135` | `census-11-reserves` |
| `E53-15` | `campaign:b75d6220a571cdaa05b0b1b80d531a1a0c94dca1a87522f87630047e78049fd6:E53-15` | `cash_start_2020` | `engineering` / `e66b6fbdb6b144e29189c07a63b70ee7` | `4ed670ded340bd1e9c1d4523dcbe2d2ca05743b79989bfc682f39a0d5e9f32d7` | `census-11-reserves` |

## EMN 输入与补签

六个补签策略分别是客户预付款、研发利润、毛利、扣非利润、自筹扩产和库存占用的不同定义，不是同一策略的六个情景。它们的 `cash_start_2020` 已登记在活动的 `census-11-reserves` 安装。原工作区路径已失效，但各自获准 catalog 中的计划、结果、经济复盘、工作量及冻结代码可从 NAS 按原摘要取回。本次逐字读取八个可选策略的全部 catalog 对象：每格 98 个对象，去重共 580 个对象、33,998,418 字节，全部匹配原字节数和 SHA-256；本表选其中六项。这项预检证明冻结来源和代码可读。随后按相同计划在原工程服务依次执行并验签；当前中央原结果未被这些工程参考自动替换。

## 已知失败与覆盖缺口

- `FSTA08-01 / continuous` 的原成本作业 `fa5c226af75d4ce580ec9f5bd97a0788` 为 `verification_failed`：冻结原结果与控制角色审计不一致。原失败记录保留；表中选择的是另一个已签的 2026 独立年度，不能把它视为连续格成功。FSTA 已暂缓至二期。
- `TREND60` 和 `TREND61` 所选五项的 2020 独立年度与连续格存在上市历史不足；`AER253-04` 的 2020 和 2023 格按原合同保留缺口。已有签名的其他周期不消除这些限制。
- DCS 使用三角色、八窗口、四情景，每个签名作业 96 个逻辑账户；分红搜索使用 11 角色、八窗口、四情景，每个作业 352 个逻辑账户。DSS01 与 DSS04 共用 A-r1 作业及签名，但仍是两个不同策略。原始费用、时点、股票池及实际公司行动限制均沿各自合同。
- 这 53 个签名作业实际涉及 `historical`、`t43_reconstruction`、`trend_historical_native_cost`、`fire_reserve_reconstruction`、`dividend_core_satellite` 和 `dividend_search` 六类 runner；其他入口需另选已登记计划或历史回执，不因策略数达到目标而视为覆盖。
- 所选历史 FSTA 账户包含复权份额与小数单位，不能据此认定真实整股成交；EMN 样本的历史账户也不能自动证明融券与对冲成本。两条线及其余非一期入口暂缓；一期相关现金账户、权限和正常采用仍须按实际覆盖清单验证。用户禁止恢复及相关演练。

## 后续使用

按本表逐项固定实际比较编号、中央当前交付、签发版本、原资金和输入，以这些已核验参考在隔离 Rust 环境开展同输入对照。逐角色比较形成、订单、成交、现金、持仓、权益、NAV、费用、独立核验和资格；失败格及原限制保留。任何样本通过均不自动代表整套服务已替代或达到全流程十倍加速。

## 中央当前结果核对（2026-12-05）

本节按当前中央 research_session 及其 `result_ref` 核对，不把历史工程回执自动当作当前结果。九个已替换样本的中央当前回执由 `read_active_replacement` 核对原计划、复盘、受信安装公钥、签名、完整角色矩阵以及 CAS 账表；验证前后中央 head 一致。中央指针可能随后改变，引用前需重新核对。

九项可复核证据：`\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205\current-replacement-receipts-20261205.json`；SHA-256 `0f7ee268db286b6536c2460a20f4eec57f8f0c3d80cb13f4245c77afa3761dfd`，21661 bytes；以 `qr_bt_eng_rust_mig_` 登记并回读。证据包含原始签名、签名线格式和获准计划引用、安装公钥及安装摘要、角色和账表计数。

| 策略 | 原选工程 run | 中央当前 run | 当前 result_ref SHA-256 | 当前 artifact SHA-256 | 已核账户 / 归档成员 | 受信安装 |
| --- | --- | --- | --- | --- | --- | --- |
| `T43-CROSSASSET` | `00f50c0a7085459c9e3837fb0d7e2637` | `5d400e279a8b4459a2fd2405587f591c` | `8b9e06423ff912aa698704447aadd95a29f079af9e8fa85d0dc0394485eeb9e7` | `8f85151a4fccaa445e7212166465747869c25fa5a6e694a2041ef39108fc0084` | 12 / 132 | `t43-salvage-02` |
| `AER232-04` | `cd775c8c9b8044ea9c6d90978c9a4e11` | `a0384849ffe74782b3a2b2b35be60c34` | `17911107b5e0c575c519a18e777cc1e813797de12f1143de63e5ff0f546d861c` | `a23e49cae9a3c25276fd65750d214fc8f24e787310df48311588ccfa4aacfc28` | 12 / 84 | `census-07` |
| `AER234-05` | `88622c9bc5774bf6b3e5ac1c3273be94` | `1b3b3ab126084523b4b1fb2de1693432` | `5d13f5a2c25fb9c390f02d31477a9c45bf15832d3e51d1da29b54e4792d2947d` | `9b6c2c252c710b53a3b37feeeaac2377fc560a48422a3a27b676703e40137732` | 12 / 84 | `census-02` |
| `AER235-02` | `62e28613863b401090390dc045ce2309` | `3fbd46a346ef4e8abbb1a2f4b9e6b39c` | `e1eaaa2b87de0eacc900c1ef74fd12a3986d69cd297f538dc698930f3a4bd2df` | `79b813827b694d71be87561bd58814b4824558be467659f1ca169e76b7ce5797` | 12 / 84 | `census-07` |
| `AER253-04` | `70927a6d6c544e0d8529960d3117c554` | `d08b7eef535d4ec5ae1f719b167e0cab` | `3ed3431b09d2124dcf4f2e0392a39463442230f418242ff11820ca26e590e0ed` | `03f7dc3d047c976650647e92f29e7cf8a17cac4719e50261f9ba7fd856e92f25` | 21 / 166 | `reserves-03` |
| `AER255-01` | `506cdd75ec424294829c6a2a540e1f54` | `25cbe54ef2db4d30884f1f04f2807bca` | `3adca0d724ec10272b70b8c2500401e148035d14a27391d2ca4199c6eaeaed5f` | `efbd88756360a53a91390dba8bcab24e6bc7ff1bb28e404417dfeb37fbc3e02a` | 21 / 165 | `census-03` |
| `FSTA02-01` | `1bc9f0a9359743a4af53fdabb349883f` | `409c5aa48dc845b38bf61f2ba20bc1f0` | `4e3f85e1005266affa676d8b8a665c1bff59d46b8667b7cc59ab631723a0efed` | `83d2f0e6252d8721f51aa48c2c4bccee53c70b3c0ccf635ab4eb6d1a28bdcae8` | 19 / 101 | `census-03` |
| `FSTA09-03` | `61f5f18e1f2b44b78534db2f3c21f8a9` | `f798e5c1624b497d8afd3149f176e6bc` | `dc6361988a4bffcb7b7b9acc8bd307948841f0ff43ec9eab0fd5453203570ca1` | `cfd833767dd95728dc5392b4b7ab42466eae988728ce8e88594f95104679a589` | 20 / 102 | `reserves-02` |
| `FSTA10-01` | `76a816ff336e480ab18cf1b502ba57dd` | `8f2a8e3426c54816a3271acffc9ae84b` | `3d3db273de40dc9291d2ce331099e94581520747f6afa7843f5a1268c976e5fb` | `06e7f6b9e2991c189301f5af489bd10affa8affbf1ac2c7fedad554b97400fd3` | 20 / 123 | `census-03` |

以下 15 行有中央当前完成交付，但该精确比较没有 `service_supersession`。原表中的工程签名是单独的工程参考；当前引用不能因此被称为该签名回执。中央引用有的只存路径和 SHA，有的另外存 bytes；下表保留可核的字段。

| 策略 | 工程参考 run | 中央当前 result_ref（路径；SHA-256；bytes 如有） |
| --- | --- | --- |
| `TREND62-CONSENSUS-TRANSFER` | `e9ba3ae94bfb468aad05a0d645e9daf7` | `\\fnos\backtesting_archive\quant_research\research\research-trend-disagreement-20261118\campaigns\TREND62-CONSENSUS-TRANSFER\continuous\trend_following\items\TREND62-CONSENSUS-TRANSFER\result.json`；`b60349be5265f2bb9581d173e61b3784612e8bd64be2680e064f2f7b6daedcaa`；1632386 |
| `AER255-02` | `f70ae7ad61d34f7a89b71387586039ce` | `\\fnos\backtesting_archive\quant_research\research\research-aer-core-offense-20261118\batch-output\AER255-02\cash_start_2021\adaptive_etf_rotation\items\AER255-02\result.json`；`9bfbf9f2113de1996edd3623d87952451c95fe86c1821aed115ac6a322fae629`；1620084 |
| `AER255-03` | `773c4400cf074fd585f730a7813cd6cc` | `\\fnos\backtesting_archive\quant_research\research\research-aer-core-offense-20261118\batch-output\AER255-03\cash_start_2021\adaptive_etf_rotation\items\AER255-03\result.json`；`786443f61ca6a6a67cdb59f910e216fde5469778b12161cd138a4507cc04f22f`；1742083 |
| `AER255-04` | `0c5eed57991a4ad28587477e23fa1fde` | `\\fnos\backtesting_archive\quant_research\research\research-aer-core-offense-20261118\batch-output\AER255-04\cash_start_2026\adaptive_etf_rotation\items\AER255-04\result.json`；`d45fe30dd8b573defdd58c60e0cba3985d6cc840cfa1eec41b5a3e787d2aee85`；1358886 |
| `AER255-05` | `f0a221449061499385abf0c7bb516cdc` | `\\fnos\backtesting_archive\quant_research\research\research-aer-core-offense-20261118\batch-output\AER255-05\cash_start_2023\adaptive_etf_rotation\items\AER255-05\result.json`；`a8cb7225348d3ca68ab90151d2205530b4bb06bcd665aac8c864ce4899c18b66`；1394482 |
| `I77-D01` | `7ff53f5d9cd34bc0be6babeefa3a4cdf` | `\\fnos\backtesting_archive\quant_research\research\research-legacy-top10-aer-20261115\batch-output\I77-D01\cash_start_2025\adaptive_etf_rotation\items\I77-D01\result.json`；`7b22ebfe507a3b6ea47b7a1f4ad79b5e220ab7effb8b962a181f0c463878099e`；1234279 |
| `FIRE-R6-03` | `0d44f1f2cd654f80b53118ca76275bb4` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fire-period-campaigns-v5\FIRE-R6-03\continuous\bank_fire_cashflow\items\FIRE-R6-03\result.json`；`658718a0672fcd265b8eed8891daa9df39f857e2fa033f5eddcd938d68084261`；中央未记录 |
| `FIRE-R8-01` | `63f029c320a74fbd8e6628bbf9dec319` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fire-period-campaigns-v5\FIRE-R8-01\continuous\bank_fire_cashflow\items\FIRE-R8-01\result.json`；`1829b2bfa1fb290caabf5aa6ec4e9ddbc23ad71612d6563ec5d697bea1716154`；中央未记录 |
| `FSTA02-15` | `23ccc678b5e94674862db2ab5e19ff0a` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fsta-campaigns\02\FSTA02-15\continuous\financial_sector_tactical_allocation\items\FSTA02-15\result.json`；`1938e825ed032b7f99167a26debb6b5d1b655ebaa3299e341a514e79d17cbcbe`；中央未记录 |
| `FSTA05-03` | `3de0cc1d052b4911904c043276a45f0f` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fsta-campaigns\05\FSTA05-03\cash_start_2023\financial_sector_tactical_allocation\items\FSTA05-03\result.json`；`50f8a804744685fc8eca0a530c999648a74bf07eede31191686fbc1bf42195d3`；中央未记录 |
| `FSTA05-05` | `7fea4e0150be4cfc97f87c0926be7501` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fsta-campaigns\05\FSTA05-05\cash_start_2021\financial_sector_tactical_allocation\items\FSTA05-05\result.json`；`0e6cace970f3f0c6b8cbfc8f8689c9fc82ef07f893b166f05e733843c71e8ba6`；中央未记录 |
| `FSTA08-01` | `979f5ab91677447a971b3df208969855` | `D:\git\quant-research-period-coverage-20261006\artifacts\all-lane-period-coverage-20261006\fsta-campaigns\08\FSTA08-01\cash_start_2026\financial_sector_tactical_allocation\items\FSTA08-01\result.json`；`7e1fa70542fc86d5399670e2bc5b712ab7700ac055fa54d81b4309cd633fe6ab`；中央未记录 |
| `FSTA09-04` | `eb78eff409f748539e21cf25be416d58` | `\\fnos\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006\c1126-FSTA09-current-original-period-v2\FSTA09-04\cash_start_2025\campaign\financial_sector_tactical_allocation\items\FSTA09-04\result.json`；`2637ce777be326814b4a57eb6a78043ef25e7c5b33144da229f44bb1165f6d37`；495440 |
| `FSTA11-02` | `3debb7e35e6a4030b66b5ac57277fac9` | `\\fnos\backtesting_archive\quant_research\research\research-fsta-workflow-20261106\campaigns\FSTA11-02\cash_start_2024\financial_sector_tactical_allocation\items\FSTA11-02\result.json`；`67f601e8016b9967762e8770a706a365401b73b1b4169f24379845240271ac3d`；506616 |
| `FSTA11-03` | `cecb3853ae414c8b807ffb4add04083d` | `\\fnos\backtesting_archive\quant_research\research\research-fsta-workflow-20261106\campaigns\FSTA11-03\cash_start_2024\financial_sector_tactical_allocation\items\FSTA11-03\result.json`；`3119079ac98d9091e16f21a6c7c49f0861496599a38a6a49b0ed2ac7e3112229`；485568 |

中央任务 `bank_fire_cashflow/research-fire-reserves-salvage-20261129` 的 `FIRE73-05` 当前 result_ref SHA-256 为 `f97f044b0b1937bae70794ce84f08688dcaaec51fe2977dfc4f6c6941109b68b`；文件已按字节数和 SHA 回读，其 continuous 账户回执绑定表内 run `bb911ff0aaba40f0957c7b6774982096`。分红搜索五行分别按中央 `a_share_dividend_income/dividend-income-20261201` 的 item_id 回读 result_ref，复盘文件中的 service run 和 ledger artifact SHA 与本表一致；其中 DSS01/DSS04 仍为同一作业。

`T45-BOND-INCLUSIVE` 的精确比较在其签发 manifest 所指的当前中央任务 head 中未找到 comparison 或 completed delivery，不能确认当前 result_ref。DCS01–05 的原工程签发和撤下的 `qr_bt_eng_dividend_study_` 队列可核，但尚未定位与这些 trial 对应的中央 research_session 当前逐策略 result_ref；不得把“未定位”写成不存在，也不得把历史回执视作中央当前交付。

中央引用盘点时没有提交账户；其后六个 EMN 参考沿原工程服务补签。中央引用核对及旧回执验签均不代表 Rust 迁移验收。

## 与中央当前回执对应的其他样本

以下 18 行的中央 `result_ref` 已按 SHA 和 bytes 从中央 CAS 回读，文件中的签名封套与先前核验的队列作业完全相同；五行分红搜索结果引用及其签名封套也已回读并与作业核对。FIRE73-05 的中央结果文件按 continuous 周期绑定作业和 artifact。

| 策略 | 工程 run | 中央当前 result_ref SHA-256 | bytes |
| --- | --- | --- | --- |
| `TREND-R5-DOWNSIDE-BUDGET` | `16546c75ebd340158781ff1abec24fdb` | `a8b9e111632682833a33c2da74a5b210a6fe35e924ef14d8df3b85a4d08fea5e` | 280520 |
| `TREND-R8-TAIL-BUDGET` | `c36719a09c49400c96aea1defaac8ccf` | `6c46f5f0f7d2147c898e81aa66a11125cb603eeb0e5beeaf97368c447643cab7` | 280283 |
| `TREND60-LOW-CORRELATION` | `ad087b3407aa4fb3976cc27450a00b01` | `fc3c6c2de827ab0e7eeefa8fc4aeb1a76f907d8060911816c7bb95d9c6116940` | 226513 |
| `TREND60-PATH-EFFICIENCY` | `2a6138476dd84b458c1951cf1c0866aa` | `5b89ef1f62118a440d047955389bad4f9ddec41cf09640d39df56b973f04f815` | 226305 |
| `TREND61-CLOSE-VWAP` | `e6da2aa451964657b054984e4c27ffa4` | `442bdff21a1fcdc9746b0ac5128c1b0357ebd0aca1eb50992dee6b743e7c24ee` | 226441 |
| `TREND61-LIQUIDITY-RECOVERY` | `b6dd9ec945174fadb4071aa75f6adc6a` | `40496054c8081132e26ee3bc6b304cd848fbff475d81acdb0ad722bacc272d58` | 255804 |
| `TREND61-PATH-JACKKNIFE` | `a2cbeee5dc354eb3b8a211cb160506c9` | `26e8c3659b6b20bdd4e46a3871d92249a379172fa163f9b600722545f8ad1000` | 226399 |
| `FIRE44-01` | `71c9ccd42d8448cd88d8d09ed75d462f` | `910aa356142877fabc7abeeb43b10f2ff0cd8cf01e315ed1722169aade39d0f4` | 1396049 |
| `FIRE49-02` | `8a919c99c22c4a85b33f470f61b2e15a` | `08aa8fd75f83bcade9be2cb3ba90a9159f8d3431eb7715f0689e441adbf59a2c` | 459259 |
| `FIRE54-01` | `00ca689a96854640b75c3538394a9d66` | `c01be4110de1bf6aca65121e8e12f9172a4648d1c722a21e3c31a62dda219ad3` | 458882 |
| `FIRE65-02` | `f31ff03c398d4ae99685be0d4f143fe5` | `42ac4d816f18c59aa0fb094fc968fa0134b7f8a4c796c8fde2cdb97f31ccceb4` | 525319 |
| `FIRE66-01` | `32390ff559b5435d9945d24ebc57853f` | `f3faef4f52f20be97840a5668c4eec922fd9342b838e5061c6b111d98a332a70` | 524766 |
| `FIRE69-03` | `63c630970643469780ab5bc01e073150` | `15bfe56799c374e904c59cf780785742c2555a0a0f6ab913520a7b46c4c47f2a` | 522467 |
| `FIRE70-05` | `4f3f0836b9764c8594000cb311e782f4` | `40025e94fbe2030c862d42b15625497cccdf5e3aab8e71630dcf3032d4b150be` | 522490 |
| `E53-01` | `2816c5f6dc614c3f99be7e902d8c7bc2` | `519d1d315f4f10a18374b533ea75a5fc6ece993d5e352ac8199a97bb6827a574` | 163604 |
| `E53-02` | `97d9cdf6d7f145e8b5afbf670358814f` | `7e4af0c9db0bbe0b375d3dd3b6b23c35e65de7b8a682f42df5b05f6a6bcb47b9` | 140873 |
| `EMN42-B1` | `341cd607fac64d2b8fc39001ef8b7eb8` | `cb1b06ed6c61160c8b9ca9a2448be1c521b1721620d8c402d83d3abf9a8ab0dc` | 153605 |
| `EMN56-01` | `af52670d7f00412a8f301bf1e39482aa` | `e789d0478e4f27de3f87f910924f4f7dd586e4e9a193c77209f6ae3fc6825b57` | 151507 |
| `DSS01` | `3fefab811a3f4bf883c385a6e05db945` | `f97520ec9aad88cd9f9a10cff206d5a2e407a6249cdc3da97e6129f237dfb571` | 4547 |
| `DSS04` | `3fefab811a3f4bf883c385a6e05db945` | `e5140da48be86053e59893178208f568f22d62d390cc35822aac5e598a885622` | 4387 |
| `DSB03` | `2c329aaeb1b5489aa32dcccc9fe6e30c` | `cf269540c6fb64f61585e70e6cfcdc0350723811b3096a718df9ef0f373a6310` | 4429 |
| `DSC05` | `67c898f7e5ec4d2288bd072cdeaf8d4f` | `71d1a18a3eb777cf9dfe2b1cacda0752f92d2f1fedbaaa86d6b3352f028c47f4` | 4313 |
| `DSD01` | `8032ab92f71c4f88b2a558fe83ab1baa` | `3bfa1a3220200bf8d5e0005b7c1700b483a416de4f4d9dccf8ff07c230ab97eb` | 4098 |
| `FIRE73-05` | `bb911ff0aaba40f0957c7b6774982096` | `f97f044b0b1937bae70794ce84f08688dcaaec51fe2977dfc4f6c6941109b68b` | 607664 |

## 六项 EMN 原工程参考补签（2026-12-05）

固定中央 head、原计划、来源和本机默认工程安装后，逐项确认没有已有作业，再通过普通客户端顺序提交；成功后按原安装公钥、13 角色矩阵、签名清单及全部 NAS 成员逐件验签读回。首项另经普通客户端完整取回验签。没有修改中央当前 `result_ref`；新回执只作为 Rust 迁移工程对照。前检 SHA-256 `9bb97cb9e3d9368039ed368e926ef96f4cee8a66cb298ff48248437975bd354d`，已在独立工程 CAS 登记回读。

| 策略 | 工程 run | 签名包 SHA-256 | 验签证据 SHA-256 | 提交到成功（秒） |
| --- | --- | --- | --- | ---: |
| `E53-03` | `b3fb8f1d71f047a58fdffe28b5f6fd01` | `503870a9038c94c8940a25ac6ce02d839746c29cd707e65795e8ec37da303b3e` | `b90cded9afcb0f2974a39d9da4fdec49d89fb6c9b27812fb43c53457d27a2a48` | 31.843 |
| `E53-04` | `c2350d47572b4e66a4b1d14cca87c05b` | `3420f75de9bdac817cce0c04ad10d97da26bf1171a589042ef83e57518e91e74` | `fd75082bc813a0a4e0c072b5d0223e44c39d148fca489fe7499b7a26a4153cb2` | 23.795 |
| `E53-05` | `ff719597efc7493fb952c226d0bb25b6` | `453f7c280842ef815a21cf66bb057819dbc14e17cea589f59c99cd331df2040a` | `b2b84b5084b89568fb9322499ad5615f13217d68d705262fe1a5ee81de36764a` | 24.589 |
| `E53-08` | `51fa2c6def3547a7875971c5a3ccc614` | `47a0503603e02ec616359805b2fcdfd1c9bcce61993941b41d48879bd9317dc2` | `06f282c9b7553773c8aae90b2b33612ce173e289ad898ab6603bd632c28da692` | 23.400 |
| `E53-13` | `d552131d470e4437b09e09291b6c918c` | `a73ac52ccacb5ca04a39985f9f3dc60c6d248cf3f7d7e8c0d1cbb5021e8c2135` | `dd5e8d5e176047b9a0be901ef70cc296c649ee6baa5b030c3be8a5c0885cacf0` | 24.264 |
| `E53-15` | `e66b6fbdb6b144e29189c07a63b70ee7` | `4ed670ded340bd1e9c1d4523dcbe2d2ca05743b79989bfc682f39a0d5e9f32d7` | `b50884deb30425b0f6765180368febf9a3c7804c9cc5d18c19e1875ed1bccccb` | 24.973 |

六项均按原合同保留 `historical_exact_reproduction` 及资格限制，旧安装没有记录默认压力回执；时间取服务事件的提交到成功，不含随后验签读回，均低于 10 分钟。新 Rust runner、逐账表比较、默认压力及正式接替仍未完成。
