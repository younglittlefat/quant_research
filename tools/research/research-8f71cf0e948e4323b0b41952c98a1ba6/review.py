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
from study import ROOT,RUN,OUT,REPORT,TITLES,CLASS,ledger,policy,normal_roles

KEY_BY_ITEM={f'FIRE77-{i:02}':k for i,k in enumerate(policy.KEYS,1)}

PARENT_ROLES=dict(zip(policy.KEYS,[
 '低原值beta；control为同mask连续共同下行二阶幅度负值，extra为自身原值低方差',
 '有符号投资损失调节负值/上年资产；control现金投资收益/资产，extraCFO/资产，gross低毛规模',
 '当年投资损失调节低绝对规模/上年资产；control当年公允价值调节低绝对规模，extraCFO/资产',
 '实际CFO年度低绝对变化/上年资产；control当年税费实付低规模，extra当年CFO/资产',
 'F65-02逐股三年最弱年现金率同公式在本轮池和40%配置重建；control三年均值，extraTTM已付率']))
ROLE_LEAD=dict(zip(policy.KEYS,[
 '自身与最终leave-one-out peer共同有效120窗的各自线性下四分位，严格低于分位点的联合低频率；实际边际频率与同值影响分列，非渐近尾依赖。',
 '低绝对列示现金投资收益加有符号间接投资损失调节/上年资产；部分列示差额，非完整应计桥/现金转换率；零平台代码破同分无经济优先含义。',
 '两年公允价值变动损失调节绝对变化/上年资产的低值，在至少一年实际非零的共同池；非股票估值波动或CFO残差。',
 '实际支付各项税费的年际低绝对变化/上年资产；包含VAT等，非所得税率或所得税不确定性。',
 '逐槽最大化已选三年现金向量和的最弱年，主分同分以该股三年均值后代码；非全局最优/未来支付保证，mean破同分影响与互补目标分列。']))

from paths import result_path,account_cache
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
    spec=importlib.util.spec_from_file_location('fire51_qualification',qp,loader=SourceFileLoader('fire51_qualification',str(qp)));qual=importlib.util.module_from_spec(spec);spec.loader.exec_module(qual)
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
       'extra_control':by.get('extra'),'gross_control':by.get('gross'),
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

