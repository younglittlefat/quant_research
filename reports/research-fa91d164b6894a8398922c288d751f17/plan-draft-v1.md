# AER252 五问题完整草案v1（待父方向反馈）

本批第8/10、中央AER252；2已有改进+2独立辨识探索+1灵活候选，五个不同问题均known-family variant。固定角色和父/机制控制均收益前确定。609日2021-07-01至2023-12-29、50000空仓、44列完整63Cov/maxgross1、100份整手/最低5元；normal5bpsT+1、cost20bpsT+1(3bps比例佣金与最低5元取高+17bps滑点)、delay5bpsT+2。真实Base各609日gross=1，不虚构现金。共同风险ready为完整44收益63finite+当日Base正权重及本式SOURCE_CODES observed63且当日eligible；每式全部角色共享源及riskfallback。固定比例事前各半或单腿，不按全期风险配对。原12事件/42活动/1pp80%功效、收益+1pp/Sharpe+.1/风险不增、首发PIT/容量/独立未来确认门原样保留，四比较activity/difference/power与收益门分列，return_gap是最大单日绝对差门。所有609日已曝光，只是历史开发。动态声明optionalpublicnone，私有核两腿真实新买/实持/切换；若机制未实现不得计N。全部源码/roles/kinds分析映射首账前QA。

PB/PE仅代数代理及两组成控制；rqye构成非外生、分子only控制；周转只问净载体选择、raw单位链及同底层日期。原AER24504零账与04R有账严格分开。

## 1. 保留内地预算的Base构成时间分散

DOM事前固定510300沪深300/510500中证500/512100中证1000/510880红利/515000科技（SH），不是44池完整分类。每日b为真实Base44权重，d=sumDOM b。最近截至T的20个官方Base形成日分别在d_s>0时p_s=b_DOM,s/d_s；必须20日均d_s>0，否则所有角色共同回退真实Base。information保当日d及非DOM逐资产权重不变，把DOM分配为d*mean20(p_s)。matched精确b；compress把当日d全配510300，精确AER251-01机制；equal把当日d各1/5；fixed_cn全510300；ten全511260。每日变动，不使用20日重选时钟。各raw在同完整44Cov63 Basevariance上限仅向下缩放，matched结果等于真实Base。

假设：AER251-01压缩失去红利/科技等贡献而省费不足；时间平均保留既有风格集合、避免当日选择集中，可能改善配置损伤。不会按实现赢家决定DOM或权重，仍可能滞后有效风格轮换。收益和费用/现金同时变，不能因费用下降认定纯执行优势。

历史：AER251-01将五DOM压缩至一宽基，matched=Base，三景输Base；原经济附注显示科技/红利机会成本和风险cap现金不一致。本式保当日DOM预算和非DOM，增加过往20日构成记忆而不撤选择层；equal隔离时间平均与简单风格分散，compress为精确直接父。属于已有配置实施家族variant，五有界检索不证明新颖性。

证伪：对Base/精确compress/equal三景不稳或无真实DOM配置变化则关闭本实现；费用、现金及科技/红利贡献分别核。最小重开仅需独立未曝光Base决策与同风格报价验证该预定记忆规则，不以历史改窗口。

## 2. 同源指数PB与PE_TTM代数比变化的跨规模配置

000300/000905各最近21个不同已知底层日，PE_TTM/PB正finite，最新基础/发布年龄各<=10天。u_i=log[(PB/PE_TTM)_latest/(PB/PE_TTM)_20obsago]，选较高者全配对应CN159919或MID159922；matched为log[(1/PE_TTM)_latest/(1/PE_TTM)_20obsago]较高者；pb_only为log(PB_latest/PB_20obsago)较高者。每腿内部变化先消除永久水平差，不跨指数直接比PB/PE水平；仍未证明聚合口径严格一致、成分或价格完全剔除。fixed两腿各半、cn/mid/ten全单腿。共同ready首日t0，每t0+20k重选；同分代码升序、分数负仍排序，缺值不跳过后拼窗口，所有角色共同Basefallback并保持pending相位。

假设：已知估值组成的相对变化可能包含盈利/账面与价格权重变化组合，对大小盘载体选择有净价值；称代数比代理，不能称真实ROE、预期盈利、外生质量信息。PE及PB单组成控制检验相对改善是否仅其一机械分量。

历史：A196-03 PB同行业重估的正毛主动不能排除价值/行业beta，AER249-02盈利收益率20斜率TEN90仍输Base/固定。此式同时用PB与PE的同腿变化、跨规模全原G而非反转旧控制/微改阈值；包含结构差限制和两组成控制，仍known valuation family variant。

证伪：若净三景不胜PE/PB组成及固定配置，或仅静态偏向一腿、真实轮选新买不发生，关闭此组成比实现；相对控制改善也不等于真实盈利能力证明。最小重开需可比聚合分母或独立首发成分/财报与未曝光区间，先不加新数据平台。

## 3. 融资融券金额构成变化的宽基与红利选择

全国冻结margin最近21个不同已知底层日，rzye>0、rqye>=0，rzmre/rzche finite，最新基础/发布年龄各<=10天。q_s=rqye_s/(rzye_s+rqye_s)，dq=q_latest-q_20obsago；dq>0选RED510880，否则CN159919。matched用sum最近20(rzmre-rzche)/latest_rzye>0选CN否则RED；short_only仅rqye_latest-rqye_20obsago>0选RED否则CN。fixed两腿各半、cn/red/ten单腿。20日共同ready相位、缺值共同Basefallback，符号零按否则处理。构成可因融资分母缩减或融券分子增加，short_only把分母解释与融券余额方向区分，未作外生冲击判断。

