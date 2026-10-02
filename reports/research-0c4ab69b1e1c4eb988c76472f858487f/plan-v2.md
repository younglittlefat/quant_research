# FIRE70 收益前最终方案草案v2

父审读后的定义供最终收益前核查，尚未生成目标/本轮收益。1历史改进+3独立探索+1灵活独立方向；原02资本实收惩罚无足够经济识别而撤回，原03/05高低价未保留而撤回。旧草案与失败不覆写。来源共同池真实`source-audit-v3.json`，季度来源`quarter-source.parquet`，无排名/目标/收益。母题是净财富、风险及提款现金的可替代价值，Base强制比较。

共同：原100万元空仓、2022-01-04—2025-12-31原969会话/17形成/60交易会话；准入主板历史正实付发行人及511010/511260，50%股票/35%五年债/15%十年债作为本轮冻结配置选择，非永久合同。十股行业最多2，排序各单项原生行业/规模/beta/波动/流动性残差，分数降序、同分代码升序，反向只反主分数而代码同分不变。全载体槽≤14；23k/43k形成整手筛选和原原生next-open/ADV/停牌/税费/8万储备/4%提款不变。每项candidate/control/parent/extra各五场景，reverse普通、真实每日Base五场景，共26角色路径。参照角色只承担以下确切经济意义，不计五新候选。

01 `fcf_downside_weights`：源为原双年弱FCF共同合法池，加形成100股价≤23,000元及native120会话至少90有效日/60实际相邻对。按同池原弱FCF残差选10名，候选和全部控制/反向同名单。每名股票实际目标2.5%—7.5%，合计50%；最小名义2.5万×92%=2.3万元只是形成价保守整手检查，未来开盘与动态资金仍按原账验。十股共同有效日≥60，`L=min(r,0)`，S=L' L/n是未中心化下行二阶矩，非covariance。candidate有界最小w'Sw；control同共同日仅S对角优化；parent等权；extra同日期中心化全日covariance最小化。全部固定SLSQP初始每名0.1、normalized bounds[0.05,0.15]、sum1、ftol1e-10/maxiter1000、1e-10对角ridge。无来源不足/求解失败的经济回退；失败保留并停止该目标路径。reverse同名单同S的负号局部优化，只作固定符号反向诊断，不称全局最大损失。源码`policy.py::solve/risk_weights`。01新规则2022-01-04，独立native close无需amount暖机。共同池等权父不同于原宽池FIRE68父，池差另披露。FIRE50已关闭全日协方差相对对角净收益升级，本候选改损失二阶共同矩而非调旧窗口或边界；全日方法只作强控。

02 `quarter_cash_deficit`：最近可见现金报期≤200自然日，最近四个连续财政季，报告type1同口径CFO与购建长期资产现金累计差分：Q1本年累计；Q2/Q3/Q4减本年紧前一季累计。按当前vendor快照每代码/财政期visible及update_flag最后版本，max(ann,f_ann)下一native交易日可用；全部组成版本自己available≤形成，未来版本不倒填也不回落旧修订。季度购建现金负差保守剔除，不能断言为错误；季度CFO及FCF负值保留。分母是原共同池当前有效年度balance总资产p.end_date，balance可见/available≤形成且年龄≤550；不是最新季度资产。candidate=sum(min(四季度FCF,0))/该年度资产，最高代表负季需求较小；control=sum四季FCF/同资产；extra=min四季FCF/同资产；parent同池原两年度弱FCF。总四季FCF可负，标题与判断只称季度内部现金缺口，不说年度盈余或不可持续融资。是公司内部经营/购建现金时序问题，区别FIRE50/65历史股东已付季度季节。无支付预测或真实分配承诺。零负季产生同分残差，代码最终tie固定。02首形成即可作用。

03 `amount_dispersion`：同120交易会话内原金额CNY*=1000正值并原close/volume一致，排除行动和停牌，≥90有效日/≥60连续对。candidate=-populationVar(A)/mean(A)^2，是`n*HHI−1`完全等价CV²的负值；只称相对金额离散度，不称日期聚集/连续性，顺序不敏感。control=mean(A)，parent=-populationVar(A)，extra=-max(A)/mean(A)即n倍最大单日份额，隔离单个大额日。全角色同日期，候选机制是日间承载尺度稳定性代理，金额不代表深度或资金净流。前两形成各角色包括reverse统一paid_yield残差暖机，2022-07-06新机制。

04 `serial_transmission`：独立native120会话合法close路径，每股≥90有效日/≥60实际相邻交易会话对；缺失后不压缩拼接。left=r[t−1],right=r[t]只用双方有效的真实相邻对，各自均值中心化；candidate=-mean((left−meanleft)*(right−meanright))；control=-0.5*(populationVar(left)+populationVar(right))；parent=sum(right)，extra=-negativeRightCount/pairCount。同配对日期、残差池；度量一阶收益协方差，尺度效应由低方差控隔离。完整持有60会话，不称逐日反转交易利润。无amount门或共同暖机；2022-01-04新规则。

05 `amount_move_alignment`：同03实际合法金额/收益日期，candidate=PearsonCorrelation(log(A),abs(log close return))，人口中心化cov/标准差乘积；任一零方差排除，不填0。control=mean(A)，parent=-mean(abs(r))，extra=-mean(abs(r)/A)精确FIRE69全日比率控制。正相关只表示本股较大价格变动与较大交易金额同期，非方向、资金流或因果承载能力；对log规模、标准化幅度和单个离群日敏感，复盘限制。前两形成共同paid_yield暖机，2022-07-06新机制。

停止：至少五完整实质不同候选、所有有账尝试100%六项经济复盘、原progress整体ready（1872继承验原件），全部角色原NAV/持仓/现金/订单/税费/分配/提款/储备/强卖核算；每非Base按收益前prepare_check目标及receipt SHA核identity并inspect_participation。首完整比較立即复盘后再后四项。全期及各delay实际新规则期分别按原账户切片，不新起账/不新样本外。必要控失败、宏观配置/行业/现金混淆、少数赢家、年度坏段均留；费用加回只描述实际书账，不是零成本反事实。

来源与资格：季度/年度供应商当前修订版未首发PIT，原2019全窗及独立确认未获得，暴露2022—2025仅描述性探索。原native资格函数真值与未运行独立功效分列，目标形成差不是实际成交/发布/功效；Base同时为总体经济价值和正式资格强比较，黄金/每日carry为其原角色，不扩候选授权。NAS/MySQL及异目录回读真实通过、自建stage按实际结束、closeout与原时钟归档后交权，不生产替代。
