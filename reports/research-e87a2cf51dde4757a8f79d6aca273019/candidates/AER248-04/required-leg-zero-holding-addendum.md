# 必要两腿零持仓的原账补核



正目标日不等于持仓日。以实际执行开盘NAV与已核同价的原始开盘价，复用原账户floor(open_nav*weight/open/100)*100；取整为零时没有正买入请求，不能称现金拒单。若有原生请求未成交则直接列订单reason；没有证据的残余保持unresolved。

information/normal/159919.SZ：新段545日，实持545日/零持仓0日，其中正目标0日，原因日数{}。

information/normal/511260.SH：新段545日，实持488日/零持仓57日，其中正目标57日，原因日数{'positive_target_floor_to_zero_lot': 57}。

information/cost/159919.SZ：新段545日，实持545日/零持仓0日，其中正目标0日，原因日数{}。

information/cost/511260.SH：新段545日，实持469日/零持仓76日，其中正目标76日，原因日数{'positive_target_floor_to_zero_lot': 76}。

information/delay/159919.SZ：新段544日，实持544日/零持仓0日，其中正目标0日，原因日数{}。

information/delay/511260.SH：新段544日，实持490日/零持仓54日，其中正目标54日，原因日数{'positive_target_floor_to_zero_lot': 54}。

matched/normal/159919.SZ：新段545日，实持545日/零持仓0日，其中正目标0日，原因日数{}。

matched/normal/511260.SH：新段545日，实持450日/零持仓95日，其中正目标95日，原因日数{'positive_target_floor_to_zero_lot': 95}。

matched/cost/159919.SZ：新段545日，实持545日/零持仓0日，其中正目标0日，原因日数{}。

matched/cost/511260.SH：新段545日，实持436日/零持仓109日，其中正目标109日，原因日数{'positive_target_floor_to_zero_lot': 109}。

matched/delay/159919.SZ：新段544日，实持544日/零持仓0日，其中正目标0日，原因日数{}。

matched/delay/511260.SH：新段544日，实持450日/零持仓94日，其中正目标94日，原因日数{'positive_target_floor_to_zero_lot': 94}。



取整、政策冷却与现金原因分列，原声明new_trade/holding未放宽；现金与较低债持仓解释需结合此真实执行证据，而非假定名义预算全部实施。原review及账户字节保持；没有新控制或新回测。
