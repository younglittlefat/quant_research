# AER247 第3/10轮：目标与收益前方向草案v2

尚未生成新候选目标或查看收益。AER246五项未胜必要强控制；没有有依据的窗口/费用门修复，故本轮不机械保持2/2/1，安排一项配置实施改进与四项经济探索，均为已知家族的variant，不宣称学术新颖或有界检索全历史无重复。五项服务当前部署替代证据；第一项完整六项复盘后才下一项。

硬约束保持真实44ETF部署Base、609日2021-07-01—2023-12-29已曝光开发、50000元空仓、100份整手、最低5元及普通5bps/T+1、20bps/T+1、5bps/T+2；完整44列63日十进制收益协方差逐形成日计算Base预测方差，配置完成后候选及每个必要控制独立只向下缩放到风险上限，不用全期实现波动事后匹配。max_gross=1、非负且无杠杆。封顶前取1是本轮事前经济设计；“等于Base每日G”是旧实验控制设计，并非当前通用合同。旧requirements_ref中Source169专门候选的gross限制保持其原适用范围，不改旧冻结字节。12目标/有效事件、42活动收益日、1pp/80%功效、风险/Sharpe/压力/PIT/容量/未来新252日确认不变。Base暖机共同继承；不足63真实风险/载体observed时共同回退Base；研究角色当日全部拟用载体eligible也共同满足，执行日准入另按原生账。

1. CN/RED内部虚拟持有漂移，20会话重置（配置实施改进）。AER246-05的固定CN/RED各半已在三情景收益、波动、回撤压过单日趋势脆弱性候选，且普通仍有90笔成交。不再加预测指标，检验维持固定分散配置时，跟随持有收益漂移能否减轻内部日常再平衡摩擦。首次共同ready形成日t0初始化各半，当日不再乘收益。此后重置日固定为t0官方会话位置+20k，不随缺口漂移；ready且到原定重置日直接各半，不二次更新。其他ready日只有当日CN/RED总收益均finite、>-1且observed为真时才将内部权重乘(1+r)再归一化。fallback日若两腿当天真实observed且finite、>-1、又未需重初始化，则继续更新内部代理；任一缺源不消费填充值，置需重新初始化标记。原定重置日落在fallback也置该标记。下次共同ready先各半并清标记、当日不再乘收益，未来重置日仍按原t0+20k。每日仍整体独立原Cov63封顶，故不是账户真正“不交易”或固定份额买持，股息经济收益重投仅是目标代理。matched同来源每日各半；fixed全RED强机会成本。全部raw gross1，不改费用或执行。若内部代理不同却实际费用不减、或成本/延迟净风险收益未胜daily half及强RED，则否定该漂移实施价值；仓位/现金差另解释。

2. 本地与美国权益的预测协方差配置（经济探索）。159919沪深300与513500标普500ETF，不声称直接外盘收盘、汇率信息或指数可套利；只用上海/深圳T收盘可见ETF经济总收益。两资产63日协方差求CN份额w=clip((varUS-cov)/(varCN+varUS-2cov),0.2,0.8)，分母<=1e-28则各半；raw gross1。matched固定各半；fixed全513500；local全159919，两个单市场是必要强控制。所有研究角色共同要求63日CN/US真实observed及当日eligible；2022-03-29中段缺口及随后受63前缀影响的日期共同Base，不填值。对应美国指数身份不等于PIT或外盘同步认证。AER238-05港股双向分歧择时失败不因换美国市场而翻案：本项不预测相对趋势，问两个经济地域价格风险的分散能否产生稳定组合价值。若仅美国暴露本身贡献且输固定美国，或回退/现金造成表面优势，则不称协方差信息增量。

3. 六行业日内趋势的全天持有配置（经济探索）。固定512480/512880/512800/512660/159928/512170，过去63日d=log(raw_close/raw_open)，以mean(d)/std(total economic daily return)排序，取前二各半；平分按代码升序。六行业总收益std(ddof=1)任一非有限或<=1e-28，63日日内raw_open/close任一非有限或<=0时，所有研究角色共同Base。首次共同ready t0排序；原t0官方会话位置+20k固定更新选股，原日程不因fallback漂移。fallback期间保留旧名单，若原定更新日fallback则置待更新标记，下次共同ready立即按当日合法完整63日排序并清标记，未来仍沿原t0+20k；持有期间仍每日原Cov63复核；无正收益阈值、不会把不买股变成信号优势。matched相同池、日程与风险，分数mean(log1p(total_return))/同std，前二各半；fixed六行业等权。A198已比较两时段一致性min(mean(d),mean(n))/sigma，并警示单买日内赢家可能在隔夜反转；本项直接把“日内参与持续信息”作为可被否定的子假设，不冒充A198修复或只扫窗口。没有日内退出，全部持有全天、T+1/T+2开盘执行。动态名单不能事前保证每行业必买，provider required为空并解释；额外审计必须核三情景真实行业组新买/正持有及主导切换，不能用内部排序日凑事件。若全天净结果输总趋势/等权，或收益主导来自个别行业，则关闭该子假设，不将日内评分当已归因的实持日内利润。

