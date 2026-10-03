# AER245：目标与收益前方向修订 v2

本版没有形成任何候选目标或候选收益。v1原字节SHA e065ee44d0c7e50f2349afe00785e1dea530605483ee6ba81387e3a6da700945 保留。收到父反馈后已结束waiting_parent_direction实际span，当前为自主reading/修订。真实Base、50000元、合同44列、609日已曝光窗口及原科学门不变。分类为2历史变体、商品配置既有家族变体、分配现金探索、风格估计探索；不声称学术或全历史新颖。

1. **历史变体：有风险袖时持续黄金分散，去除条件协方差择时。** 经济问题是AER240-01在负协方差日才替换30%非TEN袖，限制分散可用日；本项问在保留部署TEN核心时，条件择时是否值得其资产机会成本。令b为当期真实Base向量，G=sum(b),B=b[TEN],S=G-B。候选始终令TEN=B、所有其他b_i乘0.7、GOLD再加0.3S；b中原GOLD也先乘0.7。S=0时没有黄金叠加，持续不表示全时段有黄金。matched为精确AER240-01 information（同负cov条件、同来源ready、同各自Base cap），不是其AER239-04 matched。两者各自完整44 Cov63仅向下封顶，真实Base独立比较。原AER240-01及AER241-03固定股金半仓旧账作已曝光历史参照，后者资产结构不同不能称同目标控制。若候选不能在三情景改善父与Base的净收益/风险或费用、黄金未实际实现，则这个去择时实现失败；不把新增黄金日当功效。保TEN是为了只改变直接父的择时，不是合同要求。

2. **历史估计器变体：六行业Cov固定50%对角收缩。** 保留AER240-04同六行业(512480/512880/512800/512660/159928/512170)、Base TEN核心、5%到35%边界和等权初值；Cov_tilde=0.5Cov+0.5diag(Cov)，SLSQP最小w'Cov_tilde w、sum w=1；matched精确AER240-04 information普通Cov，双方最终44普通Cov对Base分别下封顶。旧AER240-04 matched同核心六行业等权的三个原账户在收益前按NAS SHA恢复，作为强机会成本参照。分别审内部6权变化与最终44 cap、现金和费用，不预言收缩必降风险/换手。旧父三情景均输Base；AER241-01换下行矩阵不证明此收缩有效。所有六只及TEN事前holding角色，但另核六行业真实new buys/holding/篮子与主导切换。保TEN限定估计器边际问题。不能同时支持精确父、等权参照和Base风险费用/净值的结果不支持替代。

3. **既有商品权益家族配置变体：有色期货与有色股票的相对定价。** 用完整G配置159980(有色期货)和512400(有色股票)，不保TEN，避免把问题压成零风险袖；仍相同Base G、各自Cov63下封顶，不能解释为同实现风险或分散替代的边际因果。对截至T的83日，前63日训练 y=股票r、x=期货r，beta=sum((x-xbar)(y-ybar))/sum((x-xbar)^2)，alpha=ybar-beta*xbar；随后严格不重叠20日已观察e=y-alpha-beta*x，E=sum(e)。若E<0且期货随后20日复利收益>0，股票/期货70/30，否则30/70；beta零方差或缺值时双方退真实Base，严格同分E=0走else。matched固定两者各半，用同83日ready和各自风险cap。这只是过去估计关系后的相对价格缺口/残差配置假设，不证实因果传导或领先。查AER227-05(期货信息买股票、三情景输自身趋势)、AER228-01(同信号直接期货)、228-03/229-01的粗代理及身份勘误；不同实持/残差公式不反转旧负先验。固定各半可识别择时/份额总增量，但不能单独隔离beta作用。若两只无实际new_trade/持有/份额偏好切换或三情景净收益风险不足，失败。

4. **来源条件探索：已实现ETF现金分配相对下行风险。** 510880/159919完整G双资产配置，避免少数非TEN袖无法回答现金配置。已核609行cash/split无missing，两只split恒1；RED实际除息2022-01-17现金0.086、2023-01-16现金0.138，CN2021-09-13现金0.07元/旧份。用截至T最近252日的sum(cash_per_old_share)/当日raw_close，再除最近63日min(r,0)平方均值平方根d。不是底层成分股yield、公告前时钟或到账证明。总收益源已含除息现金，信号现金不再叠加到收益。当前split=1可直接求和；任何未来非1或missing须停止/退Base，不猜单位。双方有252warmup，否则Base；Y=0时score=0（即使d=0）；Y>0且d=0时score=+inf；同分或双方0各半，否则高者70/低者30。matched固定各半并用同252ready及Base cap。I89/I128属于底层股息估值输入不可替代；I84/I112净息收益/blackout、A211公告登记前需求均不是本已实现现金政策分配公式，失败与缺口保留。若冻结后盲目标发现只恒定偏同一方、无法独立可证伪状态，则零账户退出、不计N，按已核来源另提实质经济问题并仅回报改变公式；不为数量跑静态伪信号。

