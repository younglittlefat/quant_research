"""FIRE78 actual native book metrics; no strategy execution or economic conclusions."""
import argparse,importlib.util,json
from importlib.machinery import SourceFileLoader
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics,paired_metrics
from study import ROOT,RUN,OUT,REPORT,TITLES,CLASS,ledger,policy,normal_roles
from paths import result_path,account_cache
KEY_BY_ITEM={f'FIRE78-{i:02}':k for i,k in enumerate(policy.KEYS,1)}
PARENT_ROLES=dict(zip(policy.KEYS,['同股票greedy但债参考为0','先前恰上限条件发生比例','正收益前状态的后一期正总体方差+Vpositive','同CFO/准确上年资产','同中心四阶未标准化低原值-m4']))
def pct(v):return f'{100*v:.3f}%'

def prepare(item):
    result=read_json(result_path(item));folder=OUT/'analysis'/item;folder.mkdir(parents=True,exist_ok=True)
    cache=account_cache(item);refs={**result['accounts'],**result['base_accounts']}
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
    by={r['role']:r for r in rows};comparisons={};cash=[];exposures={};attribution={};cash_concentration={};capital_concentration={}
    for control in policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']:
        comparisons[control]={}
        for suffix in ['', '_cost','_delay','_withdrawal','_withdrawal_cost']:
            a=books['candidate'+suffix]['daily_equity'].set_index('trade_date').daily_return
            b=books[control+suffix]['daily_equity'].set_index('trade_date').daily_return
            comparisons[control][suffix or 'normal']=paired_metrics(a,b)
    for role in [p+s for p in normal_roles(KEY_BY_ITEM[item])+['base:candidate'] for s in ('_withdrawal','_withdrawal_cost')]:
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
        issuer=paid.groupby('ts_code').cash.sum().sort_values(ascending=False) if len(paid) else pd.Series(dtype=float)
        shares=issuer/issuer.sum() if issuer.sum()>0 else issuer
        stock_issuer=issuer.drop(index=['511010.SH','511260.SH','518880.SH'],errors='ignore')
        stock_shares=stock_issuer/stock_issuer.sum() if stock_issuer.sum()>0 else stock_issuer
        months=paid.groupby(pd.to_datetime(paid.trade_date).dt.to_period('M')).cash.sum() if len(paid) else pd.Series(dtype=float)
        cash_concentration[role]={'issuer_hhi':float((shares**2).sum()),'top_issuer':issuer.index[0] if len(issuer) else None,
            'top_issuer_share':float(shares.iloc[0]) if len(shares) else 0.,'positive_payment_months':int(months.gt(0).sum()),
            'largest_payment_month_share':float(months.max()/amount) if amount>0 else 0.,'issuer_count':len(issuer),
            'stock_only_issuer_hhi':float((stock_shares**2).sum()),'stock_paid_cny':float(stock_issuer.sum()),
            'stock_paid_share_of_all':float(stock_issuer.sum()/amount) if amount>0 else 0.}
    for role in normal_roles(KEY_BY_ITEM[item])+['base:candidate']:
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
        stockpo=po[po.group.eq('stocks')&po.market_value.gt(0)]
        mv=stockpo.groupby('trade_date').market_value.transform('sum')
        daily_hhi=(stockpo.market_value/mv).pow(2).groupby(stockpo.trade_date).sum()
        stock_pnl=contribution.drop(index=['511010.SH','511260.SH','518880.SH'],errors='ignore').abs()
        capital_concentration[role]={'mean_active_stock_market_value_hhi':float(daily_hhi.mean()) if len(daily_hhi) else None,
          'top5_abs_stock_pnl_share':float(stock_pnl.nlargest(5).sum()/stock_pnl.sum()) if stock_pnl.sum()>0 else None}
    diffs={}
    ccon=books['candidate']['positions'].groupby('ts_code').pnl_contribution_cny.sum()
    for ctrl in policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']:
        bcon=books[ctrl]['positions'].groupby('ts_code').pnl_contribution_cny.sum();delta=ccon.sub(bcon,fill_value=0)
        delta=delta[delta.index.isin(set(ccon.index)|set(bcon.index))].sort_values()
        diff=float(delta.sum());saving=by[ctrl]['cost_cny']-by['candidate']['cost_cny']
        diffs[ctrl]={'net_pnl_difference_cny':diff,'cost_saving_cny':saving,'fixed_book_gross_addback_difference_cny':diff-saving,
                    'top5':delta.tail(5).sort_values(ascending=False).to_dict(),'bottom5':delta.head(5).to_dict()}
    cd=books['candidate']['daily_equity'].set_index('trade_date').daily_return;yearly={}
    for ctrl in policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']:
        bd=books[ctrl]['daily_equity'].set_index('trade_date').daily_return
        yearly[ctrl]=[{'year':int(y),**paired_metrics(cd[cd.index.year==y],bd[bd.index.year==y])} for y in sorted(cd.index.year.unique())]
    nav=books['candidate']['daily_equity'].set_index('trade_date').nav_cny;dd=nav/nav.cummax()-1;trough=dd.idxmin();peak=nav.loc[:trough].idxmax()
    mandate=ledger().mandate(ledger().status()['state']);qref=mandate['qualification']['entrypoint'];qp=verify_ref(qref,ROOT)
    spec=importlib.util.spec_from_file_location('fire78_qualification',qp,loader=SourceFileLoader('fire78_qualification',str(qp)));qual=importlib.util.module_from_spec(spec);spec.loader.exec_module(qual)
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
      'cash_concentration':cash_concentration,'capital_concentration':capital_concentration,
      'yearly':yearly,'drawdown_window':{'peak':str(peak.date()),'trough':str(trough.date())},'qualification':q,
      'treasury':treasury,'result_ref':reference(result_path(item)),'source_identities':refs['candidate']['identity']['sources']}
    books['candidate']['frozen_targets'].head(12).to_csv(folder/'first-targets.csv',index=False,encoding='utf-8')
    books['candidate']['orders'].query('fill_quantity != 0').head(12).to_csv(folder/'first-orders.csv',index=False,encoding='utf-8')
    write_json(folder/'metrics.json',summary)
    key=KEY_BY_ITEM[item]
    small={'item_id':item,'candidate':by['candidate'],'control':by['control'],'diagnostic_parent':by['parent'],
       'extra_control':by.get('extra'),
       'diagnostic_parent_role':PARENT_ROLES[key],'deployed_base':by['base:candidate'],
       'withdrawal':by['candidate_withdrawal'],'double_cost_withdrawal':by['candidate_withdrawal_cost'],
       'net_paid_coverage':cash[0]['net_paid_coverage'],
       'annual_return_gaps':{x:{k:y['annual_return_gap'] for k,y in z.items()} for x,z in comparisons.items()},
       'qualification':q,'result_ref':reference(result_path(item)),'detail_ref':reference(folder/'metrics.json')}
    report_folder=REPORT/'candidates'/item;report_folder.mkdir(parents=True,exist_ok=True)
    write_json(report_folder/'metrics-summary.json',small)
    print(json.dumps({'item':item,'candidate':by['candidate']['annual_return'],'control':by['control']['annual_return'],
      'diagnostic_parent':by['parent']['annual_return'],'base':by['base:candidate']['annual_return'],
      'withdrawal_wealth':by['candidate_withdrawal']['total_wealth_cny'],'net_paid_coverage':cash[0]['net_paid_coverage'],
      'qualification':q},ensure_ascii=False),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('item');prepare(p.parse_args().item)
