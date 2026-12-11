"""FIRE44-06 fixed-realized-book decomposition; never a counterfactual replay."""
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.session import reference,economic_review,record_delivery
from study_v2 import OUT,REPORT,ledger
def main():
 l=ledger();p=OUT/'campaign-supplemental/bank_fire_cashflow/items/FIRE44-06/result.json';r=read_json(p);cache=RunStore(OUT/'campaign-supplemental/_accounts');books={k:cache.load_account(r['accounts'][k]['account_id'],r['accounts'][k]['identity'],required=True)[0] for k in ['candidate','parent']};data={}
 for role,b in books.items():
  d=b['daily_equity'];o=b['orders'];pos=b['positions'];con=pos.groupby('ts_code').pnl_contribution_cny.sum();held=set(pos.loc[pos.position_after.gt(0),'ts_code'])
  data[role]={'terminal_nav':float(d.nav_cny.iloc[-1]),'net_profit':float(d.nav_cny.iloc[-1])-1e6,'fees':float(o.fee_cny.sum()),'tax':float(o.dividend_tax_cny.sum()),'cost':float(d.cost_cny.sum()),'fills':int(o.fill_quantity.ne(0).sum()),'unique_held':len(held),'contributions':con.to_dict()}
 c,b=data['candidate'],data['parent'];codes=set(c['contributions'])|set(b['contributions']);diff={k:c['contributions'].get(k,0)-b['contributions'].get(k,0) for k in codes};ordered=sorted(diff,key=diff.get);net=c['net_profit']-b['net_profit'];saved=b['cost']-c['cost'];gross=net-saved;two=sum(c['contributions'][k] for k in ['600376.SH','603881.SH'])
 proof={'item_id':'FIRE44-06','roles':data,'net_profit_gap':net,'fixed_realized_trade_gross_addback_gap':gross,'realized_cost_saving':saved,'fee_saving':b['fees']-c['fees'],'tax_saving':b['tax']-c['tax'],'fills_gap':c['fills']-b['fills'],'unique_names_gap':c['unique_held']-b['unique_held'],'top_positive_contribution_differences':{k:diff[k] for k in ordered[-5:][::-1]},'top_negative_contribution_differences':{k:diff[k] for k in ordered[:5]},'two_name_net_contribution':two,'two_name_share_of_candidate_net_profit':two/c['net_profit'],'scope':'accounting identity on fixed actual trades, not zero-cost counterfactual or isolated causal alpha'}
 assert abs(sum(diff.values())-net)<.05;folder=REPORT/'candidates/FIRE44-06';write_json(folder/'retention-attribution.json',proof)
 analysis=dict(read_json(folder/'economic-review.json')['analysis'])
 analysis['pnl_drivers']+=f" 对直接父项固定实际账簿加回成本后：净利润差{net:.2f}=毛损益加回差{gross:.2f}+成本节省{saved:.2f}元。最大正负贡献差分别为{proof['top_positive_contribution_differences']}、{proof['top_negative_contribution_differences']}；持仓选择和后续资金路径也变化，不能把毛加回差当纯保留带因果收益。600376和603881合计{two:.2f}元，占候选净利润{two/c['net_profit']*100:.2f}%，收益集中于少数持股。"
 analysis['cost_and_exposure']+=f" 相对会计父成交从{b['fills']}到{c['fills']}笔、证券从{b['unique_held']}到{c['unique_held']}只，节省交易费{b['fees']-c['fees']:.2f}元、股息税节省{b['tax']-c['tax']:.2f}元，合计节省{saved:.2f}元。税款可能增加，不能称降低全部摩擦；省费远小于净利润差。"
 analysis['decision']+=' 排名保留带有同暴露父策略的历史改善线索，但多数利润依赖少数资产，回撤幅度26.70%仍显著高于部署Base；不替代，不按本窗寻优保留排名。'
 lines=['# FIRE44-06：相对直接父策略的费用与持仓贡献','','只回读已存在普通账户，未重跑。持仓贡献已经扣除交易费及股息追税。']
 for title in ['hypothesis','pnl_drivers','risk_and_regimes','cost_and_exposure','controls_and_qualification','decision']:lines+=['','## '+title,'',analysis[title]]
 report=folder/'retention-attribution.md';report.write_text('\n'.join(lines)+'\n',encoding='utf8');er=economic_review(l,comparison_id=r['delivery_comparison_id'],report_ref=reference(report),analysis=analysis,evidence_refs=[reference(folder/'retention-attribution.json'),reference(folder/'metrics.json'),reference(p)],output=folder/'retention-attribution-review.json');record_delivery(l,item_id=r['delivery_comparison_id']+':retention-attribution',comparison_id=r['delivery_comparison_id'],classification='variant',status='completed',result_ref=reference(p),economic_review_ref=er);print(proof,flush=True)
if __name__=='__main__':main()
