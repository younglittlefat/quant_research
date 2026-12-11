"""Read existing books only: cash sustainability and direct-control tradeoffs."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import paired_metrics
from quant_research.continuity.session import reference,economic_review,record_delivery
from study_v2 import OUT,REPORT,ledger

def run():
 l=ledger();cache=RunStore(OUT/'campaign/_accounts');summary=[]
 paths={p.parent.name:p for campaign in ['campaign','campaign-supplemental'] for p in (OUT/campaign/'bank_fire_cashflow/items').glob('*/result.json')}
 results={k:read_json(p) for k,p in paths.items()}
 assert 1<=len(results)<=5
 for ident,result in sorted(results.items()):
  folder=REPORT/'candidates'/ident
  if (folder/'cash-control-review.json').exists():
   summary.append(read_json(folder/'cash-control-details.json'));continue
  cache=RunStore(paths[ident].parents[3]/'_accounts')
  refs={**result['accounts'],**result['base_accounts']};books={r:cache.load_account(ref['account_id'],ref['identity'],required=True)[0] for r,ref in refs.items()}
  details=read_json(folder/'metrics.json');rows=[]
  for role in ['candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal','parent_withdrawal','base:candidate_withdrawal']:
   t=books[role];d=t['daily_equity'];o=t['orders'];ac=t['accounting'];ca=t['corporate_actions']
   paid=ca[ca.phase.isin(['pay_close','weekend_pay_open'])] if len(ca) else ca
   cash_paid=float(paid.cash.sum()) if len(paid) else 0.;tax=float(o.dividend_tax_cny.sum());fee=float(o.fee_cny.sum())
   buys=float((o.loc[o.fill_quantity.gt(0),'fill_quantity']*o.loc[o.fill_quantity.gt(0),'execution_price']).sum())
   sales=float((-o.loc[o.fill_quantity.lt(0),'fill_quantity']*o.loc[o.fill_quantity.lt(0),'execution_price']).sum())
   withdrawn=float(d.withdrawal_cny.sum());terminal_cash=float(d.cash_cny.iloc[-1]);residual=1_000_000+sales-buys+cash_paid-fee-tax-withdrawn-terminal_cash
   assert abs(residual)<.02 and abs(cash_paid-float(ac.settlement_cashflow.sum()))<.02
   rows.append({'role':role,'cash_distributions_paid_cny':cash_paid,'tax_paid_cny':tax,'trade_fee_cny':fee,'purchases_cny':buys,'sales_cny':sales,
    'withdrawals_cny':withdrawn,'paid_distribution_less_incurred_tax_cny':cash_paid-tax,'paid_distribution_coverage':(cash_paid-tax)/withdrawn,
    'terminal_cash_cny':terminal_cash,'minimum_cash_cny':float(d.cash_cny.min()),'terminal_nav_cny':float(d.nav_cny.iloc[-1]),
    'terminal_total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),'nominal_remaining_principal_change_cny':float(d.nav_cny.iloc[-1])-1_000_000,
    'cash_bridge_residual_cny':residual,'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),'reserve_breaches':int(d.reserve_breach.sum()),'forced_sales':int(d.forced_sale_count.sum())})
  comparative={}
  for control in ['control','parent']:
   comparative[control]={}
   for suffix in ['', '_cost','_delay','_withdrawal','_withdrawal_cost']:
    a=books['candidate'+suffix]['daily_equity'].set_index('trade_date').daily_return;b=books[control+suffix]['daily_equity'].set_index('trade_date').daily_return
    comparative[control][suffix or 'normal']=paired_metrics(a,b)
  if ident=='FIRE44-08':
   other=results['FIRE44-04'];comparative['value_single']={}
   for suffix in ['', '_cost','_delay','_withdrawal','_withdrawal_cost']:
    ref=other['accounts']['candidate'+suffix];tables,_=RunStore(paths['FIRE44-04'].parents[3]/'_accounts').load_account(ref['account_id'],ref['identity'],required=True)
    comparative['value_single'][suffix or 'normal']=paired_metrics(books['candidate'+suffix]['daily_equity'].daily_return,tables['daily_equity'].daily_return)
  exposures={}
  for role in ['candidate','control','parent','base:candidate']:
   po=books[role]['positions'].copy();de=books[role]['daily_equity'].set_index('trade_date');po['group']=po.ts_code.map(lambda c:'government' if c in ['511010.SH','511260.SH'] else 'gold' if c=='518880.SH' else 'stocks')
   wide=po.groupby(['trade_date','group']).market_value.sum().unstack(fill_value=0).reindex(de.index,fill_value=0).div(de.nav_cny,axis=0)
   exposures[role]={**wide.mean().to_dict(),'cash':float((de.cash_cny/de.nav_cny).mean()),'receivables':float((de.receivable_cny/de.nav_cny).mean())}
  c=rows[0];proof={'item_id':ident,'cash_bridges':rows,'necessary_comparisons':comparative,'actual_average_exposures':exposures,
   'interpretation':'Actual paid distributions less already incurred dividend tax; unpaid receivables are not cash. Trading sales and initial cash can pay spending; fungibility prevents unique attribution. Future tax on unsold lots unknown, not deducted here. Four-year spending coverage does not establish perpetual retirement.','original_metrics_ref':reference(folder/'metrics.json')}
  write_json(folder/'cash-control-details.json',proof)
  lines=[f'# {ident}：提款来源与必要对照补充','',
    '以下只回读已有账户，未重跑/调参；原复盘及其SHA保持。累计提款、剩余本金、实际已付分配和卖出要一起判断。','',
    '| 提款角色 | 已付分配/元 | 已发生股息税/元 | 净分配/提款 | 期末资产/元 | 原本金增减/元 | 最低现金/元 |',
    '|---|---:|---:|---:|---:|---:|---:|']
  for r in rows:lines.append(f"| {r['role']} | {r['cash_distributions_paid_cny']:,.2f} | {r['tax_paid_cny']:,.2f} | {100*r['paid_distribution_coverage']:.2f}% | {r['terminal_nav_cny']:,.2f} | {r['nominal_remaining_principal_change_cny']:+,.2f} | {r['minimum_cash_cny']:,.2f} |")
  lines+=['',f"候选实际累计提款{c['withdrawals_cny']:,.2f}元；现金桥为初始100万元＋卖出{c['sales_cny']:,.2f}－买入{c['purchases_cny']:,.2f}＋已付分配{c['cash_distributions_paid_cny']:,.2f}－交易费{c['trade_fee_cny']:,.2f}－已发生股息税{c['tax_paid_cny']:,.2f}－提款，等于期末现金{c['terminal_cash_cny']:,.2f}元，误差小于0.02元。应收未付款不算可支用现金。",'',
    f"本段已付分配扣已发生股息税只覆盖提款的{100*c['paid_distribution_coverage']:.2f}%。未实现股票/债券涨价只有卖出才能用于提款，初始现金也可被消耗；现金可互换，不能把每笔提款硬分给某项卖出。期末本金较初始{'增加' if c['nominal_remaining_principal_change_cny']>=0 else '减少'}{abs(c['nominal_remaining_principal_change_cny']):,.2f}元；没有未提或强售不等于收入永续充足。这里未估计未来出售持仓的税款，也没有无限期或通胀保证。",'',
    '| 必要对照 | 普通收益差/pp | 波动增量/pp | 回撤幅度增量/pp | 成本收益差/pp | 延迟收益差/pp | 提款收益差/pp |',
    '|---|---:|---:|---:|---:|---:|---:|']
  for name,pairs in comparative.items():
   n=pairs['normal'];lines.append(f"| {name} | {100*n['annual_return_gap']:+.3f} | {100*n['volatility_increment']:+.3f} | {100*n['drawdown_increment']:+.3f} | {100*pairs['_cost']['annual_return_gap']:+.3f} | {100*pairs['_delay']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal']['annual_return_gap']:+.3f} |")
  lines+=['','实际日均市值/NAV暴露：'+json.dumps(exposures,ensure_ascii=False),'','实际暴露/现金不完全匹配，以上比较描述本次完整规则的取舍，不把参数带来的风险下降当成单独因果alpha。原科学资格和不替换Base结论不变。']
  report=folder/'cash-control-addendum.md';report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
  original=read_json(folder/'economic-review.json');analysis=dict(original.get('analysis',{}))
  if len(analysis)!=6:
   analysis={'hypothesis':details['name']+'；机制与原冻结plan/input-correction相同，本补充不改定义。','pnl_drivers':'原持仓与收益归因见首份复盘，补充现金桥以实际支付日区分应收/实收；未重新回测。','risk_and_regimes':'原普通和分年度收益风险保持；本补充列控制与父项各成本/延迟/提款同源差。','cost_and_exposure':'现金、费用及税款按原账表回读，桥接误差小于0.02元。','controls_and_qualification':'原控制、Base及科学资格保持，实际现金/股债敞口并非匹配，不作强因果解释。','decision':'不正式替换Base；本段提款成功不能证明永续退休。'}
  analysis['cost_and_exposure']+=f" 已付分配扣已发生股息税覆盖提款{100*c['paid_distribution_coverage']:.2f}%，累计提款{c['withdrawals_cny']:.2f}元，期末资产{c['terminal_nav_cny']:.2f}元；实际现金桥已核对。"
  er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),analysis=analysis,evidence_refs=[reference(folder/'metrics.json'),reference(folder/'cash-control-details.json'),reference(folder/'review.md')],output=folder/'cash-control-review.json')
  record_delivery(l,item_id=result['delivery_comparison_id']+':cash-control-addendum',comparison_id=result['delivery_comparison_id'],classification='variant',status='completed',result_ref=reference(paths[ident]),economic_review_ref=er)
  summary.append(proof);print(ident,'cash-control readback registered',flush=True)
 write_json(REPORT/'cash-control-summary.json',summary)

if __name__=='__main__':run()
