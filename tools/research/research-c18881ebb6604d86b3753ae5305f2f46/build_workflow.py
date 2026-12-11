from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[3];RUN='research-c18881ebb6604d86b3753ae5305f2f46';OLD='research-a0c9e431f9484f8e84cace641dbb916e';out=ROOT/'tools/research'/RUN;report=ROOT/'reports'/RUN;report.mkdir(parents=True,exist_ok=True)
models={
 'coloss_budget':('共同下跌风险预算的低相关配置','Keep the exact R60 below-median absolute-correlation selection, divide inverse63-vol scores by 1 plus mean joint-negative-day probability against the other six carriers. Test downside co-loss risk allocation versus exact R60 low_correlation parent.'),
 'path_jackknife':('剔除最大单日上涨的路径选择','Recompute R60 signed path efficiency after removing its single largest positive daily return from both numerator and absolute denominator; above-median selection. Test whether persistent gains survive one-day upside concentration, versus exact R60 path_efficiency parent.'),
 'liquidity_recovery':('价格冲击代理缓和配置','Select recent21 mean(abs(return)/amount_CNY) below prior nonoverlapping63 mean; no return-direction requirement. Test price-change-per-turnover recovery versus reverse and simple absolute-return relief.'),
 'gap_risk':('低隔夜跳空占比配置','Select below-median63 sum(gap_log_return squared)/(sum(gap squared)+sum(intraday squared)); it is squared-component share, not total variance contribution. Full holding account tests discontinuous repricing risk, not intraday-only trading.'),
 'close_vwap':('收盘相对成交均价的持续承接','Select positive63 mean(log(raw_close/(amount_CNY/volume_shares))); test late-session price acceptance versus transaction-weighted daily price proxy, not range location or signed turnover. Full-day inputs known only after close.')}
slots=dict(zip(models,['existing_improvement','existing_improvement','independent_exploration','independent_exploration','flexible']))
s=(ROOT/'tools/research'/OLD/'workflow.py').read_text(encoding='utf8')
a=s.index('MODELS={');b=s.index('\ndef trial_name',a)
history='Read R60 all original reviews by SHA and low-correlation pool correction, Round5/8/56/57/58/59 plans and failures, exact central drawdown/volume/overnight/liquidity/tail/jump/vwap searches, original I20/I22/I29 cards. R60 low_correlation/path_efficiency beat strong parent in return but risk rose; coloss allocation and one-day robustness are new substantive economic changes, not confirmation. Historical coverage incomplete and two old missing cards remain unknown. All classified variant, two improvements/two independent/flexible. R60 failed downside/redundancy tweaks and breadth>=4 are not repeated.'
s=s[:a]+'MODELS='+repr(models)+'\nSLOTS='+repr(slots)+'\nHISTORY='+repr(history)+'\n'+s[b:]
s=s.replace(OLD,RUN).replace('TREND60-','TREND61-').replace('trend60-','trend61-').replace('trend:60:','trend:61:').replace('fresh-trend60','fresh-trend61').replace("==60","==61").replace("'round_number':60","'round_number':61")
s=s.replace("Round60: two R59 substantive improvements, two independent risk/regime mechanisms, one flexible path mechanism. Frozen plan.md,100000CNY full1473-session cohort, >=5 complete comparisons, all backtested reviewed, no production or new OOS.","Round61: two R60 substantive improvements (co-loss risk allocation and one-day concentration robustness), two independent mechanisms (illiquidity recovery and overnight component risk), one flexible close-versus-VWAP mechanism; >=5 complete comparisons and all economic reviews, no new OOS or production change.")
s=s.replace("if model in ('relief_downside','strength_diversity'):","if model in ('coloss_budget','path_jackknife'):")
s=s.replace("{'relief_downside':'TREND59-RELIEF-DIRECTION',\n             'strength_diversity':'TREND59-RELATIVE-STRENGTH'}","{'coloss_budget':'TREND60-LOW-CORRELATION',\n             'path_jackknife':'TREND60-PATH-EFFICIENCY'}")
s=s.replace("if model=='breadth_gate':","if model=='liquidity_recovery':").replace("if model in ('low_correlation','path_efficiency'):","if model in ('liquidity_recovery','gap_risk','close_vwap'):")
s=s.replace('direct_parent is exact R59 parent','direct_parent is exact R60 parent').replace('same target gross then lawful caps','same target gross then lawful caps; liquidity simple removes turnover normalization')
s=s.replace("{'relief_downside':'downside','strength_diversity':'correlation','breadth_gate':'breadth','low_correlation':'correlation','path_efficiency':'path'}[model]","{'coloss_budget':'tail','path_jackknife':'jump','liquidity_recovery':'liquidity','gap_risk':'overnight','close_vwap':'vwap'}[model]")
s=s.replace("reference(report/'plan.md'),provider['entrypoint']","reference(report/'plan.md'),reference(out/'source-units-vwap.json'),provider['entrypoint']")
assert 'relief_downside' not in s and 'strength_diversity' not in s
for name,body in [('workflow.py',s)]:
 p=out/name;assert not p.exists();p.write_text(body,encoding='utf8')