def register(item,revision='',notes_variant=''):
    folder=REPORT/'candidates'/item
    detail=OUT/'analysis'/item
    suffix=('-'+revision) if revision else ''
    note_path=folder/('judgment-'+notes_variant+'.json' if notes_variant else 'judgment'+suffix+'.json')
    m=read_json(detail/'metrics.json');notes=read_json(note_path);result=read_json(result_path(item));l=ledger()
    rows=m['roles'];by={r['role']:r for r in rows};c=by['candidate'];b=by['base:candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost']
    cash=m['cash_bridges'][0];cash_cost=m['cash_bridges'][1]
    delta=m['contribution_differences']['parent'];att=m['attribution']['candidate'];cmp=m['comparisons']
    worst=min(m['yearly']['base:candidate'],key=lambda r:r['annual_return_gap'])
    fail='、'.join(k for k,v in m['qualification']['checks'].items() if not v)
    key=KEY_BY_ITEM[item]
    analysis={
      'hypothesis':TITLES[key]+'。'+notes['mechanism'],
      'pnl_drivers':f"实际净财富变动{c['total_wealth_cny']-1e6:,.2f}元；股票净贡献{att['stocks_pnl_cny']:,.2f}元、两国债{att['government_pnl_cny']:,.2f}元；贡献排序最高五项{att['top5']}，最低五项{att['bottom5']}，符号按实值。相对parent（{PARENT_ROLES[key]}）净利润差{delta['net_pnl_difference_cny']:,.2f}；候选实际费税较parent{'少' if delta['cost_saving_cny']>=0 else '多'}{abs(delta['cost_saving_cny']):,.2f}元，固定账簿毛加回差{delta['fixed_book_gross_addback_difference_cny']:,.2f}元；毛加回差与有符号成本节省相加为净差，该毛加回不是零成本反事实。"+notes['findings'],
      'risk_and_regimes':f"候选/真实Base净年化{pct(c['annual_return'])}/{pct(b['annual_return'])}、波动{pct(c['annual_volatility'])}/{pct(b['annual_volatility'])}、回撤幅度{pct(-c['max_drawdown'])}/{pct(-b['max_drawdown'])}。最差相对Base年度{worst['year']}、年化差{100*worst['annual_return_gap']:+.3f}pp，最大回撤峰/谷{m['drawdown_window']}。年度是账户切片而非独立cohort。"+notes['risk']+f" 全期969会话；普通新规则{read_json(detail/'active-window.json')['roles']['candidate']['first_execution']}起{read_json(detail/'active-window.json')['roles']['candidate']['new_rule_sessions']}会话，T+2自其实际延迟执行日对齐{read_json(detail/'active-window.json')['roles']['candidate_delay']['new_rule_sessions']}会话；原账户切片不构成新cohort。",
      'cost_and_exposure':f"普通账户费用{c['cost_cny']:,.2f}=交易费{c['trade_fee_cny']:,.2f}+已发生股息税{c['dividend_tax_cny']:,.2f}元，{c['filled_orders']}笔成交。实际平均市值/NAV暴露{m['exposures']}。普通提款NAV{w['terminal_nav_cny']:,.2f}元、含已付提款财富{w['total_wealth_cny']:,.2f}元、双费提款NAV{wc['terminal_nav_cny']:,.2f}元、财富{wc['total_wealth_cny']:,.2f}元。已付现金{cash['cash_paid_cny']:,.2f}元、已发生税{cash['tax_paid_cny']:,.2f}元，净实付覆盖提款{100*cash['net_paid_coverage']:.2f}%；双费净实付覆盖{100*cash_cost['net_paid_coverage']:.2f}%。普通/双费提款{w['withdrawal_cny']:,.2f}/{wc['withdrawal_cny']:,.2f}元，储备不足{w['reserve_breaches']}/{wc['reserve_breaches']}日，强卖{w['forced_sales']}/{wc['forced_sales']}次。原生摘要资产分类unknown、储备余额未独立持久化；暴露为研究者按两国债代码/黄金518880/准入股票的实际载体附加映射。原生reserve_breach的阈值为max(0,80000-monthly_due)-1e-6，提款日扣当日应付额，不能称每天固定8万元；固定8万元收盘现金观察另列reserve-semantics.json，不改变冻结原生资格指标。现金桥余额误差{cash['bridge_residual_cny']:.4f}元；应收与卖出本金不作股息，费税已入NAV不重复扣。",
      'controls_and_qualification':notes['controls']+f" 原目标形成差{result['interventions']}，原12次门通过={result['qualification']['target_interventions_passed']}，完整描述性账户不豁免该门；原资格函数失败项：{fail}。共同统计family为预注册五项FIRE77-01..05；单项原生holm_family=1不赋科学资格，五项原p用公共holm汇总仅描述。独立功效评价器未运行，目标形成差、实际成交、来源发布和统计功效不能互换；现有财报修订版非首发PIT，窗口已暴露。原生理论国债参考普通年化/波动/回撤{pct(m['treasury']['metrics']['annual_return'])}/{pct(m['treasury']['metrics']['annual_volatility'])}/{pct(-m['treasury']['metrics']['max_drawdown'])}，含原理论容量例外，只作机会成本。",
      'decision':notes['decision']+' 未排除解释：'+notes['unresolved']+' 最小改变判断的检查：'+notes['minimum_evidence']+' 本旧窗不构成正式替代或新认证Base，不改变生产。'}
    lines=[f'# {item}：{m["name"]}','',
           '2022-01-04—2025-12-31，969会话，100万元空仓；60会话形成。候选/必要控制股票40%（十股各4%）、两债35%/15%、约10%当时NAV目标现金，非固定8万元加2万元。'+ROLE_LEAD[key]+'真实部署Base每日carry，资产池与配置不同。`parent` 为'+PARENT_ROLES[key]+'；`reverse` 为反向规则。',
           '', '| 角色 | 净年化 | 波动 | 回撤幅度 | 交易费/元 | 股息税/元 |', '|---|---:|---:|---:|---:|---:|']
    lines += [f"| {r['role']} | {pct(r['annual_return'])} | {pct(r['annual_volatility'])} | {pct(-r['max_drawdown'])} | {r['trade_fee_cny']:,.2f} | {r['dividend_tax_cny']:,.2f} |" for r in rows]
    for title,text in zip(['机制与历史判断','盈亏来源','风险与坏阶段','实际仓位、成本和现金','控制与资格','决定和重开条件'],analysis.values()):
        lines+=['',f'## {title}','',text]
    lines+=['','| 对照 | 普通收益差/pp | 波动差/pp | 回撤幅度差/pp | 双费收益差/pp | T+2收益差/pp | 提款收益差/pp | 双费提款收益差/pp |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for role,pairs in cmp.items():
        n=pairs['normal'];lines.append(f"| {role} | {100*n['annual_return_gap']:+.3f} | {100*n['volatility_increment']:+.3f} | {100*n['drawdown_increment']:+.3f} | {100*pairs['_cost']['annual_return_gap']:+.3f} | {100*pairs['_delay']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal_cost']['annual_return_gap']:+.3f} |")
    lines+=['',f"原生比较结果SHA `{reference(result_path(item))['sha256']}`，详细账户核算SHA `{reference(detail/'metrics.json')['sha256']}`；完整经济摘要保存在session artifacts/NAS。",'',
            '[指标小摘要](metrics-summary.json)；收益前[冻结计划](../../plan.md)、[来源审计](../../../../artifacts/research-sessions/research-8f71cf0e948e4323b0b41952c98a1ba6/source-audit-v2.json)、[目标预检](../../../../artifacts/research-sessions/research-8f71cf0e948e4323b0b41952c98a1ba6/target-preflight.json)及方向草案旧版保留。']
    path=folder/('review'+suffix+'.md');path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    machine_review=OUT/'reviews'/item/('economic-review'+suffix+'.json');machine_review.parent.mkdir(parents=True,exist_ok=True)
    summary_path=folder/('metrics-summary'+suffix+'.json')
    if not summary_path.exists():summary_path=folder/'metrics-summary.json'
    evidence=[reference(result_path(item)),reference(detail/'metrics.json'),reference(detail/'qualification.json'),
              reference(detail/'first-targets.csv'),reference(detail/'first-orders.csv'),
              reference(summary_path),reference(note_path)]
    if notes_variant:
        evidence += [reference(folder/'judgment.json'),reference(folder/'explanation-correction.json')]
    if revision:
        evidence += [reference(folder/'review.md'),reference(folder/'judgment.json'),reference(folder/'explanation-correction.json')]
    if (detail/'quarter-source-diagnostic.json').exists(): evidence.append(reference(detail/'quarter-source-diagnostic.json'))
    if (detail/'price-source-diagnostic.json').exists(): evidence.append(reference(detail/'price-source-diagnostic.json'))
    if (detail/'cash-pressure-diagnostic.json').exists(): evidence.append(reference(detail/'cash-pressure-diagnostic.json'))
    if (detail/'paid-quarter-diagnostic.json').exists(): evidence.append(reference(detail/'paid-quarter-diagnostic.json'))
    if (detail/'double-fee-withdrawal-path.json').exists(): evidence.append(reference(detail/'double-fee-withdrawal-path.json'))
    if (detail/'debt-source-decomposition.json').exists(): evidence.append(reference(detail/'debt-source-decomposition.json'))
    if (detail/'runway-path-v2.json').exists(): evidence.append(reference(detail/'runway-path-v2.json'))
    if (detail/'budget-switch-audit.json').exists(): evidence.append(reference(detail/'budget-switch-audit.json'))
    if (detail/'source-tie-audit.json').exists(): evidence.append(reference(detail/'source-tie-audit.json'))
    if (detail/'target-execution-audit.json').exists(): evidence.append(reference(detail/'target-execution-audit.json'))
    if (detail/'active-window.json').exists(): evidence.append(reference(detail/'active-window.json'))
    for name in ('company-action-note.json','company-action-date-correction.json','residual-score-note.json','issuer-holder-eligibility.json'):
        if (detail/name).exists():evidence.append(reference(detail/name))
    if (detail/'company-action-note-v2.json').exists():evidence.append(reference(detail/'company-action-note-v2.json'))
    evidence.append(reference(detail/'participation-audit.json'))
    if (detail/'target-weight-audit.json').exists():evidence.append(reference(detail/'target-weight-audit.json'))
    if (detail/'source-diagnostic.json').exists():evidence.append(reference(detail/'source-diagnostic.json'))
    if (detail/'source-diagnostic-financial.json').exists():evidence.append(reference(detail/'source-diagnostic-financial.json'))
    if (detail/'classification-gap.json').exists():evidence.append(reference(detail/'classification-gap.json'))
    if (detail/'classification-gap-v2.json').exists():evidence.append(reference(detail/'classification-gap-v2.json'))
    if (folder/'explanation-correction-classification-v3.json').exists():evidence.append(reference(folder/'explanation-correction-classification-v3.json'))
    if (folder/'human-quantity-correction-v3.json').exists():evidence.append(reference(folder/'human-quantity-correction-v3.json'))
    if (detail/'forced-sale-detail.json').exists():evidence.append(reference(detail/'forced-sale-detail.json'))
    if (detail/'reserve-semantics.json').exists():evidence.append(reference(detail/'reserve-semantics.json'))
    if (detail/'selected-source-counts.json').exists():evidence.append(reference(detail/'selected-source-counts.json'))
    if (detail/'cash-vector-evidence.json').exists():evidence.append(reference(detail/'cash-vector-evidence.json'))
    if (detail/'sell-execution-audit.json').exists(): evidence.append(reference(detail/'sell-execution-audit.json'))
    if (OUT/'target-only-diagnostics-v1.json').exists():
        evidence.append(reference(OUT/'target-only-diagnostics-v1.json'))
    er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(path),analysis=analysis,
       evidence_refs=evidence,output=machine_review)
    record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review'+suffix,comparison_id=result['delivery_comparison_id'],
       classification=CLASS[key],status='completed',
       result_ref=reference(result_path(item)),economic_review_ref=er)
    write_json(REPORT/'receipts'/(item+'-review-order'+suffix+'.json'),{'item_id':item,'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
       'completed_candidates_at_review':[p.parent.name for p in (OUT/'campaign').glob('*/bank_fire_cashflow/items/*/result.json')],
       'review_ref':er,'comparison_result_ref':reference(result_path(item))})
    if item=='FIRE77-01' and not revision:
        p=task_progress(l);write_json(REPORT/'receipts'/('task-progress-after-first'+suffix+'.json'),p)
        print(item,{k:p[k] for k in ['N','M','R','ready']},flush=True)
    else: print(item,'economic review and delivery registered',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','register']);p.add_argument('item');p.add_argument('--revision',default='');p.add_argument('--notes-variant',default='');args=p.parse_args()
    if args.action=='register':register(args.item,args.revision,args.notes_variant)
    else:prepare(args.item)

