"""Retain and review the actual rejected partial comparison, without replay."""
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import metrics,paired_metrics
from quant_research.continuity.session import load_session,reference,economic_review,record_delivery
from study_v2 import ROOT,OUT,REPORT,ledger
def main():
 l=ledger();body,_,_=load_session(l);s=next(x for x in body['comparisons'] if x['item_id']=='FIRE44-01');cache=RunStore(OUT/'campaign/_accounts');rows=[];books={}
 for role,ref in s['accounts'].items():
  if not (cache.root/'accounts'/ref['account_id']/'manifest.json').exists():continue
  t,m=cache.load_account(ref['account_id'],ref['identity'],required=True);books[role]=t;d=t['daily_equity'];o=t['orders'];p=t['positions'];con=p.groupby('ts_code').pnl_contribution_cny.sum();paid=t['corporate_actions'];paid=paid[paid.phase.isin(['pay_close','weekend_pay_open'])] if len(paid) else paid
  rows.append({'role':role,**metrics(d.daily_return),'fee':float(o.fee_cny.sum()),'tax':float(o.dividend_tax_cny.sum()),'cost':float(d.cost_cny.sum()),'terminal_nav':float(d.nav_cny.iloc[-1]),'withdrawals':float(d.withdrawal_cny.sum()),'paid_cash':float(paid.cash.sum()) if len(paid) else 0.,'mean_cash':float((d.cash_cny/d.nav_cny).mean()),'filled':int(o.fill_quantity.ne(0).sum()),'asset_contributions':con.to_dict()})
 assert {'candidate','control','reverse','candidate_cost','control_cost'}<=set(r['role'] for r in rows)
 prior=read_json(ROOT/'reports/research-92f234c3451648efa72bbf0583fe06df/receipts/archive.json');oldroot=__import__('pathlib').Path(prior['readbacks']['artifacts']['path']);old=read_json(oldroot/'campaign/bank_fire_cashflow/items/FIRE43-01/result.json');bases={};baserefs=[]
 for role in ['base:candidate','base:candidate_cost']:
  ref=old['base_accounts'][role];t,m=RunStore(oldroot/'campaign/_accounts').load_account(ref['account_id'],ref['identity'],required=True);bases[role]={'metrics':metrics(t['daily_equity'].daily_return),'paired':paired_metrics(books[role.removeprefix('base:')]['daily_equity'].daily_return,t['daily_equity'].daily_return),'sources':ref['identity']['sources']};baserefs.append(reference(oldroot/'campaign/_accounts/accounts'/ref['account_id']/'manifest.json'))
 folder=REPORT/'candidates/FIRE44-01';folder.mkdir(parents=True,exist_ok=True)
 c=next(x for x in rows if x['role']=='candidate');ctrl=next(x for x in rows if x['role']=='control');pair=paired_metrics(books['candidate']['daily_equity'].daily_return,books['control']['daily_equity'].daily_return)
 analysis={
 'hypothesis':'原01试图在Base银行资金总权重内按126日波动倒数重分配，控制同银行等权。但每日形成且含黄金518880，不符中央候选holding_sessions=[60,60]和允许资产范围；Base例外只作比较，不自动授权候选。',
 'pnl_drivers':f"已产生普通候选期末资产{c['terminal_nav']:.2f}元；逐资产原账表贡献{c['asset_contributions']}。黄金上涨、银行权重差及税费共同影响收益；这些有审计的记账结果不提供合同准入资格，不从非法对比挑正结果。",
 'risk_and_regimes':f"普通年化收益/波动/最大回撤分别{c['annual_return']*100:.3f}%/{c['annual_volatility']*100:.3f}%/{c['max_drawdown']*100:.3f}%；同银行等权收益差{pair['annual_return_gap']*100:+.3f}pp。回读FIRE43同源v3同cohort真实Base普通收益差{bases['base:candidate']['paired']['annual_return_gap']*100:+.3f}pp。该Base是外部有效原件回读，原01缺失角色并未由它冒充补齐。",
 'cost_and_exposure':f"普通交易费{c['fee']:.2f}元，股息税{c['tax']:.2f}元，总成本{c['cost']:.2f}元，成交{c['filled']}笔，均值现金{100*c['mean_cash']:.3f}%，实际收到分配{c['paid_cash']:.2f}元。候选自身已产账户均不提款，候选提款、提款覆盖、现金桥与期末可退休本金仍未执行，不写零提款成功。",
 'controls_and_qualification':'实际已有candidate/control/reverse/candidate_cost/control_cost五账户，969日、百万空仓、同源同执行已审计。candidate_delay在首日缺2021-12-30已知目标时失败，没有延迟或提款账户；后续合法候选使共享Base账户可以回读，新增可见角色逐项列本表；这是复用实际同身份Base，不代表补跑非法候选。其候选延迟/提款仍未执行。冻结holding_sessions=60错误不能覆盖实际daily策略。范围不合法、比较不全，N不计且没有资格。',
 'decision':'拒绝原01合同外设计；保留五账户、失败和冻结计划，本复盘不重算、不删除、不补造对比。02/05同类范围不合格停执行；另选择合同内60日形成、允许资产方案，原曝光和已产账户仍进入总复盘分母。'}
 proof={'item_id':'FIRE44-01','status':'blocked','reason':'outside candidate asset/frequency constraints; T+2 initialization failed','roles':rows,'external_base_readback':bases,'computed_candidate_and_control_accounts':5,'all_observable_account_roles':len(rows),'complete_comparison':False,'eligible_count':0,'missing_roles':sorted(set(s['accounts'])-set(books)),'comparison_id':s['comparison_id'],'delivery_comparison_id':s['comparison_id']}
 write_json(folder/'final-partial-metrics.json',proof)
 lines=['# FIRE44-01：合同不合格的部分账户经济复盘','','本项不计五个完整候选。原五账户及错误保存；本版追加共享Base新可见账户复盘，旧partial-review和机器回执保持原字节。以下数值不是正式研究替代证据。','','| 已有角色 | 年化净收益 | 年化波动 | 最大回撤 | 交易费 | 股息税 |','|---|---:|---:|---:|---:|---:|']
 lines += [f"| {r['role']} | {r['annual_return']*100:.3f}% | {r['annual_volatility']*100:.3f}% | {r['max_drawdown']*100:.3f}% | {r['fee']:.2f} | {r['tax']:.2f} |" for r in rows]
 for title,value in analysis.items():lines+=['',f'## {title}','',value]
 report=folder/'final-partial-review.md';report.write_text('\n'.join(lines)+'\n',encoding='utf8')
 er=economic_review(l,comparison_id=s['comparison_id'],report_ref=reference(report),analysis=analysis,evidence_refs=[reference(folder/'final-partial-metrics.json'),reference(folder/'partial-review.md'),reference(folder/'partial-economic-review.json'),reference(OUT/'actual-mandate.json'),reference(OUT/'execute-1.log'),*baserefs],output=folder/'final-partial-economic-review.json')
 record_delivery(l,item_id=s['comparison_id']+':contract-rejected-final-review',comparison_id=s['comparison_id'],classification='variant',status='blocked',result_ref=reference(folder/'final-partial-metrics.json'),economic_review_ref=er)
 print(rows,flush=True)
if __name__=='__main__':main()
