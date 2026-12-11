"""Review every completed native comparison and bind the existing task delivery."""
from pathlib import Path
import json
import importlib.util
from importlib.machinery import SourceFileLoader
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.core.evaluation import metrics, paired_metrics
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, economic_review, record_delivery, task_progress

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round6-fire'
CAMPAIGN=OUT/'new-research-v2'
REPORT=ROOT/'reports/round6-fire'


def pct(value):
    return f'{100*value:.2f}%'


def main():
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
    store=RunStore(CAMPAIGN/'_accounts')
    mandate=ledger.mandate(ledger.status()['state'])
    qref=mandate['qualification']['entrypoint']
    spec=importlib.util.spec_from_file_location('fire_qualification',qref['path'],loader=SourceFileLoader('fire_qualification',qref['path']))
    qual=importlib.util.module_from_spec(spec);spec.loader.exec_module(qual)
    summary=[]
    for result_path in sorted((CAMPAIGN/'bank_fire_cashflow/items').glob('*/result.json')):
        result=read_json(result_path)
        ident=result['item_id']; folder=REPORT/'candidates'/ident; folder.mkdir(parents=True,exist_ok=True)
        proof_path=folder/'economic-review.json'
        if proof_path.exists():
            summary.append(read_json(folder/'metrics.json'));continue
        refs={**result['accounts'],**result['base_accounts']}
        books={};rows=[]
        max_capacity=0.
        for role,ref in refs.items():
            tables,_=store.load_account(ref['account_id'],ref['identity'],required=True)
            books[role]=tables
            d=tables['daily_equity'];o=tables['orders'];filled=o[o.fill_quantity.ne(0)]
            ratios=filled.fill_quantity.abs()*filled.execution_price/filled.adv20_cny
            max_capacity=max(max_capacity,float(ratios.max()) if len(ratios) else 0.)
            rows.append({'role':role,**metrics(d.daily_return),'cost_cny':float(d.cost_cny.sum()),
                'cash_fraction_mean':float((d.cash_cny/d.nav_cny).mean()),'exposure_mean':float(d.exposure.mean()),
                'withdrawal_cny':float(d.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum()),
                'reserve_breaches':int(d.reserve_breach.sum()),'forced_sales':int(d.forced_sale_count.sum()),
                'terminal_nav_cny':float(d.nav_cny.iloc[-1]),'total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),
                'filled_orders':len(filled),'unique_securities':int(tables['positions'].loc[tables['positions'].position_after.gt(0),'ts_code'].nunique())})
        by={r['role']:r for r in rows}; c,b=by['candidate'],by['base:candidate']
        main=result['base_comparisons']['base:candidate']
        withdraw=result['base_comparisons']['base:candidate_withdrawal']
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
        qualified=qual.assess_native(evidence)
        proof={'evaluator_ref':qref,'native_evidence':evidence,'result':qualified}
        write_json(folder/'qualification.json',proof)
        p=books['candidate']['positions'];contrib=p.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        attribution={'bottom5':contrib.head(5).to_dict(),'top5':contrib.tail(5).sort_values(ascending=False).to_dict(),
            'stock_pnl_cny':float(contrib[~contrib.index.isin(['511010.SH','511260.SH'])].sum()),
            'government_pnl_cny':float(contrib.reindex(['511010.SH','511260.SH']).fillna(0).sum()),
            'position_attribution_sum_cny':float(contrib.sum()),'ordinary_net_wealth_gain_cny':c['total_wealth_cny']-1_000_000.}
        cd=books['candidate']['daily_equity'].set_index('trade_date').daily_return
        bd=books['base:candidate']['daily_equity'].set_index('trade_date').daily_return
        yearly=[{'year':int(y),**paired_metrics(cd[cd.index.year==y],bd[bd.index.year==y])} for y in sorted(cd.index.year.unique())]
        worst=min(yearly,key=lambda r:r['annual_return_gap'])
        details={'item_id':ident,'name':result['design']['mechanism'],'cohort':{'start':'2022-01-04','end':'2025-12-31','sessions':969,'initial_cash':1_000_000},
            'roles':rows,'base_comparison':main,'withdrawal_base_comparison':withdraw,'yearly_vs_base':yearly,
            'attribution':attribution,'qualification':qualified,'result_ref':reference(result_path)}
        write_json(folder/'metrics.json',details)
        top='、'.join(f'{k} {v:+,.0f}元' for k,v in list(attribution['top5'].items())[:3])
        bottom='、'.join(f'{k} {v:+,.0f}元' for k,v in list(attribution['bottom5'].items())[:3])
        analysis={
            'hypothesis':result['design']['hypothesis']+' 本轮为原F40财务机制的互补组合variant，两项百分位取min，不是旧结果搬运；行业/规模/流动性/beta/波动残差与正历史股息率等范围沿用原合同。',
            'pnl_drivers':f"普通账户净财富增加{c['total_wealth_cny']-1e6:,.0f}元。股票累计账表贡献{attribution['stock_pnl_cny']:,.0f}元，国债贡献{attribution['government_pnl_cny']:,.0f}元；主要正贡献{top}，主要负贡献{bottom}。这是实现的账户归因，不证明两项财务条件有因果alpha。",
            'risk_and_regimes':f"候选年化收益{pct(c['annual_return'])}、波动{pct(c['annual_volatility'])}、最大回撤{pct(c['max_drawdown'])}；Base分别{pct(b['annual_return'])}/{pct(b['annual_volatility'])}/{pct(b['max_drawdown'])}。相对收益{100*main['annual_return_gap']:+.2f}个百分点，波动增{100*main['volatility_increment']:+.2f}个百分点、回撤幅度增{100*main['drawdown_increment']:+.2f}个百分点。最差相对年度{worst['year']}差{100*worst['annual_return_gap']:+.2f}个百分点；年度为长账户切片，非新增独立cohort。",
            'cost_and_exposure':f"候选平均投入{pct(c['exposure_mean'])}、平均现金{pct(c['cash_fraction_mean'])}，{c['filled_orders']}笔成交、{c['unique_securities']}只实际证券，普通总成本{c['cost_cny']:,.0f}元（Base{b['cost_cny']:,.0f}元）。提款路径实际支取{by['candidate_withdrawal']['withdrawal_cny']:,.2f}元、未满足{by['candidate_withdrawal']['unmet_withdrawal_cny']:,.2f}元、储备不足{by['candidate_withdrawal']['reserve_breaches']}日、被迫卖出{by['candidate_withdrawal']['forced_sales']}次；税费/动作原账表保存。",
            'controls_and_qualification':f"相对行业匹配控制普通年化差{100*result['comparison']['annual_return_gap']:+.2f}个百分点，相对反向控制差{100*result['reverse_comparison']['annual_return_gap']:+.2f}个百分点；相对Base两倍费用差{100*result['base_comparisons']['base:candidate_cost']['annual_return_gap']:+.2f}、延迟差{100*result['base_comparisons']['base:candidate_delay']['annual_return_gap']:+.2f}、提款差{100*withdraw['annual_return_gap']:+.2f}个百分点。原11角色评价函数实际运行，不通过项："+'、'.join(k for k,v in qualified['checks'].items() if not v)+'。当前版本来源和全部已暴露样本不满足正式替代。',
            'decision':'完整描述性比较已完成，保留当前部署Base；本候选不获正式替代资格。记录科学失败与经济解释，不删掉不利年份、不改参数、不把未来等待视为确认。'}
        lines=[f"# {ident}：{details['name']}", '', 'cohort：2022-01-04—2025-12-31，969交易日；每个账户100万元、空仓起点。11个原生角色＋5个同情景真实每日Base账户均完成。', '',
            '| 账户 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | 总成本/元 | 提款/元 |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
        lines += [f"| {r['role']} | {pct(r['annual_return'])} | {pct(r['annual_volatility'])} | {pct(r['max_drawdown'])} | {r['sharpe']:.3f} | {r['cost_cny']:,.0f} | {r['withdrawal_cny']:,.0f} |" for r in rows]
        for title,text in zip(('假设','收益来源','风险与阶段','成本、仓位与提款','控制与资格','决定'),analysis.values()):
            lines += ['',f'## {title}', '',text]
        lines += ['', '原始结果：'+str(result_path), '账户原件：'+str(store.root),
                  '本次37代码缺口发生在经济账户执行前；原失败计划保留。修复仅并入同冻结stocks来源的全部1011只缺失载体，公式及宇宙不变。']
        report=folder/'review.md';report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        review=economic_review(ledger,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),
            analysis=analysis,evidence_refs=[reference(result_path),reference(folder/'metrics.json'),reference(folder/'qualification.json')],output=proof_path)
        record_delivery(ledger,item_id=result['delivery_comparison_id']+':economic-review',comparison_id=result['delivery_comparison_id'],
            classification='variant',status='completed',result_ref=reference(result_path),economic_review_ref=review)
        summary.append(details)
        print(ident,'reviewed',flush=True)
    write_json(REPORT/'candidate-summary.json',summary)
    progress=task_progress(ledger)
    write_json(REPORT/'receipts/task-progress.json',progress)
    print(json.dumps({k:v for k,v in progress.items() if k not in ('rows','items','details')},ensure_ascii=False)[:2000])


if __name__=='__main__':main()
