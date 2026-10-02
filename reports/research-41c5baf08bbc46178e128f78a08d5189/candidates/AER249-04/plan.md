# 美国实际利率机会成本的黄金风险袖：收益前冻结计划

treasury.y10_real是美国10年实际年利率百分数，可为负或零；cutoff前最近21个distinct underlying trade_date、available_at合法且有限的发布观测，最新基础日/发布<=10日。delta=最后值-倒数21值，单位百分点pp，不是百分比变化。每t0+20k仅delta<0时GOLD10/TEN90，否则TEN100。matched固定GOLD10/TEN90，gold全GOLD，ten全TEN；各自每日full44Cov风险封顶。GOLD动态new_trade、TEN核心holding，静态holding。A19604美国breakeven映射中国多实物族毛净负，本式特定黄金无息机会成本通道仍为known-family variant，黄金不是中国CPI代理；复制发布值到状态日不增加独立信息。若不胜无条件黄金预算/纯TEN或只靠现金与整手，则关闭实际利率条件实现。

# AER249 第5/10轮收益前最终方向草案v2

五式采用1已有实施改进+4独立探索，均known-family variant。父已审读v1认可问题方向；本v2待最终审读后才生成候选目标或运行候选收益。AER247/248复杂规则多数胜Base仍输低换手强控制，增强固定机会成本必须保留的判断，削弱继续以窗口/阈值变体搜索的理由。

硬约束：真实部署Base同609日/5万元空仓；44收益列Cov63风险封顶、maxgross1、100整手/最低5元；普通5bps/T+1、压力20bps/T+1、延迟5bps/T+2。原12目标/有效事件、42活动日、1pp80%功效、收益风险/Sharpe/PIT/开盘容量/未来252新观察保持。609日全已曝光。Base每日gross全1，未加资本或另设私有gross<=BaseG。

来源层级为合同/收益44、报价42、交集36、全窗预核28，非资产许可缩至28或五式共6只直接交易ETF。正式snapshot entries可用非价量来源，历史文档仅查证入口，精确source原合同和available_at继承。FX/shibor7天，treasury/valuation10天，shares至少20有效同日配对且10天；最新基础日期与发布时间分别查年龄，不用统一10天放宽。返回行数/不同底层日发布数/对齐状态日/形成目标日/原目标事件/有效成交/功效分母分列。

共同ready：完整44收益63 finite、当日Base正权重及本式全部ETF observed63、本式ETF当日eligible，及本式上述源形成条件；不足所有机制控制回退同Base。首共同ready t0，之后每t0+20k相位；scheduled失败pending、下个ready补选且保持相位，回退保留内部状态。01首个估计权重不重估；matched保持旧rolling pending与参与声明。非价格来源截至23:59的保守可用时点合法，但供应商留存修订版并不证明首发PIT/完整历史修订，容量/未来确认仍缺。

固定角色提前holding声明，动态需实际新买、持仓与轮选组核验；无序篮子变动与权重/主导变动分别计，不把排序交换当集合变化或独立事件。执行政策按最近3个实际成交日期反向小单冷却，非3连续会话；TEN正目标整手取零按实际openNAV/rawprice逐日核。90/10事前是合理可实现预算探索，仍不保证全部路径持有，不修改执行引擎/资本/门槛。