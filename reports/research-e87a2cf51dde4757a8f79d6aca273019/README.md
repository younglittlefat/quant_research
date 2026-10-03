# 自适应ETF第248轮：第4/10轮交付

五个不同经济候选已完整比较，78角色路径、66唯一账户ID，实际new/reused=78/0。中央N/M/R=5/5/5、ready=True，有账六项复盘率1.0。本轮没有合格每日部署替代。

真实同cohort为2021-07-01—2023-12-29的609官方会话、50000元空仓、44列收益资产部署Base，100份整手/最低5元。普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2；commission_cny已经含最低费和不利滑点，未重复扣。所有年化收益/波动以百分数表示，最大回撤负值；历史窗口已曝光，描述性完成不等于新样本外确认。

|候选|情景|年化收益|年化波动|最大回撤|对Base收益差pp|对matched收益差pp|对fixed收益差pp|对TEN收益差pp|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|AER248-01|normal|1.253%|2.256%|-3.056%|+0.629|-0.077|+1.700|-1.659|
|AER248-01|cost|-0.275%|2.321%|-5.490%|+4.879|-0.436|+1.999|-2.713|
|AER248-01|delay|1.684%|2.220%|-2.645%|+0.165|+0.048|+1.956|-1.565|
|AER248-02|normal|0.068%|2.094%|-4.150%|-0.556|+0.874|-0.772|-2.844|
|AER248-02|cost|-1.369%|2.129%|-6.123%|+3.786|+0.887|-1.257|-3.806|
|AER248-02|delay|0.073%|2.048%|-4.254%|-1.446|+0.791|-1.199|-3.176|
|AER248-03|normal|-0.915%|2.175%|-5.608%|-1.538|-0.100|-1.754|-3.827|
|AER248-03|cost|-2.343%|2.241%|-7.762%|+2.812|-0.120|-2.231|-4.780|
|AER248-03|delay|-0.594%|2.134%|-4.893%|-2.113|+0.034|-1.866|-3.843|
|AER248-04|normal|-1.870%|2.777%|-6.672%|-2.494|-0.216|无独立fixed（matched即固定30/70）|-4.782|
|AER248-04|cost|-4.134%|2.843%|-11.348%|+1.021|-0.852|无独立fixed（matched即固定30/70）|-6.571|
|AER248-04|delay|-1.606%|2.798%|-6.265%|-3.124|+0.134|无独立fixed（matched即固定30/70）|-4.854|
|AER248-05|normal|-1.612%|2.493%|-6.132%|-2.235|+0.042|无独立fixed（matched即固定30/70）|-4.524|
|AER248-05|cost|-3.490%|2.546%|-10.136%|+1.665|-0.208|无独立fixed（matched即固定30/70）|-5.927|
|AER248-05|delay|-1.598%|2.499%|-6.304%|-3.117|+0.142|无独立fixed（matched即固定30/70）|-4.847|

AER248-01 三资产完整协方差风险分担：不支持代替每日部署策略，也不支持完整协方差ERC相对逆波的稳健经济增量；保留为已完成描述性variant。四项原门中matched普通/成本均passed=true，目标25、有效13/15、功效99.759%/91.572%；Base普通/成本门仍因1pp功效1.935%/1.886%和MDE失败，delay无原功效门。历史PIT/首发、精确开盘深度与未来252新观察未认证。原定义关闭，不按收益后增阈值或调窗口重开。 见[正式六项复盘](candidates/AER248-01/review.md)。

AER248-02 债核行业残差持续选择：不支持替换每日Base；保留残差标准化选择相对raw领导者的有限描述性线索，但其三情景输事前fixed及纯TEN。四项原门均passed=false，Base功效约1.931/1.873%，matched约19.292/17.673%，matched有19目标/19有效不等于功效达标。全部三情景原账完成、参与按holding与行业组分别核验，历史PIT/开盘深度/未来252新日确认保持未知；原定义关闭，不因更少行业风险或换窗把本项宣布成功。 见[正式六项复盘](candidates/AER248-02/review.md)。

AER248-03 债核行业成交参与方向：不支持金额参与方向在本行业池和执行政策下的稳健增量，也不支持替代每日Base。已完成15角色路径描述性比较；four原门全部false，matched普通/成本12目标但仅10有效，功效31.342%/27.424%，Base14有效且功效约1.975%/1.911%；delay没有原功效门。源PIT/开盘深度及未来252新观察仍未认证，保留已冻结失败边界，不改窗口、频率、正分门或费用去凑成功。 见[正式六项复盘](candidates/AER248-03/review.md)。