4. 股市坏日组合下行损失驱动商品对冲选择（经济探索，v1条件Cov草案保留未执行）。在63日CN<0子样本上，至少12个CN坏日；对三商品159980有色/159981能化/159985豆粕每只j构造p_j=0.8*r_CN+0.2*r_j，L_j=mean(min(p_j,0)^2 | r_CN<0)，选L最小者，代码升序破同分；原始CN80%、所选商品20%、gross1。matched在全部63日对同一p_j计算mean(min(p_j,0)^2)，选最低；fixed CN80%与三商品各20%/3；local全CN强机会成本。此评分直接包含坏日组合均值及商品自身风险，不把中心化Cov/min交叉项充当整体损失保证；只是保留样本的组合下行损失，不保证前瞻风险。全部角色共同63真实observed、三商品当日eligible，子样本不足12共同Base；共同失格/选择变化没有成交也如实保存。AER246-03三商品自身新规则段都亏，RC均衡未稳定胜逆波；本项不增加商品独立风险预算，不声称收益预测，而问商品与权益坏日的实际组合损失是否可改进。AER246-04行业条件一阶损失失败保持，此处对固定80/20跨资产组合的下行二阶损失排序，不改CN坏日门/63窗。动态商品组不能预定每只必买，required为CN；额外核商品组目标、新买、持有/真实替换，fixed必需三商品holding。如果仅仓位压缩/现金较多而无净风险改善，或输无条件、等分与纯CN，不支持条件对冲增量。

5. 固定5万元与T收盘报价的一手缓冲启发式国债核心（经济探索）。基准连续规则raw CN20%/TEN80%、gross1，先按完整Cov63封顶得到u。候选仅当0<uTEN<q时尝试把TEN提高到q，其中q=1.10×(100×当日raw_closeTEN+最低5元+2bps一手名义额)/50000；1.10只是本次收益前固定10%启发式缓冲，资本分母固定50000，不使用实际NAV、不保证次日价格或实际可成交。若单独q TEN预测方差已超Base或q>1，保持u；否则TEN=q，CN取满足同一预测方差的二次不等式上根，并同时限制0<=x<=uCN与x<=1-q；CN日方差A<=1e-28时按线性不等式处理交叉项，若线性系数也<=1e-28则只按上述边界。核有限/非负/gross<=1/完整44Cov63残差。提高TEN、减少CN是新配置，并非对连续20/80向量逐分量只缩小；最终没有超风险预算。先要求q单独可行是保守分支，不是全局最优整数组合。不是全期收益优化，也不读取账户实际NAV；实际整手是否实现由原生账核。matched精确上述连续20/80；fixed全TEN，必要长债强机会成本。CN/TEN都声明holding并核新规则正目标与实际持有，首正目标一手不足可在零账户盲预筛发现，不计N且保留失败；实际始终无核心持仓或参与失格只可能在账户后判断，属于有账失败尝试，必须保留正式登记和100%六项经济复盘，不能从M/R删除。不放宽参与门，必要时另立不同经济探索补足N。AER230-03静态双期限梯形输固定TEN，AER235-02久期费用缓冲未解决静态长债机会成本；此处不择期限、不预测利率，只问昂贵TEN一手在风险封顶后被挤掉时，减少权益来实现债核能否提高资金配置价值。若只是靠更多长债暴露且输纯TEN，不称alpha或更佳替代。

每项必要控制、范围、原始预算和失格处理在收益前共同冻结。所有已生成账户尝试100%正式六项复盘；控制/修复/预筛不计五项。原风险/活动/功效失败继续合法描述性完整比較。没有合格替代保持Base；晋级须走原入口，不用五项数量豁免科学门。

## 精确来源及已读历史

- artifacts/research-sessions/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/source-audit.json SHA ee93449b2bbab881bcfa28ef322c2809a41c1755b4cfa2604fa8f6f9482cf0c9
- artifacts/research-sessions/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/history-readback.json SHA de3914fc61416bd4d5be891748ab0915f72ea0850fcba4537229eb4054f89119
- reports/research-988dee38fadc4c3ea13ef931ea2c4c11/candidates/AER246-03/review.md SHA 4431a54aa7aade1527eaac264bee7865793e9e40cc9b30c373e355489314a8e2
- reports/research-988dee38fadc4c3ea13ef931ea2c4c11/candidates/AER246-04/review.md SHA eff6f861683d0c3acc6bb746c02b8212ed3299c3a12d099d1f469dbb8bb2a2f9
- reports/research-988dee38fadc4c3ea13ef931ea2c4c11/candidates/AER246-05/review.md SHA 696ef3aa086d7f979d08ed6c2a4f4a9fe9662375eed11f34502635c68aadea43
- docs/adaptive-etf-day-night-development.md SHA 1befbe104ad7f951de1c3ba2b5896cf9c4b1698f329fc0ddb819fc2c3d08aeda
- reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-03/review.md SHA 6a1d60baf8ea502118663a1bb81823df6f33f255e1cf50ff2b02d3de8da95f24
- reports/research-1583e8987c014d4fa4baabee11314095/plan.md SHA fd6b9328317f986264f23f4e313b1501749bbc9a269f21c5395147f9afdcfc2c
- reports/research-030dcc16d5c24af19113c098cff714ab/candidates/AER238-05/plan.md SHA f18ad5191b9d1abde6a2453c3b36fcf0b12010d64acb4fb1fdace9a801c91171

父方向v1反馈采用：实时等待阶段保留，04收益前由条件中心化交叉协方差改为真实80/20组合条件下行二阶损失，其余状态/来源/边界明确化；全部在新目标/收益前完成，v1不覆写。代表是A196-02历史准入diagnostic、ActualDailyETF/5万元同交易模型七步回读，不是部署Base账户；此前聊天标签已纠正，不重开代表。Base每日gross另按真实部署provider的现成准备原件核，取消旧G断言本身不作为新资金或经济差异。

真实Base目标gross核验：{"shape": [609, 44], "minimum_gross": 1.0, "maximum_gross": 1.0, "not_equal_one_days": 0}；audit {"path": "D:\\git\\quant-research-aer-ten-20261002-03\\artifacts\\research-sessions\\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\\actual-base-audit.json", "sha256": "c07f53100532800150056ba8aefea0648820a9b7ba1c01dcf29af2ef6196d531"}。