scope={'round_scope':'第61轮补机制证据：默认2已有改进（低相关的共同下跌预算、路径收益单日集中稳健性）＋2独立探索（冲击代理缓和、隔夜风险占比）＋1灵活（收盘相对成交均价）。所有数据已实际核验，固定原1473会话、10万元真实Base和必要强父/简单控制三路径；至少五个不同完整比较、所有有账户尝试100%经济复盘、原科学门与历史暴露保留、NAS回读后结束。无收益后选参或生产变更。'}
p=ROOT/'artifacts/research-sessions'/RUN/'round-scope.json';assert not p.exists();p.write_text(json.dumps(scope,ensure_ascii=False,indent=2),encoding='utf8')
plan='''# 趋势61：收益前固定机制和比较

中央task research-c18881ebb6604d86b3753ae5305f2f46，round61。目标是补机制证据，至少五不同完整比较及所有已有账户复盘后收尾；历史窗口不是新样本外。默认2历史改进、2独立探索、1灵活，不设参数扫描。

已精确storage search并读取R60五项中央经济复盘原件、低相关池差勘误；Round5/8/56/57/58/59相关计划/结果、I20/I22/I29原始卡。I20已有跳跃统计与连续趋势失败，此次单一最大正收益删除是对R60固定路径规则的抗单日集中检验，不重用bipower显著跳跃检测或I09支持集；不称新家族。I29 Amihud用于执行路由，而本次只选择完整持有载体，不改交易时点。Round8成交金额水平倾斜、56隔夜均值、58两时段相关、59偏度均不重跑。历史检索截断/两旧缺件保持未知，全部分类variant。七ETF候选、parent7、parent_corr同池；池差仅相对真实20资产Base，不用错误池差解释同池父。

来源已在公式前核实：七ETF最短137个前置会话，最长本轮需要84收益窗口；OHLC/复权/金额/股数无缺失非正值，amount*1000=元、vol*100=股，A/V均在当日高低范围舍入容差内。V是实际成交股数；A/V只是全日均价代理，不是主动资金流、开盘深度或首发PIT。所有日字段收盘后可知，复权开盘=raw_open*adjusted_close/raw_close。输入保留版本已暴露。

共同cohort 2020-08-13—2026-09-08，1473实际会话，各角色100000元空仓独立起账；不借Base预热。普通5bps滑点T+1、双滑点10bps但佣金不倍增、T+2另独立状态回放；3bps最低5元佣金，100股整手、500元最低单，现金零息。真实Base依中央trend_current_default_family_mix；parent_corr和parent7是未认证强历史参考。固定7ETF为510300、159920、513520、518880、159980、159981、159985。

每20实际会话形成，T闭市可知，最后无次日执行日不形成。选中资产score默认1/sigma63；b_i=.75*min(score_i/sum(score_selected),.25)，故资产上限18.75%、余款现金；完整63收益协方差年化风险v，w=b*min(1,.045/v)。不事后匹配实现波动；设计约束不是用户永久资产偏好。所有载体条件可选，required_instruments=[]；没有机制必需的固定单一ETF，真实选择轮动/持有/订单另核。无缺值填零或上市前填充。

## 五个不同经济假设

1. coloss_budget：保留R60低相关（63日对其他六载体绝对相关均值低于截面中位数）选择；score=1/[sigma63*(1+mean_j mean63(I(r_i<0)*I(r_j<0)))], j排除自己。左尾共同下跌可能被无条件相关掩盖，惩罚共同下跌频率旨在降低父回撤，同时保留净收益；不能仅凭低仓位判有效。直接父精确TREND60-LOW-CORRELATION；目标预检须确认上限后仍有真实差异。它不是重复60相对强势的正相关系数加权。
2. path_jackknife：R60效率E=sum63(r)/sum63(abs(r))改为J=(sum63(r)-m)/(sum63(abs(r))-m)，m=max(0,max63(r))，仅去一个最大正收益日；分母0不选。J高于当期七资产中位数才配置。检验漂移能否不依赖一次暴涨；实际所选资产可能变化，不先挑历史赢家。直接父精确TREND60-PATH-EFFICIENCY，目标是风险改善且净收益不劣；少一次上涨也可能误删真实信息，完整负结果保留。
3. liquidity_recovery：z=abs(r)/A，选mean21(z)<mean63(z.shift21)，无方向门。价格变化/人民币成交额压力下降可能表示承载改善，但也可能只是波动下降。简单控制选择mean21(abs(r))<mean63(abs(r).shift21)，去掉金额归一化；另反向压力上升和同gross无选择。此指标不证明成交价冲击因果或执行容量。
4. gap_risk：g=log(O_adj/P_prev)，h=log(C/O)；Q=sum63(g²)/(sum63(g²)+sum63(h²))，选低于截面中位数的载体。非交易时段大变动难以及时调整，较低Q可能减尾部风险；Q仅两项平方移动占比，不含协方差，不能称总方差贡献。完整持有账户仍承担隔夜，不做纯日内交易；反向选高Q。
5. close_vwap：V=amount_CNY/volume_shares，选mean63(log(C/V))>0。收盘持续高于全日成交均价代理可能反映后段承接，与高低区间位置、昨收方向、隔夜均值不同；时差或尾盘均值回归可以证伪。反向<0及无选择同gross控制；不能声称识别主动买单或按VWAP成交。

所有候选均有真实Base、parent7、parent_corr、cash、no_trend；前两项精确直接父，后三项reverse，liquidity另simple。no_trend先全池按相同定权、风险约束，再缩放到候选目标gross并再次合法限仓；实际风险/现金不保证相同，报告真实差，不宣称因果隔离。simple/reverse/参考不计新候选。全角色普通/费用/延迟必要路径都执行和检查。

## 原评价与停止

原+1pp收益、+0.1 Sharpe、波动回撤不增、压力非负、现金/负控制、ES、切换经济性、至少12有效干预块及80%功效不放宽。目标坐标、形成点、成交干预、活跃收益日、功效分开；来源日数不充独立事件。PIT、容量、未来126日、20日影子与切换照原门计算/保留未执行。只在完成各必要账户后判机制；首候选立即完整经济复盘再下项。若失败，只关闭该固定定义；不能靠邻近阈值/窗口或重复旧cohort重开。五项交付不等于认证研究Base。
'''
p=report/'plan.md';assert not p.exists();p.write_text(plan,encoding='utf8')
print(RUN, list(models))