AER248-04 宽基波动管理转国债：不支持本式波动管理代替每日Base，也不支持对固定30/70的稳健经济改善。与此前两资产配置/逆波家族不同资本问题，但只能保留已完成variant失败；首正原资本通过且两腿new_trade按冻结声明核验，未作90/10修订。四原门全false：matched普通/成本15目标、6/9有效、53.587%/44.217%功效，Base27目标、18/15有效但功效约2.124%/2.028%，delay无原功效门。PIT/深度/未来252独立新日缺口保留，最小重开须新来源及独立观察而非旧窗再调阈值。 见[正式六项复盘](candidates/AER248-04/review.md)。

AER248-05 虚拟财富回撤缓冲预算：不支持虚拟cushion预算代替每日Base，普通/延迟对固定30/70的微小收益改善不构成三情景净经济保护，纯TEN机会成本明确。全部15路径已完成且有账六项复盘；四原门全false，matched26目标/普通成本均5有效、23.322%/20.547%功效，Base27目标/10与6有效、约2.026%/1.965%功效，delay无原功效门。不会把545虚拟更新或536缩权日当有效事件。原式关闭，只在新来源/PIT与独立新观察支持时重新预注册，不在旧窗口按收益调整floor/乘数/初始比例。 见[正式六项复盘](candidates/AER248-05/review.md)。

必要强控制收益/波动/回撤逐三情景完整列于每项review与[经济矩阵](receipts/economic-matrix.json)。原四科学门只含Base/matched普通和成本，延迟没有原有效事件/功效计算；extra控制影响经济决策但不进入四门聚合。首项matched普通/成本实际通过，Base功效不足，不能模板化写四门全失败。实际订单、行业篮子/主导切换、形成状态、目标差异日、event_blocks_v2、有效成交和独立功效分别核验。

01在28个真实重算形成日目标同S_T相对RC最大残差4.6074e-14。546日持有统计含518非重算日，不是求解失败。28/28三情景T+1/T+2执行后收盘实仓同S_T审计均对齐；原review保持字节，见[ERC实施补注](candidates/AER248-01/erc-implementation-addendum.md)和[原件](candidates/AER248-01/erc-implementation-audit.json)。现金/统一缩放本身在相对RC抵消，整手及相对份额/价格漂移才改变RC。

02/03原70TEN/30行业在首正风险封顶后TEN仅8070.80/10132.13元，低于11504.493元一手，零账户资本失败保留、不增N。父收益前审读v3后只将两项及fixed改90TEN/10行业、top2各5%/fixed六行业各1/60，新provider独立SHA冻结，其他定义不变。04/05原资本全部通过，保持30/70与虚拟floor=.9peak/乘数3/初始CN=.3/永久peak理论上界.30。文书h仅标题与v3正文fixed比例冲突另有目标后、正式trial/账户前关联补充，原件不覆盖，不重算已通过目标或账户。

公共约束为maxgross1及完整44列63Cov预测方差不高于当日真实Base，真实波动/回撤及原科学门保持。Base609日gross全1，取消旧私有gross<=BaseG断言没有新增资本。各角色独立向下risk-cap，不按全期实现收益风险事后匹配权重。固定t0+20k日历/pending机制在共同fallback时保留raw名单，后续相位不漂移。05虚拟状态消费上一uncappedraw和真实收益，t0不再消费当日；它不是实际账户NAV或10%回撤保证。

来源真实中央44ETF；留存报价42，与收益交集36，28全窗预核是历史子集而非资产许可。九个直接输入均609日observed/eligible，单源第63日9/29，与实际全44共同ready首日9/30分列。源是留存T收盘ETF总收益/报价/成交额，不称基金净流入、CPI、真实carry、实体利润、首发PIT或精确开盘深度。相关机制原storage search及精确原文SHA均保存。两旧SQL文件SHA未有NAS对象的失败保留，SQL内容响应恢复不是NAS旧原文件字节恢复。

代表A196-02 admitted历史诊断是同ActualDailyETF/50000交易模型的七步交付验证，身份单列；它不是本轮部署Base，也不计78正式角色路径。bootstrap中的旧代表标注模板残留另有scope补注，不把历史措辞当本轮曾误标。工程原失败/草案/曝光和FutureWarning日志全部保留。公共未改版本28passed/1skipped复用，私有6项必要数值/状态边界测试通过，每次扫描/py_compile成功才执行，pytest唯一basetemp，未新增依赖。

