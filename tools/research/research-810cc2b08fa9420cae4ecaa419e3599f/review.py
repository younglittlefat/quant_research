"""Read native books once and register an evidence-specific economic review."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,importlib.util,json
from importlib.machinery import SourceFileLoader
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference,economic_review,record_delivery,task_progress
from quant_research.core.evaluation import metrics,paired_metrics
from study_v2 import ROOT,RUN,OUT,REPORT,MODELS,ledger

def result_path(item):return OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
def pct(v):return f'{100*v:.3f}%'

def prepare(item):
    result=read_json(result_path(item));folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
    cache=RunStore(OUT/'campaign/_accounts');refs={**result['accounts'],**result['base_accounts']}
    books={};rows=[];capacity=0.
    for role,ref in refs.items():
        tables,manifest=cache.load_account(ref['account_id'],ref['identity'],required=True);books[role]=tables
        d=tables['daily_equity'];o=tables['orders'];filled=o[o.fill_quantity.ne(0)]
        participation=filled.fill_quantity.abs()*filled.execution_price/filled.adv20_cny
        capacity=max(capacity,float(participation.max()) if len(participation) else 0.)
        fee=float(o.fee_cny.sum());tax=float(o.dividend_tax_cny.sum());cost=float(d.cost_cny.sum());assert abs(cost-fee-tax)<.01
        rows.append({'role':role,**metrics(d.daily_return),'cost_cny':cost,'trade_fee_cny':fee,'dividend_tax_cny':tax,
         'exposure_mean':float(d.exposure.mean()),'cash_mean':float((d.cash_cny/d.nav_cny).mean()),'filled_orders':len(filled),
         'terminal_nav_cny':float(d.nav_cny.iloc[-1]),'total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),
         'withdrawal_cny':float(d.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),
         'reserve_breaches':int(d.reserve_breach.sum()),'forced_sales':int(d.forced_sale_count.sum()),
         'unique_securities':int(tables['positions'].loc[tables['positions'].position_after.gt(0),'ts_code'].nunique()),
         'account_id':ref['account_id'],'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
    by={r['role']:r for r in rows};comparisons={};cash=[];exposures={};attribution={}
    for control in ['control','parent','base:candidate']:
        comparisons[control]={}
        for suffix in ['', '_cost','_delay','_withdrawal','_withdrawal_cost']:
            a=books['candidate'+suffix]['daily_equity'].set_index('trade_date').daily_return
            b=books[control+suffix]['daily_equity'].set_index('trade_date').daily_return
            comparisons[control][suffix or 'normal']=paired_metrics(a,b)
    for role in ['candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal','parent_withdrawal','base:candidate_withdrawal']:
        t=books[role];d=t['daily_equity'];o=t['orders'];ca=t['corporate_actions'];ac=t['accounting']
        paid=ca[ca.phase.isin(['pay_close','weekend_pay_open'])] if len(ca) else ca
        amount=float(paid.cash.sum()) if len(paid) else 0.;tax=float(o.dividend_tax_cny.sum());fee=float(o.fee_cny.sum())
        buys=float((o.loc[o.fill_quantity.gt(0),'fill_quantity']*o.loc[o.fill_quantity.gt(0),'execution_price']).sum())
        sells=float((-o.loc[o.fill_quantity.lt(0),'fill_quantity']*o.loc[o.fill_quantity.lt(0),'execution_price']).sum())
        withdrawals=float(d.withdrawal_cny.sum());endcash=float(d.cash_cny.iloc[-1]);residual=1e6+sells-buys+amount-tax-fee-withdrawals-endcash
        assert abs(residual)<.02 and abs(amount-float(ac.settlement_cashflow.sum()))<.02
        cash.append({'role':role,'cash_paid_cny':amount,'tax_paid_cny':tax,'trade_fee_cny':fee,'purchases_cny':buys,'sales_cny':sells,
          'withdrawals_cny':withdrawals,'net_paid_coverage':(amount-tax)/withdrawals,'terminal_cash_cny':endcash,
          'terminal_nav_cny':float(d.nav_cny.iloc[-1]),'principal_change_cny':float(d.nav_cny.iloc[-1])-1e6,
          'bridge_residual_cny':residual,'minimum_cash_cny':float(d.cash_cny.min())})
    for role in ['candidate','control','parent','base:candidate']:
        po=books[role]['positions'].copy();de=books[role]['daily_equity'].set_index('trade_date')
        po['group']=po.ts_code.map(lambda c:'government' if c in ['511010.SH','511260.SH'] else 'gold' if c=='518880.SH' else 'stocks')
        wide=po.groupby(['trade_date','group']).market_value.sum().unstack(fill_value=0).reindex(de.index,fill_value=0).div(de.nav_cny,axis=0)
        exposures[role]={**wide.mean().to_dict(),'cash':float((de.cash_cny/de.nav_cny).mean()),'receivables':float((de.receivable_cny/de.nav_cny).mean())}
        contribution=po.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        # Contributions include actual trading fees and incurred dividend tax.
        assert abs(contribution.sum()-(by[role]['total_wealth_cny']-1e6))<.10
        contribution.to_csv(folder/(role.replace(':','-')+'-contribution.csv'),encoding='utf-8')
        attribution[role]={'bottom5':contribution.head(5).to_dict(),'top5':contribution.tail(5).sort_values(ascending=False).to_dict(),
          'total_net_pnl_cny':float(contribution.sum()),'stocks_pnl_cny':float(contribution[~contribution.index.isin(['511010.SH','511260.SH','518880.SH'])].sum()),
          'government_pnl_cny':float(contribution.reindex(['511010.SH','511260.SH']).fillna(0).sum())}
    diffs={}
    ccon=books['candidate']['positions'].groupby('ts_code').pnl_contribution_cny.sum()
    for ctrl in ['control','parent','base:candidate']:
        bcon=books[ctrl]['positions'].groupby('ts_code').pnl_contribution_cny.sum();delta=ccon.sub(bcon,fill_value=0)
        delta=delta[delta.index.isin(set(ccon.index)|set(bcon.index))].sort_values()
        diff=float(delta.sum());saving=by[ctrl]['cost_cny']-by['candidate']['cost_cny']
        diffs[ctrl]={'net_pnl_difference_cny':diff,'cost_saving_cny':saving,'fixed_book_gross_addback_difference_cny':diff-saving,
                    'top5':delta.tail(5).sort_values(ascending=False).to_dict(),'bottom5':delta.head(5).to_dict()}
    cd=books['candidate']['daily_equity'].set_index('trade_date').daily_return;yearly={}
    for ctrl in ['control','parent','base:candidate']:
        bd=books[ctrl]['daily_equity'].set_index('trade_date').daily_return
        yearly[ctrl]=[{'year':int(y),**paired_metrics(cd[cd.index.year==y],bd[bd.index.year==y])} for y in sorted(cd.index.year.unique())]
    nav=books['candidate']['daily_equity'].set_index('trade_date').nav_cny;dd=nav/nav.cummax()-1;trough=dd.idxmin();peak=nav.loc[:trough].idxmax()
    mandate=ledger().mandate(ledger().status()['state']);qref=mandate['qualification']['entrypoint'];qp=verify_ref(qref,ROOT)
    spec=importlib.util.spec_from_file_location('fire50_qualification',qp,loader=SourceFileLoader('fire50_qualification',str(qp)));qual=importlib.util.module_from_spec(spec);spec.loader.exec_module(qual)
    main=comparisons['base:candidate']['normal']
    evidence={'roles':list(qual.REQUIRED_ROLES),'audits':{r:refs[r]['audit'] for r in qual.REQUIRED_ROLES},'source':{'point_in_time_certified':False},
     'risk':{'max_adv_participation':capacity,'return_gap':main['annual_return_gap'],'volatility_increment':main['volatility_increment'],
      'drawdown_increment':main['drawdown_increment'],'reverse_beaten':result['reverse_comparison']['annual_return_gap']>0,
      'cost_positive':comparisons['base:candidate']['_cost']['annual_return_gap']>=0,'delay_positive':comparisons['base:candidate']['_delay']['annual_return_gap']>=0},
     'household':{'unmet_withdrawal_cny':max(by[r]['unmet_withdrawal_cny'] for r in ['candidate_withdrawal','candidate_withdrawal_cost']),
      'reserve_breaches':max(by[r]['reserve_breaches'] for r in ['candidate_withdrawal','candidate_withdrawal_cost']),
      'withdrawal_gap_positive':comparisons['base:candidate']['_withdrawal']['annual_return_gap']>=0,'reconciled':all(refs[r]['audit']['status']=='passed' for r in qual.REQUIRED_ROLES)}}
    q=qual.assess_native(evidence);write_json(folder/'qualification.json',{'evaluator_ref':qref,'evidence':evidence,'result':q})
    tref=read_json(Path('D:/git/quant-research/artifacts/round7-treasury/reference-matrix/result.json'))
    cell=next(c for c in tref['cells'] if c['cell_id']=='511010_theoretical_initial_buy_hold_v1/2022-01-04__2025-12-31/normal')
    mp=verify_ref(cell['manifest_ref'],ROOT);td=pd.read_parquet(mp.parent/'daily_equity.parquet')
    treasury={'metrics':metrics(td.daily_return),'manifest_ref':cell['manifest_ref'],'review_ref':cell['review_ref'],'scope':'v2 source/theoretical capacity exception; same dates/capital opportunity cost only'}
    summary={'item_id':item,'name':result['design']['mechanism'],'cohort':{'start':'2022-01-04','end':'2025-12-31','sessions':969,'capital':1e6},
      'roles':rows,'comparisons':comparisons,'cash_bridges':cash,'exposures':exposures,'attribution':attribution,'contribution_differences':diffs,
      'yearly':yearly,'drawdown_window':{'peak':str(peak.date()),'trough':str(trough.date())},'qualification':q,
      'treasury':treasury,'result_ref':reference(result_path(item)),'source_identities':refs['candidate']['identity']['sources']}
    books['candidate']['frozen_targets'].head(12).to_csv(folder/'first-targets.csv',index=False,encoding='utf-8')
    books['candidate']['orders'].query('fill_quantity != 0').head(12).to_csv(folder/'first-orders.csv',index=False,encoding='utf-8')
    write_json(folder/'metrics.json',summary)
    print(json.dumps({'item':item,'roles':[{k:r[k] for k in ['role','annual_return','annual_volatility','max_drawdown','cost_cny','terminal_nav_cny','forced_sales']} for r in rows if r['role'] in ['candidate','control','parent','base:candidate','candidate_withdrawal']],
      'comparisons':comparisons,'exposures':exposures,'cash':cash[:1],'attribution':attribution['candidate'],'delta_parent':diffs['parent'],'worst_vs_parent':min(yearly['parent'],key=lambda r:r['annual_return_gap'])},ensure_ascii=False),flush=True)

def register(item,correction=False):
    folder=REPORT/'candidates'/item;m=read_json(folder/'metrics.json');notes=read_json(folder/('judgment-role-corrected.json' if correction else 'judgment.json'));result=read_json(result_path(item));l=ledger()
    if correction:assert item in ('FIRE50-03','FIRE50-04','FIRE50-05')
    rows=m['roles'];by={r['role']:r for r in rows};c=by['candidate'];b=by['base:candidate'];w=by['candidate_withdrawal'];cash=m['cash_bridges'][0]
    delta=m['contribution_differences']['parent'];att=m['attribution']['candidate'];cmp=m['comparisons'];worst=min(m['yearly']['base:candidate'],key=lambda r:r['annual_return_gap'])
    fail='、'.join(k for k,v in m['qualification']['checks'].items() if not v)
    key=list(MODELS)[int(item.split('-')[-1])-1]
    analysis={
      'hypothesis':MODELS[key][2]+'。'+notes['mechanism'],
      'pnl_drivers':f"实际净财富增加{c['total_wealth_cny']-1e6:,.2f}元；股票净贡献{att['stocks_pnl_cny']:,.2f}元、两国债{att['government_pnl_cny']:,.2f}元；正贡献最高五项{att['top5']}，负贡献最低五项{att['bottom5']}。相对parent{'（同池匹配近邻参照）' if correction else ''}净利润差{delta['net_pnl_difference_cny']:,.2f}=固定实际账簿毛加回差{delta['fixed_book_gross_addback_difference_cny']:,.2f}+成本节省{delta['cost_saving_cny']:,.2f}。加回不是零成本反事实，资金路径仍变化。"+notes['findings'],
      'risk_and_regimes':f"候选/真实Base收益{pct(c['annual_return'])}/{pct(b['annual_return'])}、波动{pct(c['annual_volatility'])}/{pct(b['annual_volatility'])}、回撤幅度{pct(-c['max_drawdown'])}/{pct(-b['max_drawdown'])}。最差相对Base年度{worst['year']}，年化差{100*worst['annual_return_gap']:+.3f}pp；最大回撤峰/谷{m['drawdown_window']}。年度是账户切片不是新独立cohort。"+notes['risk'],
      'cost_and_exposure':f"候选费用{c['cost_cny']:,.2f}=交易费{c['trade_fee_cny']:,.2f}+已发生股息税{c['dividend_tax_cny']:,.2f}元；{c['filled_orders']}笔成交、{c['unique_securities']}只证券。实际平均市值/NAV暴露{m['exposures']}。提款{w['withdrawal_cny']:,.2f}元、期末资产{w['terminal_nav_cny']:,.2f}元、含提款财富{w['total_wealth_cny']:,.2f}元、未付{w['unmet_withdrawal_cny']:,.2f}、储备不足{w['reserve_breaches']}日、被迫卖出{w['forced_sales']}次。已付分配净已发生税款覆盖{100*cash['net_paid_coverage']:.2f}%；现金桥初始100万+卖出{cash['sales_cny']:,.2f}−买入{cash['purchases_cny']:,.2f}+实付款{cash['cash_paid_cny']:,.2f}−交易费{cash['trade_fee_cny']:,.2f}−税{cash['tax_paid_cny']:,.2f}−提款=现金{cash['terminal_cash_cny']:,.2f}，误差<0.02。应收未付不当现金，初始资本/资产变现不当分红；未来未售持仓税款未知，四年支付不证明永续。",
      'controls_and_qualification':notes['controls']+' 未运行独立功效评价器，不能把来源或目标数当功效；年度当前版本不是首发PIT。'+f"原资格函数实际失败项{fail}。原runner统计结果完整保留；目标差异次数不冒充独立发布/实际成交干预/功效。原PIT、完整2019数据与未来确认缺口保持。理论国债参考普通{pct(m['treasury']['metrics']['annual_return'])}/{pct(m['treasury']['metrics']['annual_volatility'])}/{pct(-m['treasury']['metrics']['max_drawdown'])}，旧v2/理论容量例外，只作机会成本。",
      'decision':notes['decision']+' 未排除解释：'+notes['unresolved']+' 最小改变判断的证据：'+notes['minimum_evidence']+' 旧窗和当前冻结实现不能取得正式替代；不改变生产。'}
    lines=[f'# {item}：{m["name"]}'+('（参照角色解释更正）' if correction else ''),'','2022-01-04—2025-12-31，969会话；100万元空仓。候选60会话形成、原生整手/容量/税费/提款；真实Base保持每日carry。']
    if correction:lines+=['','本更正保留[首次复盘](review.md)及原登记；原文把 `parent` 误释为历史父策略。源码中的 `direction=2` 映射到 `stocks.targets(..., direction=0)`：先选正向候选，再逐只换成同池同业、规模/ADV/beta匹配且代码不同的股票；匹配距离不读候选因子或未来收益。`direction=-1` 才是反向角色。本次账户、数值、冻结规则及资格均不变。以下六项解释是当前有效版本。','','| 角色 | 净年化收益 | 年化波动 | 回撤幅度 | 交易费/元 | 股息税/元 |','|---|---:|---:|---:|---:|---:|']
    else:lines+=['','| 角色 | 净年化收益 | 年化波动 | 回撤幅度 | 交易费/元 | 股息税/元 |','|---|---:|---:|---:|---:|---:|']
    lines += [f"| {r['role']} | {pct(r['annual_return'])} | {pct(r['annual_volatility'])} | {pct(-r['max_drawdown'])} | {r['trade_fee_cny']:,.2f} | {r['dividend_tax_cny']:,.2f} |" for r in rows]
    for title,text in zip(['机制核对','盈亏及集中贡献','风险与坏阶段','实际仓位、成本与提款现金桥','必要控制与资格','判断与最小补证'],analysis.values()):lines+=['',f'## {title}','',text]
    lines+=['','| 对照 | 普通收益差/pp | 波动增量/pp | 回撤幅度增量/pp | 两倍费用收益差/pp | T+2收益差/pp | 提款收益差/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for role,pairs in cmp.items():
        n=pairs['normal'];lines.append(f"| {role} | {100*n['annual_return_gap']:+.3f} | {100*n['volatility_increment']:+.3f} | {100*n['drawdown_increment']:+.3f} | {100*pairs['_cost']['annual_return_gap']:+.3f} | {100*pairs['_delay']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal']['annual_return_gap']:+.3f} |")
    result_ref=reference(result_path(item));metrics_ref=reference(folder/'metrics.json');qualification_ref=reference(folder/'qualification.json')
    review_name='economic-review-role-corrected.json' if correction else 'economic-review.json'
    receipt_name=f'{item}-review-role-correction.json' if correction else f'{item}-review-order.json'
    lines+=['',f"原生比较结果 SHA256 `{result_ref['sha256']}`；指标摘要 `{metrics_ref['sha256']}`；资格回执 `{qualification_ref['sha256']}`。完整{review_name}及21角色v2摘要保存在本session artifacts/NAS，登记SHA见[小回执](../../receipts/{receipt_name})。",
            '', '[指标摘要、原账户引用](metrics.json)、[实际资格回执](qualification.json)、[首期目标](first-targets.csv)、[首批成交](first-orders.csv)。收益前研究计划保持，不依据本窗调参。']
    path=folder/('review-role-corrected.md' if correction else 'review.md');path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    machine_review=OUT/'reviews'/item/('economic-review-role-corrected.json' if correction else 'economic-review.json');machine_review.parent.mkdir(parents=True,exist_ok=True)
    er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(path),analysis=analysis,
       evidence_refs=[reference(result_path(item)),reference(folder/'metrics.json'),reference(folder/'qualification.json'),reference(folder/'first-targets.csv'),reference(folder/'first-orders.csv')]+([reference(folder/'review.md'),reference(folder/'judgment-role-corrected.json'),reference(ROOT/'src/quant_research/lanes/stocks.py'),reference(ROOT/'tools/research'/RUN/'study_v2.py')] if correction else []),output=machine_review)
    record_delivery(l,item_id=result['delivery_comparison_id']+(':economic-review-role-correction' if correction else ':economic-review'),comparison_id=result['delivery_comparison_id'],classification='variant' if item in ('FIRE50-01','FIRE50-02','FIRE50-05') else 'new',status='completed',result_ref=reference(result_path(item)),economic_review_ref=er)
    write_json(REPORT/'receipts'/(item+('-review-role-correction.json' if correction else '-review-order.json')),{'item_id':item,'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
       'completed_candidates_at_review':[p.parent.name for p in (OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json')],'review_ref':er})
    # Full 1872-reference inspection is performed at the first and final task
    # progress check. Registering subsequent reviews does not recompute books.
    if item=='FIRE50-01' and not correction:
        p=task_progress(l);write_json(REPORT/'receipts/task-progress-after-first.json',p);print(item,{k:p[k] for k in ['N','M','R','ready']},flush=True)
    else:
        print(item,'economic review registered',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','register']);p.add_argument('item');p.add_argument('--correction',action='store_true');args=p.parse_args()
    if args.action=='register':register(args.item,correction=args.correction)
    else:prepare(args.item)
