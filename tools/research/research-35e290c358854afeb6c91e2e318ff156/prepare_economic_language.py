from common import *
p=CODE/'analyze_v2.py';s=p.read_text(encoding='utf8');needle="最小重开须先满足原目标/有效12事件、42活动、1pp80%功效、收益+1pp/Sharpe+0.1/风险不增，再补首发PIT/开盘容量与未来预登记252新日；不能扫已曝光窗阈值。";s=s.replace(needle,'正式晋级仍需原目标/有效12事件、42活动、1pp80%功效、收益/Sharpe/风险及PIT/容量/未来确认，但不把晋级门当新假设探索前置。')
pos=s.index(" native=audit['native_scenarios']")
s=s[:pos]+''' economic_check={P.KINDS[0]:'原始预算、风格贡献与cap/cash须分开看，见首项父校准附注。',P.KINDS[1]:'最小经济区分检查是只在实际更新行比较所采用raw的预测分散率、同时净贡献/费用及44cap现金与精确ERC/逆波的差；fresh每日新最优指标不归因于旧raw。若新预登记独立窗口中更高预测分散率持续降低实际风险且没有收益/费用代价，则当前结论可削弱；若只是低收益腿集中或cap现金则增强失败解释。',P.KINDS[2]:'最小经济区分检查是核实际更新日残差、raw份额与price的选择分歧及两腿真实买持，检查净差是否只由规模风格行情/风险cap解释；没有分歧不声称残差信息。新独立可知原份额与行动数据若在相同区间产生可重复的残差增量，且对raw/price与固定配置净改善才改变当前判断。',P.KINDS[3]:'最小经济区分检查是按真实采用日固定其63训练活跃尾约束，检查随后20会话实际损失/费用及cap现金相对GMV是否改善；这是已曝光路径诊断，不是新确认。若新独立窗口尾损改善延续且风险收益机会成本合理则当前结论可削弱；若优化只是追随旧极端点或低收益腿，则增强本实现失败解释。',P.KINDS[4]:'最小经济区分检查是只在实际采用日核拟合因子风险、残差协方差与真实cap/cash，分清投影变小是否被残差和资产行情抵消；不以描述beta主张因果。若新独立双15点源在同定义下因子风险下降同时转成净整体改善并胜价格GMV/各半/单腿才改变判断；若残差占主导则增强本实现失败解释。'}[D['kind']]
 decision+=' '+economic_check
''' +s[pos:];(CODE/'analyze_v3.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'review.py').read_text(encoding='utf8').replace("refs.append(session.reference(folder/'target-probe.json'))", "refs.append(session.reference(folder/'target-probe.json'));refs.append(session.reference(ROOT/'tools/research'/RUN/'analyze_v3.py'))")
(CODE/'review_v2.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'finalize.py').read_text(encoding='utf8');s=s.replace("'judgment':read_json(rp/'current-judgment.json')", "'judgment':read_json(rp/('current-judgment-addendum.json' if (rp/'current-judgment-addendum.json').exists() else 'current-judgment.json'))")
s=s.replace("见[正式六项复盘]('+entry+'review.md)、[机制原账审计]", "见[正式六项复盘]('+entry+'review.md)'+('、[父校准经济附注]('+entry+'economic-addendum.md)' if (REPORT/entry/'economic-addendum.md').exists() else '')+'、[机制原账审计]")
(CODE/'finalize.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'remaining.py').read_text(encoding='utf8').replace("'one_item.py'","'one_item_v2.py'");(CODE/'remaining.py').write_text(s,encoding='utf8',newline='\n')
