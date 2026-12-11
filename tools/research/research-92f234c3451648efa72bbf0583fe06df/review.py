"""Economic review of actual native accounts, before later candidates execute."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,importlib.util
from importlib.machinery import SourceFileLoader
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import metrics,paired_metrics
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference,economic_review,record_delivery
from study_v3 import ROOT,RUN,OUT,REPORT,MODELS,ledger

EXPLANATIONS = {
 'FIRE43-01':'保留Round8首项的10只会计筛选股票。对股票75%权重用形成日Σ股票权重×各股vol120保守完全相关代理只向下缩放至6%风险预算，国债17.5%/7.5%不变；控制是同10股固定25%股票，parent为原75%股票。预计风险不是实际波动保证，预留现金不是新增提款规则。',
 'FIRE43-02':'同10股按形成日vol120的倒数分配25%股票，单股5%封顶不再次归一；控制同10股固定等权25%，parent原75%。收益差首先回答个股逆波动加权是否优于简单等权，不能把缩小股票仓位全算成选股能力。',
 'FIRE43-03':'移除Base银行/黄金和会计双指标，在原PIT广泛股票池和正历史payout资格内按vol120选低波前10，每行业至多2只，每只2.5%；国债45%/15%。payout是过往三财政年已实施分红年度数/3，不是股息率。控制为同业规模/流动性/beta近邻，反向为高波动。',
 'FIRE43-04':'只有两只真实国债ETF，511260权重0.425+0.325*tanh(两券63日含已发生派息收益差/0.02)，511010补至85%；固定控制各42.5%，反向信号取负。没有使用实时持债久期、收益率曲线或未来派息，不声称获得无风险收益或测得期限溢价。',
 'FIRE43-05':'收益前固定为低波股票和国债相对强弱各半，控制为两项各自控制各半。股票目标12.5%、国债72.5%、现金15%；parent复用低波股票单项，另与纯债单项实际账户比较。未按已知收益选择比例。',
}

def decision_text(ident,c,by,result):
 gap=result['comparison']['annual_return_gap'];risk=result['comparison']['drawdown_increment']
 verdict='相对简单控制没有收益增量' if gap<=0 else ('有历史收益增量但回撤更大' if risk>0 else '有历史收益增量且本窗回撤不增')
 specific={
 'FIRE43-01':'风险预算首先与同股固定25%控制比较，原75%父项只用于说明减仓的收益风险取舍；不能单靠击败高波动父项证明动态预算有效。',
 'FIRE43-02':'固定25%等权控制直接检验个股逆波动加权价值；封顶未再归一及实际成交会带来现金差，不能只归因于风险预测。',
 'FIRE43-03':'低波筛选与同行业近邻仍有实际beta/现金差；它是独立于Base的可执行分散路径，收益能否覆盖退休支出不能从payout字段直接推出。',
 'FIRE43-04':'即使波动很低，纯债收益若不足首年4%提款也存在长期购买力/本金耗损风险；四年提款成功不证明永续，历史国债上涨不能当无风险常数。',
 'FIRE43-05':'固定各半只检验这一个分散配置，不允许按已知结果改配比；相比纯债收益与权益风险、相比股票单项降风险与收益损失均需同时披露。'}[ident]
 return verdict+'。'+specific+' 完整描述性比较已交付，保留真实Base；本次实现无正式替代或未来确认资格，不扩大成整个机制无效。'

def pct(x):return f'{100*x:.2f}%'

def treasury():
    result_path=Path('D:/git/quant-research/artifacts/round7-treasury/reference-matrix/result.json')
    result=read_json(result_path)
    cell=next(c for c in result['cells'] if c['cell_id']=='511010_theoretical_initial_buy_hold_v1/2022-01-04__2025-12-31/normal')
    mp=verify_ref(cell['manifest_ref'],ROOT);m=read_json(mp);d=pd.read_parquet(mp.parent/'daily_equity.parquet')
    assert len(d)==969 and str(pd.Timestamp(d.trade_date.iloc[0]).date())=='2022-01-04' and str(pd.Timestamp(d.trade_date.iloc[-1]).date())=='2025-12-31'
    return {'cell_id':cell['cell_id'],'manifest_ref':cell['manifest_ref'],'review_ref':cell['review_ref'],
        'source_identity':m['identity']['sources'],'identity':m['identity'],'metrics':metrics(d.daily_return),
        'total_cost_cny':float(d.cost_cny.sum()),'terminal_nav_cny':float(d.nav_cny.iloc[-1]),
        'scope':'same dates/capital; different frozen v2 reference source and theoretical capacity exception; descriptive opportunity cost, not same-source causal comparison'}

def review_item(result_path):
    l=ledger(); result=read_json(result_path); ident=result['item_id']; folder=REPORT/'candidates'/ident
    folder.mkdir(parents=True,exist_ok=True); proof_path=folder/'economic-review.json'
    if proof_path.exists():return read_json(folder/'metrics.json')
    refs={**result['accounts'],**result['base_accounts']};cache=RunStore(OUT/'campaign/_accounts')
    books={};rows=[];max_capacity=0
    for role,ref in refs.items():
        tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True); books[role]=tables
        d=tables['daily_equity'];o=tables['orders'];filled=o[o.fill_quantity.ne(0)]
        ratios=filled.fill_quantity.abs()*filled.execution_price/filled.adv20_cny
        max_capacity=max(max_capacity,float(ratios.max()) if len(ratios) else 0)
        fee=float(o.fee_cny.sum());tax=float(o.dividend_tax_cny.sum());cost=float(d.cost_cny.sum())
        assert abs(fee+tax-cost)<.01
        rows.append({'role':role,**metrics(d.daily_return),'cost_cny':cost,'trade_fee_cny':fee,'dividend_tax_cny':tax,
            'cash_fraction_mean':float((d.cash_cny/d.nav_cny).mean()),'exposure_mean':float(d.exposure.mean()),
            'withdrawal_cny':float(d.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),
            'reserve_breaches':int(d.reserve_breach.sum()),'forced_sales':int(d.forced_sale_count.sum()),
            'terminal_nav_cny':float(d.nav_cny.iloc[-1]),'total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),
            'filled_orders':len(filled),'unique_securities':int(tables['positions'].loc[tables['positions'].position_after.gt(0),'ts_code'].nunique())})
    by={r['role']:r for r in rows}; c,b=by['candidate'],by['base:candidate'];main=result['base_comparisons']['base:candidate']
    w=by['candidate_withdrawal'];withdraw=result['base_comparisons']['base:candidate_withdrawal']
    mandate=l.mandate(l.status()['state']);qref=mandate['qualification']['entrypoint'];qp=verify_ref(qref,ROOT)
    spec=importlib.util.spec_from_file_location('r9_fire_qualification',qp,loader=SourceFileLoader('r9_fire_qualification',str(qp)))
    qual=importlib.util.module_from_spec(spec);spec.loader.exec_module(qual)
    evidence={'roles':list(qual.REQUIRED_ROLES),'audits':{r:refs[r]['audit'] for r in qual.REQUIRED_ROLES},
        'source':{'point_in_time_certified':False},
        'risk':{'max_adv_participation':max_capacity,'return_gap':main['annual_return_gap'],
            'volatility_increment':main['volatility_increment'],'drawdown_increment':main['drawdown_increment'],
            'reverse_beaten':result['reverse_comparison']['annual_return_gap']>0,
            'cost_positive':result['base_comparisons']['base:candidate_cost']['annual_return_gap']>=0,
            'delay_positive':result['base_comparisons']['base:candidate_delay']['annual_return_gap']>=0},
        'household':{'unmet_withdrawal_cny':max(by[r]['unmet_withdrawal_cny'] for r in ('candidate_withdrawal','candidate_withdrawal_cost')),
            'reserve_breaches':max(by[r]['reserve_breaches'] for r in ('candidate_withdrawal','candidate_withdrawal_cost')),
            'withdrawal_gap_positive':withdraw['annual_return_gap']>=0,
            'reconciled':all(refs[r]['audit']['status']=='passed' for r in qual.REQUIRED_ROLES)}}
    qualified=qual.assess_native(evidence);write_json(folder/'qualification.json',{'evaluator_ref':qref,'native_evidence':evidence,'result':qualified})
    p=books['candidate']['positions'];contrib=p.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
    attribution={'bottom3':contrib.head(3).to_dict(),'top3':contrib.tail(3).sort_values(ascending=False).to_dict(),
        'stock_pnl_cny':float(contrib[~contrib.index.isin(['511010.SH','511260.SH'])].sum()),
        'government_pnl_cny':float(contrib.reindex(['511010.SH','511260.SH']).fillna(0).sum())}
    cd=books['candidate']['daily_equity'].set_index('trade_date').daily_return
    bd=books['base:candidate']['daily_equity'].set_index('trade_date').daily_return
    yearly=[{'year':int(y),**paired_metrics(cd[cd.index.year==y],bd[bd.index.year==y])} for y in sorted(cd.index.year.unique())]
    worst=min(yearly,key=lambda r:r['annual_return_gap']);gov=treasury()
    targets=books['candidate']['frozen_targets'];first=pd.Timestamp(targets.formation_date.min())
    target0=targets[targets.formation_date.eq(first)][['formation_date','ts_code','target_weight','available_at','feature']].copy()
    target0.to_csv(folder/'first-targets.csv',index=False,encoding='utf-8')
    sample=books['candidate']['orders'].query('fill_quantity != 0').head(12)
    sample.to_csv(folder/'first-orders.csv',index=False,encoding='utf-8')
    details={'item_id':ident,'name':result['design']['mechanism'],'cohort':{'start':'2022-01-04','end':'2025-12-31','sessions':969,'initial_cash':1_000_000},
        'roles':rows,'base_comparison':main,'withdrawal_base_comparison':withdraw,'yearly_vs_base':yearly,
        'attribution':attribution,'qualification':qualified,'treasury_reference':gov,'result_ref':reference(result_path),
        'code_ref':reference(ROOT/'tools/research'/RUN/'study_v3.py'),'source_identities':refs['candidate']['identity']['sources']}
    write_json(folder/'metrics.json',details)
    parent_comparison=paired_metrics(books['candidate']['daily_equity'].daily_return,books['parent']['daily_equity'].daily_return)
    details['parent_comparison']=parent_comparison
    details['control_name']={'FIRE43-01':'同股票固定25%权重','FIRE43-02':'同股票固定25%等权','FIRE43-03':'同业风险近邻','FIRE43-04':'两国债各42.5%','FIRE43-05':'两项去机制控制各半'}[ident]
    write_json(folder/'metrics.json',details)
    fail='、'.join(k for k,v in qualified['checks'].items() if not v)
    top='、'.join(f'{k} {v:+,.0f}元' for k,v in attribution['top3'].items())
    bottom='、'.join(f'{k} {v:+,.0f}元' for k,v in attribution['bottom3'].items())
    analysis={
      'hypothesis':EXPLANATIONS[ident]+' 前两项父项仍是两财务百分位较小值的行业/规模/流动性/beta/波动残差选股；经营现金不是实际股息。所有候选60交易日形成，真实8%提款准备规则不变。',
      'pnl_drivers':f"普通净财富增加{c['total_wealth_cny']-1e6:,.0f}元；股票账表贡献{attribution['stock_pnl_cny']:,.0f}元、国债贡献{attribution['government_pnl_cny']:,.0f}元。主要正贡献{top}，负贡献{bottom}。这是实际持仓记账归因，包含资产配置、选股及现金的共同作用，不当单一机制的因果alpha；下方同源必要控制与parent为实际重放账户。",
      'risk_and_regimes':f"候选/部署Base年化收益{pct(c['annual_return'])}/{pct(b['annual_return'])}，年化波动{pct(c['annual_volatility'])}/{pct(b['annual_volatility'])}，最大回撤{pct(c['max_drawdown'])}/{pct(b['max_drawdown'])}。收益差{100*main['annual_return_gap']:+.2f}个百分点、波动增量{100*main['volatility_increment']:+.2f}个百分点、回撤幅度增量{100*main['drawdown_increment']:+.2f}个百分点。最差相对年度{worst['year']}，年化收益差{100*worst['annual_return_gap']:+.2f}个百分点。年度是长账户切片，不是新独立cohort。",
      'cost_and_exposure':f"平均投入{pct(c['exposure_mean'])}、现金{pct(c['cash_fraction_mean'])}，{c['filled_orders']}笔成交，{c['unique_securities']}只实际证券。总成本{c['cost_cny']:,.2f}元=交易费用{c['trade_fee_cny']:,.2f}+股息补税{c['dividend_tax_cny']:,.2f}；Base总成本{b['cost_cny']:,.2f}=交易费用{b['trade_fee_cny']:,.2f}+补税{b['dividend_tax_cny']:,.2f}。累计提款{w['withdrawal_cny']:,.2f}元、期末剩余资产{w['terminal_nav_cny']:,.2f}元、含提款总财富{w['total_wealth_cny']:,.2f}元、未满足{w['unmet_withdrawal_cny']:,.2f}元，储备不足{w['reserve_breaches']}日，被迫卖出{w['forced_sales']}次。首期真实目标/成交另存，目标不冒充实际持仓。",
      'controls_and_qualification':f"相对冻结必要控制年化收益差{100*result['comparison']['annual_return_gap']:+.2f}个百分点，反向控制{100*result['reverse_comparison']['annual_return_gap']:+.2f}；同源同cohort真实部署Base的两倍费用/延迟/提款差分别{100*result['base_comparisons']['base:candidate_cost']['annual_return_gap']:+.2f}/{100*result['base_comparisons']['base:candidate_delay']['annual_return_gap']:+.2f}/{100*withdraw['annual_return_gap']:+.2f}个百分点。原11角色资格函数实际计算失败项：{fail}。保留runner原统计结果，独立样本资格为假。国债对应{gov['cell_id']}，收益/波动/回撤{pct(gov['metrics']['annual_return'])}/{pct(gov['metrics']['annual_volatility'])}/{pct(gov['metrics']['max_drawdown'])}；其v2源和理论容量豁免不同于新候选v3，只有同日期/资本机会成本意义，不能当作同源因果增量。",
      'decision':f"相对必要控制收益差{100*result['comparison']['annual_return_gap']:+.3f}pp、波动增量{100*result['comparison']['volatility_increment']:+.3f}pp、回撤幅度增量{100*result['comparison']['drawdown_increment']:+.3f}pp。相对parent收益差{100*parent_comparison['annual_return_gap']:+.3f}pp。"+decision_text(ident,c,by,result)}
    p0=by['parent']; ctrl=by['control']
    analysis['controls_and_qualification']+=f" 必要控制普通收益/波动/回撤{pct(ctrl['annual_return'])}/{pct(ctrl['annual_volatility'])}/{pct(ctrl['max_drawdown'])}；parent为{pct(p0['annual_return'])}/{pct(p0['annual_volatility'])}/{pct(p0['max_drawdown'])}。候选/控制/parent实际平均投入{pct(c['exposure_mean'])}/{pct(ctrl['exposure_mean'])}/{pct(p0['exposure_mean'])}；目标预算不保证实际仓位匹配，不能把现金降风险当预测技能。"
    report=folder/'review.md'
    lines=[f'# {ident}：{details["name"]}','', '2022-01-04—2025-12-31，969交易日；每账户100万元空仓。11原生角色＋必要parent五场景＋5真实部署Base场景完整比较；同身份账户复用。','',
      '| 角色 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | 交易费/元 | 股息补税/元 | 总成本/元 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|']
    lines += [f"| {r['role']} | {pct(r['annual_return'])} | {pct(r['annual_volatility'])} | {pct(r['max_drawdown'])} | {r['sharpe']:.3f} | {r['trade_fee_cny']:,.2f} | {r['dividend_tax_cny']:,.2f} | {r['cost_cny']:,.2f} |" for r in rows]
    for title,value in zip(('假设与公式核对','收益来源','风险与阶段','成本仓位与现金流','控制与科学资格','研究决定'),analysis.values()):lines+=['',f'## {title}','',value]
    lines+=['','经济解释依据：[冻结研究代码](../../../../tools/research/'+RUN+'/study_v3.py)、[首期目标](first-targets.csv)、[首批真实成交](first-orders.csv)、[完整指标](metrics.json)、[实际资格回执](qualification.json)。',
      '原始账户/结果引用保存在 metrics.json 和经济复盘机器回执；直接父项的原失败保留在本轮冻结 feasibility.history_refs。']
    report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    review=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),analysis=analysis,
        evidence_refs=[reference(result_path),reference(folder/'metrics.json'),reference(folder/'qualification.json'),reference(folder/'first-targets.csv'),reference(folder/'first-orders.csv')],output=proof_path)
    record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review',comparison_id=result['delivery_comparison_id'],classification='variant',
        status='completed',result_ref=reference(result_path),economic_review_ref=review)
    present=[p.parent.name for p in (OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json')]
    write_json(REPORT/'receipts'/f'{ident}-review-order.json',{'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),'item_id':ident,
        'completed_candidates_at_review':present,'review_ref':review,'review_report_ref':reference(report)})
    print(ident,'economic review registered',flush=True);return details

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--item');args=p.parse_args()
    paths=sorted((OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json'))
    for path in paths:
        if args.item is None or path.parent.name==args.item:review_item(path)