原生各bundle已异目录逐member SHA/manifest/609日权益账回读。支持包、结案与闭合日志快照的完成状态及实际文件数以本轮[支持包回执](receipts/support-archive.json)、[结案回执](receipts/closeout.json)、[闭合日志回读](receipts/completed-close-log-readback.json)和[最终归档完成回执](receipts/archive-completion.json)为准；本摘要生成时后三项尚待收口，不预报快照数量。活跃session/计时/support或close日志不提前当作不可变引用。计时缺口：task前指南/环境未知不倒填，waiting span在方向反馈到达后到freeze关闭之间包含几分钟provider/plan准备，不宣称全是纯等待；经济阶段真实记录且没有重开已结案时钟。

隔离branch codex/aer-ten-20261002-04，worktree D:/git/quant-research-aer-ten-20261002-04；只提交本轮tools/reports。ART/NAS为大数据、原账与完整日志。完成中央completed、无lease/pending后停止写入交父，不合并/搬迁/清理，不启动下一轮。


追加审计与计数精度：02普通/成本/延迟无行业实仓41/52/50日，全部仍有正目标，对应82/104/100买单原生reason均为policy_adjacent_reversal_cooldown；它按最近3个实际执行日期检查低于2000元反向小单，并非3个连续会话。不是现金/整手猜测。03无行业实仓0/0/0日，不把空集检查的True称冷却发生。见02[原账补注](candidates/AER248-02/industry-implementation-addendum.md)、[汇总及逐单SHA](candidates/AER248-02/industry-implementation-summary.json)；03[实施原件](candidates/AER248-03/industry-implementation-summary.json)。

AER248-02有序排名17种/25变化；各5%规范化无序top2集合12种/24变化，仅顺序变化1次。normal原生正持仓篮子14种/23变化、主导56变化；cost原生正持仓篮子14种/23变化、主导51变化；delay原生正持仓篮子14种/23变化、主导64变化。见[精度补注](candidates/AER248-02/selection-count-addendum-v2.md)与[计数原件](candidates/AER248-02/selection-count-precision-v2.json)。这些均不是event_blocks_v2或有效成交事件。原行业补注中的“名单”计数是有序字符串，本段实际使用更正口径。

AER248-03有序排名16种/24变化；各5%规范化无序top2集合12种/22变化，仅顺序变化2次。normal原生正持仓篮子14种/23变化、主导48变化；cost原生正持仓篮子14种/24变化、主导52变化；delay原生正持仓篮子13种/23变化、主导61变化。见[精度补注](candidates/AER248-03/selection-count-addendum-v2.md)与[计数原件](candidates/AER248-03/selection-count-precision-v2.json)。这些均不是event_blocks_v2或有效成交事件。原行业补注中的“名单”计数是有序字符串，本段实际使用更正口径。


AER248-04：information TEN按普通/成本/延迟零持仓57/76/54日，零持仓日中的正目标日57/76/54日，全部经真实开盘NAV/原价整手取零，无unresolved；matched TEN按普通/成本/延迟零持仓95/109/94日，零持仓日中的正目标日95/109/94日，全部经真实开盘NAV/原价整手取零，无unresolved；CN两角色在新规则545/545/544日全程实持。见[必要腿附注](candidates/AER248-04/required-leg-zero-holding-addendum.md)与[原账汇总](candidates/AER248-04/required-leg-zero-holding-summary.json)。

AER248-05：information TEN按普通/成本/延迟零持仓6/10/6日，零持仓日中的正目标日6/10/6日，全部经真实开盘NAV/原价整手取零，无unresolved；matched TEN按普通/成本/延迟零持仓95/109/94日，零持仓日中的正目标日95/109/94日，全部经真实开盘NAV/原价整手取零，无unresolved；CN两角色在新规则545/545/544日全程实持。见[必要腿附注](candidates/AER248-05/required-leg-zero-holding-addendum.md)与[原账汇总](candidates/AER248-05/required-leg-zero-holding-summary.json)。

QA覆盖明确分列：[原provider的6个数值/状态边界测试，与v3修订的真实目标/整手/417前缀/原生三情景](receipts/qa-provider-coverage.json)。没有声称6项测试覆盖v3全代码。工程准备时点见[原始缺口](receipts/analysis-preparation-timing.json)：私有复盘/机制角色映射在01账户之后适配，扫描编译后才执行；经济provider与原生评价器在01账户之前冻结。
