from pathlib import Path
root=Path('D:/git/quant-research-worktrees/round11-trend59/tools/research/research-b053e93cc52a436382eaa3b7f227258c')
s=(root/'review.py').read_text(encoding='utf-8')
s=s.replace("gross=t['positions'].groupby('trade_date').market_value.sum().reindex(nav.index,fill_value=0).div(nav)", "gross=t['positions'].groupby('trade_date').market_value.sum().reindex(nav.index,fill_value=0).div(nav)\n   account=t['daily_account'].set_index('trade_date').reindex(nav.index)\n   cash=account.cash_after.div(nav);receivables=account.receivables.div(nav)")
s=s.replace("'average_cash_fraction':float(1-gross.mean()),'initial_cash':", "'average_cash_fraction':float(cash.mean()),'average_receivables_fraction':float(receivables.mean()),'initial_cash':")
s=s.replace("普通候选平均投资比例{fmt(c['average_gross'])}、平均未投资比例{fmt(c['average_cash_fraction'])}", "普通候选平均投资比例{fmt(c['average_gross'])}、严格现金比例{fmt(c['average_cash_fraction'])}、应收比例{fmt(c['average_receivables_fraction'])}")
s=s.replace("实际滑点金额{c['slippage_cny']:.2f}元已包含成交价格", "实际滑点金额{c['slippage_cny']:.2f}元已包含成交价格")
s=s.replace("分配变化和实际成交共同产生差异，不能把全部差额归因于信号预测。", "分配变化和实际成交共同产生差异，不能把全部差额归因于信号预测；原生v2摘要的全期与新规则期现金及贡献一并核对。")
(root/'review_v2.py').write_text(s,encoding='utf-8')
