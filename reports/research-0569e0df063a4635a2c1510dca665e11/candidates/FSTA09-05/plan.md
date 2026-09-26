# FSTA09-05 股息价格下跌陷阱过滤

高股息收益率可能由持续价格下跌抬高；只有过去126日复权价格未下跌时保留股息carry评分，可能降低价格陷阱。

公式：`clip(previous_daily_dv_ttm,0,20) * I(adjusted_close/adjusted_close.shift(126)>=1); both inputs measured at same date then lag one session; missing dividend or126-day endpoint stays missing/neutral`。

统一同业rank和0.5+rank权重恢复原子行业预算，缺值中性。

FSTA02-13各阶段有描述性carry优势但收益/Sharpe与容量门未过；最新收益率同时受价格变化驱动。本项检验价格陷阱过滤，与持续派息不可观测的原弃选式分开。

最新股息收益率父策略增加预定零收益价格门，移除已下跌名称的carry评分；可能只是趋势暴露，直接父与Base均保留，不宣称测量支付事件。

选择类别：flexible；历史分类：variant。直接父：dividend_carry，20bps/T+1；原14角色和5个真实Base场景全部保留。无固定个股或ETF为必要载体，因本式仅规定同业截面排序；实际目标、持仓与现金仍逐项核验。

统计功效未计算。原门与历史曝光保持，无事后参数搜索。
