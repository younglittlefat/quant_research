# AER237：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. 20bps total comprises proportional 3bps commission or CNY5 minimum, plus 17bps adverse slippage; actual account fees respect order notional and lots. All 44 return-library columns must be finite in the actual 63-session risk window, with ten actually used mechanism source carriers and active Base instruments observed; otherwise Base fallback. Retained current-vintage daily ETF returns/quotes are available at T close, but first-publication PIT and exact opening order-book depth remain uncertified. ETF dispersion, return rank and volatility are observed proxies rather than independent sector cash flows, executable spreads or macro yields. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts differ from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 行业分化时只持价格领先的两只行业ETF

AER236-03在行业分化时切入六只等权篮子虽胜固定篮子，却三情景未持续胜真实Base且行业亏损和高现金使机制解释不足。若分化代表有方向的行业获利扩散，只持过去20日价格总回报领先的两只，可能避免等权持有落后行业；也可能追涨且集中风险。

沿AER236-03同一六行业日收益横截面总体标准差判据：最近20日均值严格高于之前43日均值时，候选以过去20日累计总回报排序、代码升序破同分，仅持前两只行业各50%；否则全持159919。精确直接父同状态切入六行业各1/6，否则159919。两角色逐日乘真实Base总目标，独立受完整44资产近63日协方差上限只向下缩放；T收盘定信号、T+1/T+2原始开盘执行。当前窗口全部六行业可作赢家但事前不要求每只均入选，复盘另核组内真实新买与切换。

历史应用：AER236-03对固定六行业篮子普通/成本/延迟+3.668/+2.872/+1.185pp，但对Base普通-2.903pp，217篮子日的行业贡献弱。此项保留分化进入条件却实质改变被动等权为分化期间的相对赢家集中，直接父在matched重放；AER236-03原固定篮子三情景账户及SHA作为已验历史机会成本，收益前不新增同候选trial。若收益只来自行业暴露/现金/少交易，不能归因于排序。

## 仅在下行风险分离时离散调整宽基与红利

AER236-04逐日逆下行RMS连续配权已实施，但普通/成本/延迟均输固定各半且交易费略高。若只有两腿下行损失显著分离才重新分配，而相近时保持各半，可减少噪声调整；阈值也可能遗漏真正风险变化。

T收盘用159919和510880近63日日总收益求sqrt(mean(min(r,0)^2))。较大值/较小值严格超过1.5时，低下行腿75%、高下行腿25%；否则两腿各50%。精确直接父为AER236-04同63日下行RMS倒数连续归一权重。两者乘Base总目标、44资产近63日协方差仅向下封顶，分别按原整手与费用成交。此项改变决策动作从连续微调为风险差显著时的离散保护，不把阈值扫描作独立机制；事前固定1.5与75/25，不随后验调整。

历史应用：AER236-04普通/成本/延迟比固定各半-0.229/-0.413/-0.041pp，普通候选92笔与949.83元、固定各半90笔与922.31元；宽基比红利实际权重稍高且贡献差不利。此项以直接父matched检验风险分离后行动，前轮固定各半原生三情景为已核强机会成本。只看规则触发、目标、订单、持有及费用，不能把状态日数当独立功效。

## 宽基与红利相对价格回归

宽基与红利代表不同权益风格，20日相对价格落后者可能在资金风格回归时补涨；持续基本面差异也可能令逆势持有继续落后。该价格回归命题不同于AER236-04的下行风险预算。

T收盘分别计算159919与510880近20个已知交易日总回报累乘减1，全持较低者（同分持159919）；必要强控制固定全持510880红利，因历史红利优势是最大的可投资机会成本。候选和控制乘Base当日总目标，再按44资产63日协方差独立仅向下封顶；两风格候选需真实新买及主导切换，控制按holding审计。历史固定各半原生账户仅为补充暴露参照。

历史应用：AER232-04成长/红利低波选择普通胜各半，却不能排除固定全红利；AER233-01已把全红利设为必要控制并未证明连续协方差配置胜它。此项换成159919宽基与红利的相对价格回归，不使用波动排序或下行RMS；固定红利直接进入本次matched，避免收益后才补强参照。已有成交和风格贡献不证明价格回归因果。

## 宽基短期波动加速时退出至十年国债

若宽基最近20日的收益波动高于此前43日，新增不确定性或先伤害权益风险承担；持十年国债可能保护资本。但波动上升也可伴随反弹，国债久期及频繁切换的机会成本可能更大。

T收盘对159919总收益算最近20日与此前43日总体标准差；最近20日严格更高时全持511260，反之全持159919。必要简单强参照为固定511260，直接检验退出权益是否优于可投资国债；AER236-05原固定十年债同口径账户也可按SHA历史回读。两角色乘Base总目标并各自受44资产63日协方差向下封顶，候选须两腿真实new_trade。此为波动加速状态而非AER221-05月界配置或AER222-01债券自身回撤现金缓冲。

历史应用：AER221-05按已知月界调股债、AER222-01按债券自身回撤减现金，二者不是宽基短长波动变化。AER236-05与固定十年债的对比说明债券静持机会成本高，故本次事前直接以固定长债matched，而不把波动状态日或债券选择日说成已赚收益。新信号只取既有已知ETF价格，不观测真实不确定性或资金流。

## 十年债长短期同跌时改持五年债

AER236-05追逐五年/十年相对63日涨幅引起58次主导切换和较高交易费，三情景输固定十年债。只有十年债本身20日与63日价格回报同时为负时才缩短久期，可能把避险动作限定在长债弱势；也可能错过反弹且仍付频繁费用。

T收盘用511260十年国债ETF已发生的最近20日及63日日总回报各自累乘减1；两者都严格为负时全持511010五年债，否则全持511260十年债。必要强参照固定全持511260。候选和控制乘真实Base目标总仓，再分别按44资产63日协方差仅向下封顶；原生100份整手、最低5元佣金、T+1/T+2。两债候选均须真实new_trade，不把只是持有算作新交易。

历史应用：AER236-05相对强弱选择三情景对固定十年债-2.626/-8.690/-2.354pp、普通131笔/2698.37元对静态15笔/212元；AER222-01债券回撤改现金也未胜静态长债。本项不换只看63日排名或减现金，测试长债自身短长同跌时的期限保护，并事前固定全长债为matched；旧AER236-05作为已暴露历史父原账，不把同窗口改善追认为OOS。