5. **风格估计探索：超出先前市场beta估计的20日表现延续。** 完整G配置MID510500和RED510880；对各自y，以CN159919为x，在截至信号20日前的63日训练带截距alpha/beta，再对随后20日求样本外误差E=sum(y-alpha-beta*x)。E_MID>E_RED则MID70/RED30，反之30/70，同分(差绝对值<=1e-12)各半。训练63日与信号20日严格不重叠，训练残差和为0不影响后20日样本外误差；这种误差包含beta变化/alpha估计噪声，不称已剥尽市场风险。零x方差/缺值两角色退Base。主要matched按相同20日复利原始收益排序同70/30、同分各半；本项之外事前另冻结一个纯控制比较：同candidate对固定MID/RED各半、同83日ready与cap，作为低换手机会成本，属于同一候选第二必要比较，不增N，所有有账比较正式复盘（最终预期N=5/M=R=6）。若04退出，其新候选另冻结后仍N>=5。旧AER239-05是MID/CN正向20日领先，不是这个MID/RED原父；仅用负先验，不冒称新家族或精确父。三情景对原始动量/固定各半/Base风险净收益不能持续支持时失败，更多事件不豁免原power。

父反馈处理：采纳01替换，v1连续绝对trackingloss沿线为(1-alpha)常数，fees/50000为回报单位但分段线性/最低费跳跃且前期目标不是当前漂移持仓，1001网格不是全局连续精确解；因此不执行、不制造lambda。采纳02 estimatorvariant不保证降风险；03降级相对定价并补精确旧原文；04来源先裁决、总收益不双计现金；05修正同窗含截距OLS残差求和退化。原v1数学与表达错误保留，可见时点均在候选目标/收益前。

来源审计路径 artifacts/research-sessions/research-82363f2af56c47d2acab6975598d0ac5/source-audit.json；补充分红单位和源事件 distribution-source-decision.json。44收益列、36有报价、实际chosen eligible609/observed609有限载体不同口径。精确原件：return cb019d30cf9a8582987b08d3a7ee0308627c4af072757441b9a8cd492b91bfac；observed 1ada2502dd0071ae730f3b787c806c43369646c3720de207fd7dc16e583edb9b；identity f39c63db4600debbe25dd4d8f9b1859efdf32715d34510226bca58e2d21226ff。history-readback-v2.json记录29/30原NAS通过、base-review GitSHA e501801dd19cf926c0ec895f50c41f412a269956c6b215d13d10444d1b4c5858未登记与新增原件逐件SHA/回读。first-publication PIT/opening depth及历史目标/完整当前部署等价未修复。

来源/历史阶段接近30分钟继续理由：新报价使用全部36既有快照而非上批14子集，代表七步已完成、不重算；已收到父反馈，剩余为上述来源条件与必要控制身份及v2审读，不扩大检索证明新颖。

