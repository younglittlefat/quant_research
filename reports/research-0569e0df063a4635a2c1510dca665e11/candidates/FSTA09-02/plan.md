# FSTA09-02 相对下跌冲击不对称

绝对买卖两侧冲击差可能混入规模和总体流动性；以两侧冲击和归一后，更直接识别卖出侧的相对脆弱性。

公式：`-(D-U)/(D+U), D=mean126(abs(return)/amount_cny|return<0), U=mean126(abs(return)/amount_cny|return>0), each min30; zero denominator missing; lag one session`。

统一同业rank和0.5+rank权重恢复原子行业预算，缺值中性。

FSTA08-04全期改善0.3204pp、回撤减少2.0667pp，但近两年落后1.3675pp；判断未排除整体流动性暴露。直接父对照测试归一化是否提供额外信息。

同父126日两侧冲击差改为无量纲比例，移除共同冲击尺度，可能丢失父策略有价值的总体流动性信息；不改变ADV门。

选择类别：historical_improvement；历史分类：variant。直接父：downside_impact_asymmetry，20bps/T+1；原14角色和5个真实Base场景全部保留。无固定个股或ETF为必要载体，因本式仅规定同业截面排序；实际目标、持仓与现金仍逐项核验。

统计功效未计算。原门与历史曝光保持，无事后参数搜索。
