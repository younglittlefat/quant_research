from pathlib import Path
import json
from quant_research.adapters.storage import file_hash,read_json,write_json
R=Path.cwd().resolve();C=R/'tools/research/research-988dee38fadc4c3ea13ef931ea2c4c11';A=R/'artifacts/research-sessions/research-988dee38fadc4c3ea13ef931ea2c4c11';D=R/'reports/research-988dee38fadc4c3ea13ef931ea2c4c11'
p=C/'provider.py';s=p.read_text(encoding='utf-8');s=s.replace('if np.clip(v-mid,lo,hi).sum()>1:right=right;left=mid','if np.clip(v-mid,lo,hi).sum()>1:left=mid')
s=s.replace('if accepted is None:accepted=.5\n                delta=abs(desired-accepted);gain=G*delta*abs(diff);cost=nominal_cost([delta,delta],G);updated=delta>ZERO_TOL and gain>cost', 'initial=accepted is None\n                if initial:accepted=.5\n                delta=abs(desired-accepted);gain=G*delta*abs(diff);cost=nominal_cost([delta,delta],G);updated=not initial and delta>ZERO_TOL and gain>cost')
p.write_text(s,encoding='utf-8',newline='\n')
v=(D/'plan-draft-v1.md').read_text(encoding='utf-8')
common='''# AER246 第2/10轮：目标与收益前草案v2

v1保留。本文仍未生成候选目标或查看候选收益。2项已有改进、2项经济探索、1项灵活；全部variant。独立探索是预算语义，不是ledger分类或首创判断。每项deployed真实Base/information/matched/fixed×normal/cost/delay共12账户路径。609日已曝光、5万元空仓、44ETF真实Base、100份整手/3bps且最低5元佣金/普通2bps或压力17bps不利滑点、T+1普通5bps/T+1压力20bps/T+2普通5bps以及12事件/42日/1pp80%功效/PIT/容量/未来252新日确认门保持；不认证或替代。所有角色封顶前同Base名义gross，封顶后各自仓位/现金可能不同。完整44列Cov63独立只向下封顶，不匹配实现风险。首项实际经济复盘后才能运行第二项，N>=5、全部尝试R=M。以下数值零容差收益前固定1e-12，费用名义额<=5万元×1e-12视作零；不扫参数。

1. 六行业配比更新抑制（已有改进）。继承AER245-02六行业/TEN/50%对角收缩/5%-35%最小方差。Cov为十进制日收益的日协方差，未乘252。首次有正S的ready期接受父w*，后续仅当0.5×10×20×S²×(w_old'Cov_tilde w_old-w*'Cov_tilde w*)超过名义目标费用才更新。gamma=10,H=20固定，不再年化。w_old是上次接受的内部配比，没有随市场漂移，不等于实际持仓；并非实际不交易区。此二次风险效用代理只覆盖行业袖，省略TEN交叉协方差，而且名义S及最后cap每日变化；不称全账户效用、可兑现利润或预测收益。费用逐非零变化腿max(5,3bps×50000×S×|Δw|)+2bps名义额，除50000；Δ=0或S=0费用0。共同source缺失回退Base，接受状态保留，S=0不初始化也不更新。matched精确重放AER245-02信息规则，fixed同TEN核、同63ready与availability六行业等权。以真实成交/费用是否下降、三路径净风险收益是否胜必要控制检验，不以代理值宣称成功。

2. 风格误差优势的配比更新抑制（已有改进）。继承AER245-05：截至20日前63日OLS拟合CN对MID/RED，再20日不重叠误差和。差<=1e-12按父相等处理、desired各半；其余70/30。首ready日必须各半，不能同日更新；后续只在G×δ×abs(E_MID-E_RED)>两腿名义费用时接受desired。δ仅MID一腿比例绝对变化，两腿各算一次，非L1再倍乘。历史20日误差能延续到未来是待检验假设，不是预期alpha事实。fallback共同Base且接受状态保留；G=0费用和机会代理0且不更新。matched精确AER245-05信息规则，fixed同83ready各半；压力不改变目标或费用门阈值。真实整手持仓/总费用不等名义目标代理。

3. 三商品的有界近似风险贡献均衡（经济探索）。载体固定159980/159981/159985；63日十进制日Cov，最小化∑[w_i(Covw)_i/(w'Covw)-1/3]^2，simplex且10%-60%。SLSQP确定初值各1/3，ftol1e-12/maxiter300；有限、正对角且最小特征值>1e-12最大特征值，否则三研究角色共同Base。求解失败、权重不合法也共同Base，不静默换算法。保存实际归一化RC残差和触边比例，不称精确ERC。matched逆标准差同10%-60%欧式simplex投影；fixed各1/3。三只当日eligible及完整63真实observed同时满足才准备，任何失格三研究角色共同Base，不替换两只池；原执行日raw volume/价格等资格仍由原生时钟独立核。豆粕2021-12-21中段失格保留，能化前62日失格保留，不填值。execution_codes本身不证明新family准入：当前原fund_daily/fund_adj及基础身份权限回执、原Source_preflight市场档与同合同三载体现成来源已逐SHA核；本项仅用现有经济收益与raw ETF报价，不消费R07指数复制/选约/carry等未准入宏观族。旧I27 ERC及Trend57已做风险预算，本项是现有商品三资产约束与相关性问题变体。

4. 股市坏日的行业一阶损失倒数配置（经济探索）。同TEN核与六行业；63日CN<0日上mean(max(-r_i,0))的倒数，固定零下限1e-8，欧式simplex投影5%-35%。仅单资产条件一阶下行损失，丢弃上涨抵消项，非组合下行风险/共损最小化。matched同阶所有63日均值同投影，fixed同TEN核六行业等权。三研究角色共同要求63真实observed及至少12个CN坏日，否则Base；不只约束信息角色。条件频率/条件均值能否改善实际净风险收益待比较；AER241-01全样本二阶共损失败保留。

5. 正趋势单日集中脆弱性（灵活）。CN/RED双腿完整G；63真实log1p日收益，信息角色仅sum(L)>0且sum(L)-max(L)>0时CN70/RED30，否则30/70；matched仅sum(L)>0，fixed同63ready各半。max是该63日真实最大值；不修改真实收益账。信号差只可能0<sum(L)<=max(L)，目标盲检验真实差异，不为事件数调窗、删2日或扫门限。I199频率家族、I20 bipower连续趋势及Trend61 path_jackknife原失败已读；Trend61三路径输精确父，关闭定义保持。本项不重跑其七资产signed效率截面选择，检验AER CN/RED绝对趋势二元配置是否被单日集中误导；已知机制迁移variant，不首创。如果只改善风险但净收益输raw/fixed，应记权衡或失败。

各项最小证伪：缺真实目标差或必要载体参与不得凑N；有合法比较即完成全部12路径且按原门判断。真实Base、主要机制控制、固定强控制全部进入复盘及原账，不能只胜弱父。窗口、参数、角色、fallback与容差在收益前冻结，收益后不得改。

来源和精确历史原件

'''
h=read_json(A/'history-readback.json');sup=read_json(A/'history-supplement.json');legacy=read_json(A/'exact-legacy-readback.json')
refs=[(A/'source-audit.json'),(A/'partial-source-audit.json'),(A/'history-readback.json'),(A/'history-supplement.json'),(A/'exact-legacy-readback.json')]
common+='\n'.join('- '+str(p.relative_to(R)).replace('\\','/')+' SHA '+file_hash(p) for p in refs)+'\n\n'
common+='AER245-02 review SHA912353c4ddee135d4fa2b74ea5192ca3384c815906b6d837bd174380e1fe8645；AER245-05 SHA8b93a2611b6bc3126e452609c0007d491e90395a81f8c84e0e54f142713aa20e；精确provider-bound SHA354c888afa3fd7787a78f809edd77264b477573195fdf9cc2d15f200e46e338e。全部上轮附录及19原件按history-readback NAS异目录核验，额外A197 SHA65ab505bffdb835579f80b917729b7565fa34f138bd3df5aac26ab8c145d1642、I199 SHA553002ac300d25d45d55d2839f7a034a802a436b9f05387dc07eae4462237875、I20 SHA54e9377171a94e911f4174fe9db4179bbc53c4c33ea7bf5867d5041098fa6f1e、iter77 SHA143da133d4809f963f5a76adae6821163a9eea1e2e4158dd113521c0113062af、AER241-01plan SHAe1757683f05c05c222d14850b1324e554c2c8add5c45e1b5819cc8b8a1bc6c4c/review SHA0fff859eb6977fa102f688c49144383ef50a9ad52bda93824c38ba5eacd7a8a0已全文读。iter77费用缓冲的两个split不稳不能改标签为成功，D01执行外合成结果也不算可执行控制。Trend57 plan SHA300ba0cfb90a966092985942e24346a139692f723288d24ce11739bcf8e23e83及Trend61 plan SHA5ba3be87041b7fb312df6a989eeb5e1c6e3884732cf1003bc99fb0752c59e8b2，Trend61 review SHA'+file_hash(R/'reports/research-c18881ebb6604d86b3753ae5305f2f46/candidates/path_jackknife/review.md')+'已全文读；它们不同账户/cohort，不冒充本轮强账户控制。历史检索有截断和原件未登记缺口，覆盖未知仍未知。\n'
(D/'plan-draft-v2.md').write_text(common,encoding='utf-8',newline='\n')
print(json.dumps({'v2':str(D/'plan-draft-v2.md'),'sha256':file_hash(D/'plan-draft-v2.md'),'candidate_targets_or_returns':False},ensure_ascii=False))