## 精确补充历史原件
- D:\git\quant-research-aer-ten-20261002-01\reports\aer-rebalance-friction-review.md SHA 8eb89ccd6dd6bc965482dfa09a3e1f32354c10ba88c5e002c1b62c317287149f NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\aer-dividend-history-review.md SHA e147610d60b5f249db730f15ea9bb96ae6f1e3da21776fe848f6c7db18375d07 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\aer-announced-cash-review.md SHA 06be842a166023df2c40a437a39baf7106153705f01fd097ea15da71946d876c NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-01\plan.md SHA 2afc6e52fdb125c45aa9f649cecf614e3ae5c7998a4016e29ee02959f855050b NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-01\review.md SHA b26a60dabf1595816d17918011adec389ac517738cc2dc9b4395eaeb5e5bb611 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-01\result-reference.json SHA ff9e40f1ff6427f4f889a4b74760b496d331f0ad43c3997704841e9ce76ac419 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-04\plan.md SHA e6d6726dc841d22351ef30753c700b7dbbfdbd3ad073fa1cdce893b5193ff63e NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-04\review.md SHA ee46c4c918aa635defa3a882a9cbe52f07898f46dae700f34c0f73498cc2b4c6 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-e49bca5b589040df93b7605390b0ad6f\candidates\AER240-04\result-reference.json SHA 274620bac7d683863cf3ed7f642750db0d35a67325e51b2aebc4eaa7cca11a42 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-01\plan.md SHA e1757683f05c05c222d14850b1324e554c2c8add5c45e1b5819cc8b8a1bc6c4c NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-01\review.md SHA 0fff859eb6977fa102f688c49144383ef50a9ad52bda93824c38ba5eacd7a8a0 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-01\result-reference.json SHA 0433ac464f6091e67524239feb01896e0a518acdae392c1723e6571ae8123cfa NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-03\plan.md SHA db11d3e52ca8f84bdc92d150ae0af2bfd650a9c0373435fa8ad417015fc29ae8 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-03\review.md SHA c3bc7b2dcdeb1484498b59f7edcae96466bc5f4f946b5bf827b904f45bf6cee9 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a0fb832845a44cfcad8f14e8856aaf9e\candidates\AER241-03\result-reference.json SHA 5aef2bbb38bfad7493ecb2299d43d8065f7bb5796ea485c8d9e5152437ac0ed6 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-c2994209c37f41c9a99f1aba3e47c66f\candidates\AER227-05\plan.md SHA 9809077fc97c4a52bdbbb60ce3b3ce9df15dad45712712ecf282f4fc3ef29a20 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-c2994209c37f41c9a99f1aba3e47c66f\candidates\AER227-05\review.md SHA 04872828fa6446cd7322fc9a8bc40d3a626fc78ff97a60946fed23533f36afa5 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-c2994209c37f41c9a99f1aba3e47c66f\candidates\AER227-05\result-reference.json SHA 16c6c7510f357cf81915175c5b80d0dbb5366e55743ea4aac37db6859947f5f0 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-01\plan.md SHA df4b5dcd50e53a0d84e0979a50901ab36390b3f85271242843d534475da4a7d1 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-01\review.md SHA fd51a118d60a646ceb480af5215496fc1ad37e9eb1cc82e6bc018a65028a3742 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-01\result-reference.json SHA b3b10014d78e600d94398c4ff0b8b12d46b9cca91fb07eb4f58cfa17d7170c26 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-03\plan.md SHA c94ff96120d16d86543c978556984b46fcf1e52d13cc9adeedacf11aee791166 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-03\review.md SHA 141ebd63bebb2e1243a169ba06181b55ac527233aa6c298d896f12b837d81f67 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d0cdf2d5405b44b0bc19731a2ddba6c7\candidates\AER228-03\result-reference.json SHA a7c51cf399813d21ea0b95f02eb60d4732dec1975a35cac731163c503e704e25 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a106f68803e04539a94e9e67f2021f95\candidates\AER229-01\plan.md SHA 817d9ad651af2d42e6bd0244d007b4ad60db611b0951195661d485c467fa1898 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a106f68803e04539a94e9e67f2021f95\candidates\AER229-01\review.md SHA 3b328e112c9bd0f3dc5b2a5c5c7f45c36ae9067ec53404ecbc150f7a9d4e8f2b NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-a106f68803e04539a94e9e67f2021f95\candidates\AER229-01\result-reference.json SHA 929955dee860c164362353f01c4bea91810e5b78d4e11766c2f9f47008faf42b NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d7b0812e5f544f8b8b2f8082bfcf3264\candidates\AER239-05\plan.md SHA 16b1b64cdef423167b16ca1cf491a73f6c60010ee0a9561b2217389bb9594ff0 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d7b0812e5f544f8b8b2f8082bfcf3264\candidates\AER239-05\review.md SHA 712179ba567fe6abf12a876847e3f15b68527dca4012ca0ca3caefe46edcb465 NAS=True
- D:\git\quant-research-aer-ten-20261002-01\reports\research-d7b0812e5f544f8b8b2f8082bfcf3264\candidates\AER239-05\result-reference.json SHA 6e0e0d06584f0bc9c0adf46918a2ed57a99a3c2b5a244534b8f0e7af5aa4b1a1 NAS=True
