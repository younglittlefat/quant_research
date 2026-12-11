"""Trace FIRE51-04's nonmonotonic double-fee withdrawal outcome from native books."""
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from study import OUT

item='FIRE51-04'
r=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
cache=RunStore(OUT/'campaign/_accounts')
books={}
for role in ('candidate_withdrawal','candidate_withdrawal_cost'):
    v=r['accounts'][role]
    books[role]=cache.load_account(v['account_id'],v['identity'],required=True)[0]
normal=books['candidate_withdrawal'];double=books['candidate_withdrawal_cost']
def order_summary(t):
    o=t['orders'];o=o[o.fill_quantity.ne(0)].copy()
    d=t['daily_equity'];forced=d[d.forced_sale_count.gt(0)]
    pos=t['positions'];last=pos[pos.trade_date.eq(pos.trade_date.max()) & pos.position_after.gt(0)]
    return {'filled_orders':len(o),'trade_fee_cny':float(o.fee_cny.sum()),
      'dividend_tax_cny':float(o.dividend_tax_cny.sum()),
      'forced_sale_dates':[{'date':str(v.trade_date.date() if hasattr(v.trade_date,'date') else v.trade_date),
                            'count':int(v.forced_sale_count),'cash_cny':float(v.cash_cny),
                            'nav_cny':float(v.nav_cny)} for v in forced.itertuples()],
      'terminal_positions':{str(z.ts_code):int(z.position_after) for z in last.itertuples()},
      'terminal_cash_cny':float(d.cash_cny.iloc[-1]),'terminal_nav_cny':float(d.nav_cny.iloc[-1]),
      'paid_withdrawal_cny':float(d.withdrawal_cny.sum())}
same=[]
for role,t in books.items():same.append((role,order_summary(t)))
on=normal['orders'];od=double['orders']
def fills(o):
    return o[o.fill_quantity.ne(0)].groupby(['trade_date','ts_code']).fill_quantity.sum()
fn=fills(on);fd=fills(od);joined=fn.to_frame('normal_qty').join(fd.to_frame('double_qty'),how='outer').fillna(0)
different=joined[joined.normal_qty.ne(joined.double_qty)].reset_index()
first_differences=different.head(12).assign(trade_date=lambda x:x.trade_date.astype(str)).to_dict('records')
dn=normal['daily_equity'].set_index('trade_date');dd=double['daily_equity'].set_index('trade_date')
gap=(dd.nav_cny-dn.nav_cny)
con_n=normal['positions'].groupby('ts_code').pnl_contribution_cny.sum()
con_d=double['positions'].groupby('ts_code').pnl_contribution_cny.sum()
con_diff=con_d.sub(con_n,fill_value=0).sort_values()
assert abs(con_diff.sum()-gap.iloc[-1])<.02
path={'item_id':item,'scope':'same frozen signals/withdrawal schedule, native 1x vs 2x transaction fees; no rerun',
      'accounts':dict(same),'first_fill_differences':first_differences,
      'different_fill_day_code_pairs':len(different),
      'first_nav_divergence_date':str(gap[gap.abs().gt(.01)].index.min().date()),
      'terminal_nav_gap_double_minus_normal_cny':float(gap.iloc[-1]),
      'contribution_delta_double_minus_normal_cny':{'605117.SH':float(con_diff.get('605117.SH',0)),
          'other_securities_sum':float(con_diff.sum()-con_diff.get('605117.SH',0)),
          'top5':con_diff.tail(5).sort_values(ascending=False).to_dict(),
          'bottom5':con_diff.head(5).to_dict()},
      'maximum_absolute_daily_nav_gap_cny':float(gap.abs().max()),
      'last_nav_gap_cny':float(gap.iloc[-1]),
      'explanation':'Double fees alter integer lot/order cash and later holdings; higher realized NAV here is path-dependent, not a fee benefit or monotone counterfactual.'}
out=OUT/'analysis'/item/'double-fee-withdrawal-path.json'
write_json(out,path)
print(path)