假设：融券相对融资金额占比上升或反映风险偏好下降，本式检验转到红利载体是否有净配置价值；红利并不保证低风险/保险，该映射只是预先可证伪的行为假设。全国余额不等于目标ETF资金流、份额或特定融券限制。

历史：A196-06净融资流增长财务杠杆配置有正毛主动仍无法排除金融敞口；AER250-03银行地产SHIBOR反向只是旧控制。本式研究金额构成、选宽基/红利而非换净融资流符号；netfin与short_only为必要解释控制，known funding family variant。

证伪：dq选择不能胜净融资流/分子only/固定强配置，或缺少真实CN与RED新买/实持/切换，关闭本实现；不把分母推动称外生融券约束。最小重开须独立未曝光余额组成与可验证载体风险机制，原净账户失败不以理论故事豁免。

## 4. PMI首发月变化引导钢铁与医药配置

T23:59最新两个相邻月份首发PMI记录，两值finite、最新available年龄<=100calendar天、release_at<=available_at<=cutoff。delta=PMI_latest-PMI_previous，>0全STEEL515210否则MED512170；matched latestPMI>=50钢铁否则医药。两动态角色仅新月份首次可知且共同riskready更新；若月更新日risk失效，下一ready补更新，缺源全部共同Basefallback。fixed各半、steel/med/ten单腿。不是20日调参，不填被缺月；PMI点差不是标准化意外/未来利润预测。

假设：A196-05水平映射可能滞后价格及利润周期；首发月变化检验方向加速相对水平是否更适于同明确周期/防御两载体。钢铁与医药暴露/景气传递并非均一，现金和整手仍可能主导。

历史：A196-05以PMI相对50全行业打分四景门失败，本式正视其利润不同步反解释，对同双载体直接比较月变化与水平和固定；宏观家族变体，非学术首创，不能把32可知月份/609对齐日写独立干预。

证伪：对同level/固定/单腿三景不持续支持或实际行业切换不足，关闭月变化实现；真实source_month变化、原目标事件、filled新买/持仓切换与功效分列。最小重开是独立未曝光初值PMI与行业价格区间，不收益后换PMI阈值。

## 5. 相同沪深300指数双ETF份额周转的载体选择

CN159919与BROAD510300均沪深300。T23:59取两腿共同最近20个不同底层日，每日已知总份额（shares单位万份）与同底层日raw_volume（100份一手、未单位换算）配对，均positivefinite，最新共同基础及每腿发布年龄<=10天。tau_i=mean20(raw_volume_i*100/(total_share_i*10000))；information选较低tau的载体。matched同共同20日mean raw_volume较低者；size_only mean total_share较高者。fixed各半、cn/broad/ten单腿。首ready t0+20k重选，同分代码升序；共同缺值回退Base，绝不使用T份额配T-1volume或调整flow_fraction。两腿本窗无份额split行动，若未来发生按当时单位核不能二次调整流。

假设：同指数下，较低已交易份额比例可能对应更稳定的持有人周转状态，对现金/整手/跟踪等综合净载体路径有价值。该比率不测spread/impact、不代表一级净申购；原固定bps净账户只能证伪载体选择价值，不能认证真实执行滑点下降。volume和size_only分开单位规模与周转比的排序。

历史：AER240-02同指数成交额扩张分仓及AER245-04R六行业价格活动/金额代理均属已知活动家族；04现金原定义零账户退出与04R分开。本项两同指数只问份额分母后的周转选择，并以成交量/份额规模剥离控制；不能称全新流动性信号。AER251-03份额价格残差用83区间且大小盘，与本同指数level周转不同。

证伪：若不胜volume/size_only/固定或选择只静态倾向大基金，不支持周转载体选择，仍完整复盘负结果；真实两腿新买、持仓、切换预定检查。最小重开需未曝光同单位份额/行情，若要研究滑点另需真实成交成本证据，本轮无此主张。

来源证据：[{"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\source-restoration.json", "sha256": "c5288fdcc29b468c70baf888d578f079f23c1792b1db82aae29e78d603c3e2f4"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\draft-source-audit.json", "sha256": "63145332cfa5dcac628fa5e4ed2596115024addd877c94caac0c9fafd7853174"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\precise-source-audit-v2.json", "sha256": "80024618556b2cebe5c3b47589ca324783aceebf0bd30e13f919e4c976bab898"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\unit-identity-audit-v3.json", "sha256": "3284be1a23ce2e773e11d5c1fd2f772b6166370d1941009b3ebe618a92ccfc0d"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\actual-base-audit.json", "sha256": "9b26914182ec4aeb87c67f66b84055721c5c0693dac55911b6cf40f5760aad3b"}]
历史NAS原件：{"path": "D:\\git\\quant-research-aer-ten-20261002-08\\artifacts\\research-sessions\\research-fa91d164b6894a8398922c288d751f17\\history-readback-v2.json", "sha256": "081f1c3bfadfbf782506d301c78549b73b9a76c15665791fd85ab048c1ff4704"}
首次错误源及日志保留：history.py / history.stderr.txt / history.command.json；v2只复用五查询并纠正不存在原04 review路径。
