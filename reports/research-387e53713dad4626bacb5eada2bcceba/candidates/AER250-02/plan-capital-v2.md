# Base与黄金的资本可行边际分散：收益前资本修订

每T完整44Cov63为S，真实当前Base b，黄金单位g；vb=b'Sb、vg=g'Sg、c=b'Sg。candidate a=clip((vb-c)/(vb+vg-2c),0,1)，分母<=1e-28保持Base；raw=(1-a)b+a*g。主matched只将cross c设0，保留完整vb（Base内部协方差不变），a0=vb/(vb+vg)，分母<=1e-28保持Base；固定fixed=(b+g)/2、gold全gold、ten全ten。各自最终以真实S独立向下封顶至Base风险，不使用共同mincap、不加相关符号门。 资本修订（同一候选、原零账失败保留）：当前609 Base GOLD原份额全0，已核actual-base-targets。k=(100*当日已知raw_closeGOLD+5)/50000，v(a)=(1-a)^2vb+a^2vg+2a(1-a)c；f为原真实S risk_cap。可行F={0}∪{a∈[k,1]:v(a)>1e-28且a*f(a)>=k}；vb>1e-28时非零等价Q(a)=[vb-k²(vb+vg-2c)]a²−2k²(c-vb)a−k²vb>=0。解析实根划区间，candidate在各闭可行区间clamp真实GMV最优a*、与0按真实v严格比较；matched在同最终真实S可行集clamp cross=0的a0、与0按h=(1-a)^2vb+a²vg比较。同分保持0；vb<=阈值、空可行集、非有限根保持0。选解再原risk_cap核非零黄金>=k，只允许1e-14机器数值容差，退化则Base且审计明示。真实candidate最小含0所以非零方差<=vb、理论f=1；matched真实cap后仍须同可行集。fixed Base/gold各半及gold/TEN原controls不变。k只T-close固定初始资本，非未来NAV/开盘保证，首正与原三景真实new_trade独立。

真实Base在权益时期集中于共同风险、在国债时期久期占优，黄金的边际协动而非单体低波可能给当前组合提供资本分散；相关不稳定或削掉有效Base风险溢价会反证。

AER226-01已有二元GMV仅负相关分支、非负相关低波并以固定159919/gold为对象；AER220-06已有独立四腿GMV。这里是每日动态Base组合+gold的无符号门投影，保留GMV为已知家族variant，不把公式算法叫新颖。父原SHA及两种简单固定机会成本保留。 已读AER245-01持续gold原plan：保TEN、非TEN袖的30%换gold；本项把每日整个Base作为一个投资组合，与gold解析投影，TEN-only也允许分散，与其风险袖替换问题实质不同，但仍已知GMV/configuration variant。 已精确读AER247-05 CN20/TEN80一手启发式（零目标差），本项Base/gold连续GMV原首正极小，按含0的最终cap可行集求解而非强行提高TEN预算。修复不另计N。

父已实际审读并批准最终目标可行集、退化处理；原计划/原provider/原零账户lot失败保留，此时尚无02账户或收益。
